"""
Recruiter notes adapter — extracts evidence from free-text .txt files.

This is the most challenging adapter because the input is unstructured prose.
Uses regex patterns for structured data (emails, phones) and keyword matching
against the skill taxonomy for skills.

Handles:
- Email extraction via regex
- Phone number extraction via regex
- Skill mentions via keyword matching against the canonical taxonomy
- Name extraction from common patterns ("spoke with [Name]", "Candidate: [Name]")
- Location extraction from "Location:" patterns
- Education extraction from common patterns
- Company/title extraction from context
"""

import os
import re
import logging
from typing import List

from src.adapters.base import BaseAdapter
from src.models.evidence import EvidenceRecord
from src.utils.skill_taxonomy import SKILL_ALIASES

logger = logging.getLogger(__name__)

# Regex patterns for structured data extraction from free text
EMAIL_PATTERN = re.compile(
    r'\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b'
)

# Phone patterns: handles +91-XXXXXXXXXX, (XXX) XXX-XXXX, XXXXXXXXXX, etc.
PHONE_PATTERN = re.compile(
    r'(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}\b'
)

# Name extraction patterns
NAME_PATTERNS = [
    re.compile(r'(?:Candidate|candidate)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', re.IGNORECASE),
    re.compile(r'(?:spoke with|met with|interviewed|Recruiter Notes?\s*[—–-]\s*)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', re.IGNORECASE),
    re.compile(r'^Recruiter Notes?\s*[—–-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', re.MULTILINE | re.IGNORECASE),
]

# Location pattern
LOCATION_PATTERN = re.compile(
    r'(?:Location|location|based in|located in)[:\s]+([A-Za-z\s,]+?)(?:\n|$|\.)',
    re.IGNORECASE
)

# Education patterns
EDUCATION_PATTERNS = [
    # "B.Tech in Computer Science from RVCE Bengaluru (2021)"
    re.compile(
        r'(?:B\.?Tech|B\.?E\.?|M\.?Tech|M\.?S\.?|PhD|B\.?Sc|M\.?Sc)'
        r'\s+(?:in\s+)?([A-Za-z\s]{3,}?)'
        r'\s+(?:from|at)\s+([A-Za-z\s]{3,}?)'
        r'(?:\s*\((\d{4})\))',
        re.IGNORECASE
    ),
    # "B.Tech in Computer Science from RVCE Bengaluru" (no year)
    re.compile(
        r'(?:B\.?Tech|B\.?E\.?|M\.?Tech|M\.?S\.?|PhD|B\.?Sc|M\.?Sc)'
        r'\s+(?:in\s+)?([A-Za-z\s]{3,}?)'
        r'\s+(?:from|at)\s+([A-Za-z][A-Za-z\s]{2,}?)'
        r'(?:\s*[.,;]|\s*$)',
        re.IGNORECASE | re.MULTILINE
    ),
    # "studied at MIT (2019)" or "from IIT Bombay"
    re.compile(
        r'(?:studied at|graduated from)\s+([A-Z][A-Za-z\s]{2,}?)'
        r'(?:\s*\((\d{4})\))?'
        r'(?:\s*[.,;]|\s*$)',
        re.IGNORECASE | re.MULTILINE
    ),
]

# Experience duration pattern — handles multiple natural phrasings:
# "approximately 5 years of experience"
# "in the industry for approximately 5 years"
# "5 years experience"
# "~3 yrs exp"
YEARS_EXP_PATTERN = re.compile(
    r'(?:'
    r'(?:approximately|about|around|~)?\s*(\d+)\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp\.?|in the industry)'
    r'|'
    r'(?:in the industry|experience|working)\s+(?:for\s+)?(?:approximately|about|around|~)?\s*(\d+)\s*(?:years?|yrs?)'
    r')',
    re.IGNORECASE
)


