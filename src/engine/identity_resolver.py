"""
Identity Resolver — clusters evidence records into per-candidate groups.

This is entity resolution: determining "is this the same person across records?"

Match key priority:
1. Exact match on normalized email (primary — strongest signal)
2. Exact match on E.164 phone (secondary — only if no email overlap)
3. Matching full name + same company (weak signal — flags potential match
   but NEVER auto-merges on its own)

Why this ordering matters:
- A false merge (two different people fused) is catastrophically worse
  than a false split (same person left as two records) in a hiring context.
- A false merge mixes up qualifications and could lead to wrong hiring decisions.
- This is "wrong-but-confident is worse than honestly-empty" applied to identity.
"""

import logging
from collections import defaultdict
from typing import List

from src.models.evidence import EvidenceRecord

logger = logging.getLogger(__name__)


def resolve_identities(records: list[EvidenceRecord]) -> list[list[EvidenceRecord]]:
    """
    Cluster evidence records into per-candidate groups.
    
    Returns:
        A list of clusters, where each cluster is a list of EvidenceRecords
        believed to belong to the same candidate.
    """
    if not records:
        return []

    # Filter out error/failure stub records — these indicate source failures,
    # not actual candidate data. Including them would create ghost candidates.
    ERROR_METHODS = {"not_found", "rate_limited", "forbidden", "auth_required"}
    records = [r for r in records if r.method not in ERROR_METHODS]

    if not records:
        return []

    # Phase 1: Index records by their candidate_key and normalized values
    email_index: dict[str, set[int]] = defaultdict(set)      # email → record indices
    phone_index: dict[str, set[int]] = defaultdict(set)      # E.164 phone → record indices
    name_company_index: dict[str, set[int]] = defaultdict(set)  # "name|company" → record indices

    for idx, record in enumerate(records):
        # Index by normalized email
        if record.field == "emails" and record.normalized_value:
            email_index[record.normalized_value].add(idx)

        # Index by normalized phone
        if record.field == "phones" and record.normalized_value:
            phone_index[record.normalized_value].add(idx)

        # Also index by candidate_key if it looks like an email
        if record.candidate_key and "@" in record.candidate_key:
            key = record.candidate_key.strip().lower()
            email_index[key].add(idx)

    # Phase 2: Build adjacency via candidate_key sharing
    # Records from the same candidate_key are definitely related
    key_groups: dict[str, set[int]] = defaultdict(set)
    for idx, record in enumerate(records):
        if record.candidate_key:
            key_groups[record.candidate_key.strip().lower()].add(idx)

    # Phase 3: Union-Find to merge groups that share any email or phone
    parent: dict[int, int] = {i: i for i in range(len(records))}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]  # Path compression
            x = parent[x]
        return x

    def union(a: int, b: int):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    # Merge records that share a candidate_key
    for key, indices in key_groups.items():
        indices_list = list(indices)
        for i in range(1, len(indices_list)):
            union(indices_list[0], indices_list[i])

    # Merge records that share an email
    for email, indices in email_index.items():
        indices_list = list(indices)
        for i in range(1, len(indices_list)):
            union(indices_list[0], indices_list[i])

    # Merge records that share a phone number.
    # Phone numbers are globally unique — if two clusters share an E.164 phone,
    # they are definitively the same person (possibly with multiple email addresses).
    for phone, indices in phone_index.items():
        indices_list = list(indices)
        for i in range(1, len(indices_list)):
            union(indices_list[0], indices_list[i])

    # Phase 3b: Detect (but do NOT auto-merge) clusters sharing an exact name.
    # Name-only matching is too risky for auto-merge: two "John Smith"s or 
    # two "Priya Sharma"s in different companies are different people.
    # Our principle: false merge is catastrophically worse than false split.
    # Instead, we LOG potential matches for manual review.
    name_index: dict[str, set[int]] = defaultdict(set)
    for idx, record in enumerate(records):
        if record.field == "full_name" and record.normalized_value:
            name_key = str(record.normalized_value).strip().lower()
            if name_key and name_key != "unknown":
                name_index[name_key].add(find(idx))  # Track cluster roots

    for name, cluster_roots in name_index.items():
        unique_roots = list(set(find(r) for r in cluster_roots))
        if len(unique_roots) > 1:
            logger.info(
                f"Potential match detected (name overlap: '{name}') across "
                f"{len(unique_roots)} clusters. NOT auto-merging — "
                f"conservative policy: false merge > false split in hiring. "
                f"Manual review recommended."
            )

    # Phase 4: Collect clusters
    clusters: dict[int, list[int]] = defaultdict(list)
    for idx in range(len(records)):
        clusters[find(idx)].append(idx)

    result = [
        [records[idx] for idx in sorted(indices)]
        for indices in clusters.values()
    ]

    # Log name+company weak matches that were NOT merged (informational)
    _log_potential_matches(records, result)

    logger.info(f"Resolved {len(records)} evidence records into {len(result)} candidate clusters")
    return result


def _log_potential_matches(
    records: list[EvidenceRecord],
    clusters: list[list[EvidenceRecord]],
):
    """Log potential matches based on name+company that weren't auto-merged."""
    # Build per-cluster name+company pairs
    cluster_names: dict[int, set[str]] = {}
    for cluster_idx, cluster in enumerate(clusters):
        names_companies = set()
        names = set()
        companies = set()
        for rec in cluster:
            if rec.field == "full_name" and rec.normalized_value:
                names.add(str(rec.normalized_value).lower())
            if rec.field == "company" and rec.normalized_value:
                companies.add(str(rec.normalized_value).lower())
        for name in names:
            for company in companies:
                names_companies.add(f"{name}|{company}")
        cluster_names[cluster_idx] = names_companies

    # Check for cross-cluster overlaps
    cluster_indices = list(cluster_names.keys())
    for i in range(len(cluster_indices)):
        for j in range(i + 1, len(cluster_indices)):
            overlap = cluster_names[cluster_indices[i]] & cluster_names[cluster_indices[j]]
            if overlap:
                logger.info(
                    f"Potential match NOT auto-merged (name+company overlap): {overlap}. "
                    f"Manual review recommended — conservative merge policy prevents "
                    f"false merges in hiring context."
                )
