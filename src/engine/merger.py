"""
Merger — builds the golden record from clustered, normalized evidence.

This module implements the survivorship rules that determine which value wins
when sources disagree. Survivorship operates at the FIELD level (MDM pattern):
different sources can win for different fields of the same person.

Rules:
- List fields (emails, phones, skills): union of all evidence, deduplicated
- Scalar fields (name, headline, location): winner by source trust weight
- Tie-break: most complete value first, then alphabetical by source name
- All arrays sorted by confidence descending for deterministic ordering
  (critical: emails[0] must be the highest-confidence email for config paths)
"""

import hashlib
import logging
from collections import defaultdict
from typing import List, Optional

from src.models.evidence import EvidenceRecord
from src.models.canonical import (
    CanonicalProfile, Location, Links, Skill,
    Experience, Education, ProvenanceEntry,
)
from src.engine.normalizer import parse_location
from src.engine.confidence import (
    score_evidence, compute_field_confidence,
    compute_agreement_boost, compute_overall_confidence,
)
from src.utils.constants import SOURCE_TRUST, SOURCE_PRIORITY

logger = logging.getLogger(__name__)


def merge_cluster(cluster: list[EvidenceRecord]) -> CanonicalProfile:
    """
    Build one canonical profile (golden record) from a cluster of evidence.
    
    Args:
        cluster: List of EvidenceRecord objects belonging to one candidate.
        
    Returns:
        A fully populated CanonicalProfile with confidence and provenance.
    """
    # Group evidence by field — skip error stub records
    ERROR_METHODS = {"not_found", "rate_limited", "forbidden", "auth_required"}
    by_field: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for record in cluster:
        if record.normalized_value is not None and record.method not in ERROR_METHODS:
            by_field[record.field].append(record)

    provenance: List[ProvenanceEntry] = []
    field_confidences: dict[str, float] = {}

    # --- Merge emails (list field: union, deduplicated) ---
    emails, email_conf = _merge_list_field(by_field.get("emails", []))
    field_confidences["emails"] = email_conf
    for e in by_field.get("emails", []):
        if e.normalized_value:
            provenance.append(ProvenanceEntry(
                field="emails", source=e.source, method=e.method,
            ))

    # --- Merge phones (list field: union, deduplicated) ---
    phones, phone_conf = _merge_list_field(by_field.get("phones", []))
    field_confidences["phones"] = phone_conf
    for e in by_field.get("phones", []):
        if e.normalized_value:
            method = e.method
            # Tag phones that used the default region assumption
            if e.raw_value and not str(e.raw_value).startswith("+"):
                method = "assumed_default_region"
            provenance.append(ProvenanceEntry(
                field="phones", source=e.source, method=method,
            ))

    # --- Merge full_name (scalar: pick winner) ---
    full_name, name_conf, name_prov = _merge_scalar_field(
        by_field.get("full_name", []), "full_name"
    )
    full_name = full_name or "Unknown"
    field_confidences["full_name"] = name_conf
    provenance.extend(name_prov)

    # --- Merge headline (scalar) ---
    headline, hl_conf, hl_prov = _merge_scalar_field(
        by_field.get("headline", []), "headline"
    )
    field_confidences["headline"] = hl_conf
    provenance.extend(hl_prov)

    # --- Merge location ---
    location, loc_conf, loc_prov = _merge_location(by_field.get("location", []))
    field_confidences["location"] = loc_conf
    provenance.extend(loc_prov)

    # --- Merge skills (special: per-skill confidence and source tracking) ---
    skills, skills_conf = _merge_skills(by_field.get("skills", []))
    field_confidences["skills"] = skills_conf
    for e in by_field.get("skills", []):
        if e.normalized_value:
            provenance.append(ProvenanceEntry(
                field="skills", source=e.source, method=e.method,
            ))

    # --- Merge company and title → experience entry ---
    experience, exp_prov = _merge_experience(
        by_field.get("company", []),
        by_field.get("title", []),
    )
    field_confidences["experience"] = compute_field_confidence(
        by_field.get("company", []) + by_field.get("title", [])
    )
    provenance.extend(exp_prov)

    # --- Merge education ---
    education, edu_prov = _merge_education(by_field.get("education", []))
    field_confidences["education"] = compute_field_confidence(by_field.get("education", []))
    provenance.extend(edu_prov)

    # --- Merge years_experience (scalar) ---
    years_exp, ye_conf, ye_prov = _merge_scalar_field(
        by_field.get("years_experience", []), "years_experience"
    )
    field_confidences["years_experience"] = ye_conf
    provenance.extend(ye_prov)

    # --- Merge links ---
    links = _merge_links(by_field)
    field_confidences["links"] = compute_field_confidence(
        by_field.get("links_github", []) + by_field.get("links_portfolio", [])
    )

    # --- Generate candidate_id ---
    # Collect all candidate_keys from the cluster as a fallback for email-less candidates
    candidate_keys = list(set(
        r.candidate_key for r in cluster
        if r.candidate_key and r.candidate_key != full_name
    ))
    candidate_id = _generate_candidate_id(emails, full_name, candidate_keys)

    # --- Compute overall confidence ---
    overall_confidence = compute_overall_confidence(field_confidences)

    # --- Deduplicate provenance ---
    seen_prov = set()
    unique_provenance = []
    for p in provenance:
        key = (p.field, p.source, p.method)
        if key not in seen_prov:
            seen_prov.add(key)
            unique_provenance.append(p)

    return CanonicalProfile(
        candidate_id=candidate_id,
        full_name=full_name,
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=headline,
        years_experience=float(years_exp) if years_exp is not None else None,
        skills=skills,
        experience=experience,
        education=education,
        provenance=unique_provenance,
        overall_confidence=overall_confidence,
    )


