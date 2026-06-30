"""
ATS JSON adapter — extracts evidence from ATS (Applicant Tracking System) JSON blobs.

The key challenge here: the ATS uses its OWN field names that do NOT match
our canonical schema. This adapter has a fixed internal mapping from ATS
field names to canonical field names, solving the mapping once per source type.

Handles:
- Mismatched field names (applicant_name → full_name, contact_email → emails, etc.)
- Skills stored as comma-separated strings
- Missing or malformed entries
"""

import json
import logging
from typing import Any, List

from src.adapters.base import BaseAdapter
from src.models.evidence import EvidenceRecord

logger = logging.getLogger(__name__)

# Fixed mapping from ATS JSON field names to canonical field names.
# This is where the "field names that do NOT match ours" problem gets solved.
ATS_FIELD_MAP: dict[str, str] = {
    "applicant_name": "full_name",
    "candidate_name": "full_name",
    "full_name": "full_name",
    "name": "full_name",
    "contact_email": "emails",
    "email": "emails",
    "email_address": "emails",
    "mobile_number": "phones",
    "phone": "phones",
    "phone_number": "phones",
    "contact_number": "phones",
    "organization": "company",
    "company": "company",
    "current_company": "company",
    "employer": "company",
    "designation": "title",
    "job_title": "title",
    "title": "title",
    "role": "title",
    "position": "title",
    "applied_role": "applied_role",  # Not a canonical field, but kept for context
    "skills_list": "skills",
    "skills": "skills",
    "core_skills": "skills",
    "technical_skills": "skills",
    "applicant_location": "location",
    "location": "location",
    "city": "location",
    "address": "location",
}


class ATSJsonAdapter(BaseAdapter):
    """Adapter for ATS (Applicant Tracking System) JSON blobs."""

    SOURCE_NAME = "ats_json"

    def extract(self, source_path: str) -> List[EvidenceRecord]:
        """Extract evidence records from an ATS JSON file."""
        records: List[EvidenceRecord] = []

        try:
            with open(source_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Handle both array and single-object formats
            if isinstance(data, dict):
                data = [data]
            elif not isinstance(data, list):
                logger.warning(f"[{self.SOURCE_NAME}] Unexpected JSON structure in {source_path}")
                return []

            for entry_idx, entry in enumerate(data):
                if not isinstance(entry, dict):
                    logger.warning(f"[{self.SOURCE_NAME}] Skipping non-dict entry at index {entry_idx}")
                    continue

                # Determine candidate key (prefer email)
                candidate_key = self._find_candidate_key(entry)

                # Extract each mapped field
                for ats_field, raw_value in entry.items():
                    canonical_field = ATS_FIELD_MAP.get(ats_field.strip().lower())
                    if canonical_field is None or canonical_field == "applied_role":
                        continue  # Unmapped field or non-canonical field

                    if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
                        continue  # Empty value

                    # Special handling for skills stored as comma-separated string
                    if canonical_field == "skills" and isinstance(raw_value, str):
                        for skill in raw_value.split(","):
                            skill = skill.strip()
                            if skill:
                                records.append(EvidenceRecord(
                                    source=self.SOURCE_NAME,
                                    method="direct_field",
                                    field="skills",
                                    raw_value=skill,
                                    candidate_key=candidate_key,
                                    extra={"entry_index": entry_idx},
                                ))
                        continue

                    records.append(EvidenceRecord(
                        source=self.SOURCE_NAME,
                        method="direct_field",
                        field=canonical_field,
                        raw_value=str(raw_value).strip() if isinstance(raw_value, str) else raw_value,
                        candidate_key=candidate_key,
                        extra={"entry_index": entry_idx},
                    ))

        except FileNotFoundError:
            logger.warning(f"[{self.SOURCE_NAME}] File not found: {source_path}")
        except json.JSONDecodeError as e:
            logger.warning(f"[{self.SOURCE_NAME}] Invalid JSON in {source_path}: {e}")
        except Exception as e:
            logger.warning(f"[{self.SOURCE_NAME}] Error reading {source_path}: {e}")

        logger.info(f"[{self.SOURCE_NAME}] Extracted {len(records)} evidence records from {source_path}")
        return records

    @staticmethod
    def _find_candidate_key(entry: dict[str, Any]) -> str | None:
        """Find the best candidate key from an ATS entry (prefer email)."""
        for key in ["contact_email", "email", "email_address"]:
            if key in entry and entry[key] and str(entry[key]).strip():
                return str(entry[key]).strip()
        for key in ["applicant_name", "candidate_name", "full_name", "name"]:
            if key in entry and entry[key] and str(entry[key]).strip():
                return str(entry[key]).strip()
        return None
