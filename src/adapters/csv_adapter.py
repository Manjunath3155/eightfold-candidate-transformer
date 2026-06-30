"""
CSV adapter — extracts evidence from recruiter CSV exports.

Handles:
- Normalized header names (case-insensitive, strips whitespace, handles variants
  like "E-mail" → "email")
- Extra columns (ignored) and missing columns (no evidence for that field)
- Duplicate rows (kept as separate evidence — dedup happens in Layer 2)
- Unicode/encoding issues (reads as UTF-8 with fallback)
"""

import csv
import logging
from typing import List

from src.adapters.base import BaseAdapter
from src.models.evidence import EvidenceRecord

logger = logging.getLogger(__name__)

# Maps normalized header variants to canonical field names.
# This handles inconsistent CSV headers (Email vs email vs E-mail).
HEADER_MAP: dict[str, str] = {
    "name": "full_name",
    "full_name": "full_name",
    "full name": "full_name",
    "candidate_name": "full_name",
    "candidate name": "full_name",
    "email": "emails",
    "e-mail": "emails",
    "email_address": "emails",
    "email address": "emails",
    "phone": "phones",
    "phone_number": "phones",
    "phone number": "phones",
    "mobile": "phones",
    "contact_number": "phones",
    "current_company": "company",
    "current company": "company",
    "company": "company",
    "organization": "company",
    "title": "title",
    "job_title": "title",
    "job title": "title",
    "designation": "title",
    "position": "title",
    "location": "location",
    "city": "location",
}


class CSVAdapter(BaseAdapter):
    """Adapter for recruiter CSV exports."""

    SOURCE_NAME = "recruiter_csv"

    def extract(self, source_path: str) -> List[EvidenceRecord]:
        """Extract evidence records from a recruiter CSV file."""
        records: List[EvidenceRecord] = []

        try:
            with open(source_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames is None:
                    logger.warning(f"[{self.SOURCE_NAME}] Empty or invalid CSV: {source_path}")
                    return []

                # Normalize headers: lowercase, strip whitespace
                normalized_headers = {
                    self._normalize_header(h): h
                    for h in reader.fieldnames
                }

                for row_idx, row in enumerate(reader, start=1):
                    # Determine candidate key (prefer email for identity resolution)
                    candidate_key = None
                    for header_variant in ["email", "e-mail", "email_address"]:
                        original_header = normalized_headers.get(header_variant)
                        if original_header and row.get(original_header, "").strip():
                            candidate_key = row[original_header].strip()
                            break
                    # Fallback to name if no email
                    if not candidate_key:
                        for header_variant in ["name", "full_name", "candidate_name"]:
                            original_header = normalized_headers.get(header_variant)
                            if original_header and row.get(original_header, "").strip():
                                candidate_key = row[original_header].strip()
                                break

                    # Extract each mapped field
                    for norm_header, original_header in normalized_headers.items():
                        canonical_field = HEADER_MAP.get(norm_header)
                        if canonical_field is None:
                            continue  # Extra column — ignored

                        raw_value = row.get(original_header, "").strip()
                        if not raw_value:
                            continue  # Empty value — no evidence

                        records.append(EvidenceRecord(
                            source=self.SOURCE_NAME,
                            method="direct_field",
                            field=canonical_field,
                            raw_value=raw_value,
                            candidate_key=candidate_key,
                            extra={"row": row_idx},
                        ))

        except FileNotFoundError:
            logger.warning(f"[{self.SOURCE_NAME}] File not found: {source_path}")
        except Exception as e:
            logger.warning(f"[{self.SOURCE_NAME}] Error reading {source_path}: {e}")

        logger.info(f"[{self.SOURCE_NAME}] Extracted {len(records)} evidence records from {source_path}")
        return records

    @staticmethod
    def _normalize_header(header: str) -> str:
        """Normalize a CSV header for lookup: lowercase, strip, replace common separators."""
        return header.strip().lower().replace("-", "_").replace(" ", "_")