class RecruiterNotesAdapter(BaseAdapter):
    """Adapter for recruiter notes (.txt free text files)."""

    SOURCE_NAME = "recruiter_notes"

    def extract(self, source_path: str) -> List[EvidenceRecord]:
        """
        Extract evidence from recruiter notes.
        
        Args:
            source_path: Path to a .txt file or a directory containing .txt files.
        """
        records: List[EvidenceRecord] = []

        if os.path.isdir(source_path):
            # Process all .txt files in the directory
            for filename in sorted(os.listdir(source_path)):
                if filename.endswith(".txt"):
                    filepath = os.path.join(source_path, filename)
                    records.extend(self._extract_from_file(filepath))
        elif os.path.isfile(source_path):
            records.extend(self._extract_from_file(source_path))
        else:
            logger.warning(f"[{self.SOURCE_NAME}] Path not found: {source_path}")

        logger.info(f"[{self.SOURCE_NAME}] Extracted {len(records)} evidence records")
        return records

    def _extract_from_file(self, filepath: str) -> List[EvidenceRecord]:
        """Extract evidence from a single recruiter notes file."""
        records: List[EvidenceRecord] = []

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            logger.warning(f"[{self.SOURCE_NAME}] Error reading {filepath}: {e}")
            return []

        if not text.strip():
            return []

        filename = os.path.basename(filepath)

        # --- Extract candidate name ---
        candidate_name = None
        for pattern in NAME_PATTERNS:
            match = pattern.search(text)
            if match:
                candidate_name = match.group(1).strip()
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="regex_extract",
                    field="full_name",
                    raw_value=candidate_name,
                    candidate_key=None,  # Will be set once email is found
                    extra={"filename": filename},
                ))
                break

        # --- Extract emails ---
        emails = EMAIL_PATTERN.findall(text)
        candidate_key = emails[0] if emails else candidate_name
        for email in emails:
            records.append(EvidenceRecord(
                source=self.SOURCE_NAME,
                method="regex_extract",
                field="emails",
                raw_value=email,
                candidate_key=candidate_key,
                extra={"filename": filename},
            ))

        # Update candidate_key on the name record if we found an email
        if candidate_key and records:
            for r in records:
                if r.candidate_key is None:
                    r.candidate_key = candidate_key

        # --- Extract phone numbers ---
        phones = PHONE_PATTERN.findall(text)
        for phone in phones:
            # Filter out numbers that are too short (likely years or other numbers)
            digits_only = re.sub(r'\D', '', phone)
            if len(digits_only) >= 7:  # Minimum viable phone number length
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="regex_extract",
                    field="phones",
                    raw_value=phone.strip(),
                    candidate_key=candidate_key,
                    extra={"filename": filename},
                ))

        # --- Extract skills via keyword matching ---
        text_lower = text.lower()
        found_skills = set()
        for alias in SKILL_ALIASES:
            # Use word boundary matching to avoid partial matches
            # (e.g., "react" shouldn't match inside "reactive")
            pattern = r'\b' + re.escape(alias) + r'\b'
            if re.search(pattern, text_lower):
                canonical = SKILL_ALIASES[alias]
                if canonical not in found_skills:
                    found_skills.add(canonical)
                    records.append(EvidenceRecord(
                        source=self.SOURCE_NAME,
                        method="keyword_match",
                        field="skills",
                        raw_value=alias,
                        candidate_key=candidate_key,
                        extra={"filename": filename, "canonical": canonical},
                    ))

        # --- Extract location ---
        loc_match = LOCATION_PATTERN.search(text)
        if loc_match:
            records.append(EvidenceRecord(
                source=self.SOURCE_NAME,
                method="regex_extract",
                field="location",
                raw_value=loc_match.group(1).strip(),
                candidate_key=candidate_key,
                extra={"filename": filename},
            ))

        # --- Extract years of experience ---
        exp_match = YEARS_EXP_PATTERN.search(text)
        if exp_match:
            # The alternation regex has group(1) or group(2) — take whichever matched
            years_str = exp_match.group(1) or exp_match.group(2)
            records.append(EvidenceRecord(
                source=self.SOURCE_NAME,
                method="regex_extract",
                field="years_experience",
                raw_value=int(years_str),
                candidate_key=candidate_key,
                extra={"filename": filename},
            ))

        # --- Extract education ---
        for pattern in EDUCATION_PATTERNS:
            edu_match = pattern.search(text)
            if edu_match:
                groups = edu_match.groups()
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="regex_extract",
                    field="education",
                    raw_value={
                        "field_or_institution": groups[0].strip() if groups[0] else None,
                        "institution_or_none": groups[1].strip() if len(groups) > 1 and groups[1] else None,
                        "year": int(groups[2]) if len(groups) > 2 and groups[2] else None,
                    },
                    candidate_key=candidate_key,
                    extra={"filename": filename},
                ))
                break  # Take first match only

        # --- Extract company mentions ---
        company_patterns = [
            re.compile(r'(?:currently at|works at|working at|employed at|at)\s+([A-Z][A-Za-z\s]+?)(?:\s*[,.]|\s+as\b|\s+working\b)', re.IGNORECASE),
        ]
        for pattern in company_patterns:
            company_match = pattern.search(text)
            if company_match:
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="regex_extract",
                    field="company",
                    raw_value=company_match.group(1).strip(),
                    candidate_key=candidate_key,
                    extra={"filename": filename},
                ))
                break

        return records