def _merge_list_field(
    evidence: list[EvidenceRecord],
) -> tuple[list[str], float]:
    """
    Merge a list field by taking the union of all values, deduplicated.
    
    Returns values sorted by confidence descending, then alphabetical.
    This ensures emails[0] is always the highest-confidence email.
    """
    if not evidence:
        return [], 0.0

    # Deduplicate by normalized value
    value_evidence: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for e in evidence:
        if e.normalized_value:
            value_evidence[str(e.normalized_value)].append(e)

    # Score each unique value
    scored_values: list[tuple[str, float]] = []
    for value, ev_list in value_evidence.items():
        conf = compute_field_confidence(ev_list)
        scored_values.append((value, conf))

    # Sort by confidence descending, then alphabetical for determinism
    scored_values.sort(key=lambda x: (-x[1], x[0]))

    values = [v for v, _ in scored_values]
    overall_conf = max(c for _, c in scored_values) if scored_values else 0.0

    return values, overall_conf


def _merge_scalar_field(
    evidence: list[EvidenceRecord],
    field_name: str,
) -> tuple[Optional[str], float, list[ProvenanceEntry]]:
    """
    Merge a scalar field: pick the winner by source trust, with tie-breaking.
    
    Tie-break rules (deterministic):
    1. Highest source trust for this field
    2. Most complete value (longer string)
    3. Alphabetical by source name
    """
    provenance_entries: list[ProvenanceEntry] = []

    if not evidence:
        return None, 0.0, provenance_entries

    # Filter to records with actual values
    valid = [e for e in evidence if e.normalized_value is not None]
    if not valid:
        return None, 0.0, provenance_entries

    # Score and sort
    def sort_key(e: EvidenceRecord):
        trust = SOURCE_TRUST.get(e.source, {}).get(field_name, 0.5)
        value_str = str(e.normalized_value) if e.normalized_value else ""
        # Higher trust first, longer value first, then alphabetical source
        return (-trust, -len(value_str), e.source)

    valid.sort(key=sort_key)
    winner = valid[0]

    # Record provenance for all values (winner and losers)
    for e in valid:
        provenance_entries.append(ProvenanceEntry(
            field=field_name,
            source=e.source,
            method=e.method,
        ))

    confidence = compute_field_confidence(valid)

    return winner.normalized_value, confidence, provenance_entries


def _merge_location(
    evidence: list[EvidenceRecord],
) -> tuple[Location, float, list[ProvenanceEntry]]:
    """Merge location evidence into a Location object."""
    provenance_entries: list[ProvenanceEntry] = []

    if not evidence:
        return Location(), 0.0, provenance_entries

    # Parse each location string
    parsed_locations: list[tuple[dict, EvidenceRecord]] = []
    for e in evidence:
        if e.normalized_value:
            parsed = parse_location(str(e.normalized_value))
            parsed_locations.append((parsed, e))
            provenance_entries.append(ProvenanceEntry(
                field="location", source=e.source, method=e.method,
            ))

    if not parsed_locations:
        return Location(), 0.0, provenance_entries

    # Pick the most complete location (has country > has region > just city)
    def completeness(loc_tuple):
        loc, e = loc_tuple
        score = 0
        if loc.get("country"): score += 3
        if loc.get("region"): score += 2
        if loc.get("city"): score += 1
        trust = SOURCE_TRUST.get(e.source, {}).get("location", 0.5)
        return (-score, -trust, e.source)

    parsed_locations.sort(key=completeness)
    best_loc, best_evidence = parsed_locations[0]

    confidence = compute_field_confidence([e for _, e in parsed_locations])

    return Location(
        city=best_loc.get("city"),
        region=best_loc.get("region"),
        country=best_loc.get("country"),
    ), confidence, provenance_entries


def _merge_skills(
    evidence: list[EvidenceRecord],
) -> tuple[list[Skill], float]:
    """
    Merge skills with per-skill confidence and source tracking.
    
    Skills are canonicalized (normalization already happened), then deduplicated.
    Each unique skill retains confidence from its best source and lists all sources.
    """
    if not evidence:
        return [], 0.0

    # Group by canonical skill name
    skill_evidence: dict[str, list[EvidenceRecord]] = defaultdict(list)
    for e in evidence:
        if e.normalized_value:
            skill_evidence[str(e.normalized_value)].append(e)

    skills: list[Skill] = []
    for skill_name, ev_list in skill_evidence.items():
        # Deduplicate sources
        sources = sorted(set(e.source for e in ev_list))
        confidence = compute_field_confidence(ev_list)

        skills.append(Skill(
            name=skill_name,
            confidence=round(confidence, 4),
            sources=sources,
        ))

    # Sort by confidence descending, then alphabetical
    skills.sort(key=lambda s: (-s.confidence, s.name))

    overall_conf = max(s.confidence for s in skills) if skills else 0.0
    return skills, overall_conf


def _merge_experience(
    company_evidence: list[EvidenceRecord],
    title_evidence: list[EvidenceRecord],
) -> tuple[list[Experience], list[ProvenanceEntry]]:
    """Build experience entries from company and title evidence."""
    provenance_entries: list[ProvenanceEntry] = []

    if not company_evidence and not title_evidence:
        return [], provenance_entries

    # Group by (company, title) pairs where possible
    # For now, create one entry from the best company+title combination
    companies = {}
    for e in company_evidence:
        if e.normalized_value:
            key = str(e.normalized_value).lower().strip()
            if key not in companies:
                companies[key] = e
            provenance_entries.append(ProvenanceEntry(
                field="experience", source=e.source, method=e.method,
            ))

    titles = {}
    for e in title_evidence:
        if e.normalized_value:
            key = str(e.normalized_value).lower().strip()
            if key not in titles:
                titles[key] = e
            provenance_entries.append(ProvenanceEntry(
                field="experience", source=e.source, method=e.method,
            ))

    # Build experience entries
    experiences: list[Experience] = []
    used_companies = set()

    # Try to pair companies with titles from the same candidate_key
    for comp_key, comp_e in companies.items():
        best_title = None
        for title_key, title_e in titles.items():
            if title_key not in used_companies:
                best_title = title_e
                used_companies.add(title_key)
                break

        experiences.append(Experience(
            company=str(comp_e.normalized_value),
            title=str(best_title.normalized_value) if best_title else None,
            start=None,
            end=None,
            summary=None,
        ))

    # Add any remaining titles without companies
    for title_key, title_e in titles.items():
        if title_key not in used_companies:
            experiences.append(Experience(
                company=None,
                title=str(title_e.normalized_value),
                start=None,
                end=None,
                summary=None,
            ))

    return experiences, provenance_entries


def _merge_education(
    evidence: list[EvidenceRecord],
) -> tuple[list[Education], list[ProvenanceEntry]]:
    """Build education entries from evidence."""
    provenance_entries: list[ProvenanceEntry] = []

    if not evidence:
        return [], provenance_entries

    educations: list[Education] = []
    seen = set()

    for e in evidence:
        if e.normalized_value and isinstance(e.normalized_value, dict):
            edu_data = e.normalized_value
            # Create a dedup key
            key = (
                edu_data.get("field_or_institution", ""),
                edu_data.get("institution_or_none", ""),
                edu_data.get("year"),
            )
            if key not in seen:
                seen.add(key)
                educations.append(Education(
                    institution=edu_data.get("institution_or_none"),
                    degree=None,
                    field=edu_data.get("field_or_institution"),
                    end_year=edu_data.get("year"),
                ))
                provenance_entries.append(ProvenanceEntry(
                    field="education", source=e.source, method=e.method,
                ))

    return educations, provenance_entries


def _merge_links(by_field: dict[str, list[EvidenceRecord]]) -> Links:
    """Merge link fields into a Links object."""
    github = None
    portfolio = None
    other: list[str] = []

    for e in by_field.get("links_github", []):
        if e.normalized_value and not github:
            github = str(e.normalized_value)

    for e in by_field.get("links_portfolio", []):
        if e.normalized_value:
            val = str(e.normalized_value)
            if not portfolio:
                portfolio = val
            elif val != portfolio:
                other.append(val)

    return Links(
        linkedin=None,  # Not implemented (descoped)
        github=github,
        portfolio=portfolio,
        other=sorted(set(other)),
    )


def _generate_candidate_id(
    emails: list[str],
    full_name: str,
    candidate_keys: list[str] | None = None,
) -> str:
    """
    Generate a deterministic candidate ID via SHA-256.
    
    Hash input: sorted emails + normalized name + sorted candidate keys.
    
    Fallback chain for uniqueness:
    1. emails (strongest — globally unique)
    2. full_name (always present)
    3. candidate_keys (source-specific identifiers like GitHub usernames,
       ATS IDs, etc. — prevents collisions when two candidates share
       a name and both lack emails)
    """
    key_parts = sorted(emails) + [full_name.lower().strip()]
    if not emails and candidate_keys:
        # No emails — include candidate keys to prevent collisions
        key_parts.extend(sorted(set(candidate_keys)))
    key_string = "|".join(key_parts)
    return hashlib.sha256(key_string.encode("utf-8")).hexdigest()[:16]
