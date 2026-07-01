"""
Normalizer — transforms raw evidence values into canonical formats.

This is a pure transformation step: it reads raw_value from each EvidenceRecord
and writes normalized_value. A value that fails normalization gets normalized_value=None
but the raw_value is preserved in the evidence trail — never dropped, never coerced.

Normalization rules:
- Phones → E.164 via phonenumbers (default region: IN)
- Emails → lowercase, trimmed
- Skills → canonical name via alias table
- Dates → YYYY-MM
- Names → Unicode NFC normalized, title-cased
- Location → parse "City, Country" pattern, map country to ISO-3166 alpha-2
"""

import re
import unicodedata
import logging
from typing import Optional

import phonenumbers
from dateutil import parser as dateparser

from src.models.evidence import EvidenceRecord
from src.utils.skill_taxonomy import canonicalize_skill
from src.utils.constants import DEFAULT_PHONE_REGION, COUNTRY_MAP

logger = logging.getLogger(__name__)


def normalize_evidence(records: list[EvidenceRecord]) -> list[EvidenceRecord]:
    """
    Normalize all evidence records in place.
    
    Each record's normalized_value is set based on its field type.
    Records that fail normalization retain raw_value but get normalized_value=None.
    """
    for record in records:
        try:
            record.normalized_value = _normalize_field(
                field=record.field,
                raw_value=record.raw_value,
                method=record.method,
                record=record,
            )
        except Exception as e:
            logger.debug(
                f"Normalization failed for {record.field}={record.raw_value!r}: {e}"
            )
            record.normalized_value = None

    return records


def _normalize_field(
    field: str,
    raw_value,
    method: str,
    record: EvidenceRecord,
) -> Optional[object]:
    """Dispatch normalization based on field type."""
    if raw_value is None:
        return None

    if method in ("not_found", "rate_limited"):
        return None

    if field == "phones":
        return normalize_phone(str(raw_value))
    elif field == "emails":
        return normalize_email(str(raw_value))
    elif field == "skills":
        return canonicalize_skill(str(raw_value))
    elif field == "full_name":
        return normalize_name(str(raw_value))
    elif field == "location":
        return str(raw_value).strip()  # Kept as-is; parsing happens in merger
    elif field == "company":
        return str(raw_value).strip()
    elif field == "title":
        return str(raw_value).strip()
    elif field == "headline":
        return str(raw_value).strip()
    elif field == "years_experience":
        return _normalize_years(raw_value)
    elif field == "education":
        return raw_value  # Already structured from adapter
    elif field.startswith("links_"):
        return str(raw_value).strip()
    else:
        return raw_value


def normalize_phone(raw_phone: str) -> Optional[str]:
    """
    Normalize a phone number to E.164 format using Google's phonenumbers library.
    
    If the number has no country code, the default region (IN) is assumed.
    The provenance method should reflect this assumption.
    
    Returns:
        E.164 formatted string (e.g., "+919876543210") or None if unparseable.
    """
    raw_phone = raw_phone.strip()
    if not raw_phone:
        return None

    # Remove common formatting characters before parsing
    cleaned = re.sub(r'[^\d+]', '', raw_phone.replace("-", "").replace(" ", "").replace("(", "").replace(")", ""))

    try:
        parsed = phonenumbers.parse(raw_phone, DEFAULT_PHONE_REGION)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
        # Try with cleaned version
        parsed = phonenumbers.parse(cleaned, DEFAULT_PHONE_REGION)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
    except phonenumbers.NumberParseException:
        pass

    logger.debug(f"Could not parse phone: {raw_phone!r}")
    return None


def normalize_email(raw_email: str) -> Optional[str]:
    """Normalize an email: lowercase, strip whitespace."""
    email = raw_email.strip().lower()
    if not email or "@" not in email:
        return None
    return email


def normalize_name(raw_name: str) -> str:
    """
    Normalize a name: Unicode NFC normalization, proper title case.
    
    Non-Latin characters are preserved (not stripped or mangled).
    """
    name = raw_name.strip()
    name = unicodedata.normalize("NFC", name)
    # Title-case each word, but preserve existing capitalization for 
    # names like "McDonald" or "O'Brien" by only changing all-lower words
    parts = name.split()
    normalized_parts = []
    for part in parts:
        if part == part.lower():
            normalized_parts.append(part.capitalize())
        else:
            normalized_parts.append(part)
    return " ".join(normalized_parts)


def normalize_date(raw_date: str) -> Optional[str]:
    """
    Normalize a date string to YYYY-MM format.
    
    "present", "current", "ongoing" → None (meaning current role, not unknown).
    Year-only inputs like "2021" → "2021" (never invent a month that wasn't stated).
    """
    if not raw_date:
        return None

    raw_date = raw_date.strip().lower()
    if raw_date in ("present", "current", "ongoing", "now", "till date"):
        return None  # Represents "current" — preserved semantically, not guessed

    # Check for year-only BEFORE dateutil, because dateutil defaults to Jan 1st
    # which would invent precision that doesn't exist in the source.
    year_only_match = re.fullmatch(r'((?:19|20)\d{2})', raw_date.strip())
    if year_only_match:
        return year_only_match.group(1)  # "2021" stays "2021", never "2021-01"

    try:
        parsed = dateparser.parse(raw_date)
        if parsed:
            return parsed.strftime("%Y-%m")
    except (ValueError, OverflowError):
        pass

    # Fallback: try extracting just a year from a longer string
    year_match = re.search(r'\b(19|20)\d{2}\b', raw_date)
    if year_match:
        return year_match.group(0)  # Year only — don't invent a month

    return None


def parse_location(raw_location: str) -> dict:
    """
    Parse a location string into {city, region, country}.
    
    Only sets country if unambiguously derivable from the text.
    Never guesses a country from a bare city string.
    
    Returns:
        Dict with city, region, country (all optional, None if unknown).
    """
    result = {"city": None, "region": None, "country": None}

    if not raw_location or not raw_location.strip():
        return result

    location = raw_location.strip()

    # Try "City, Country" pattern
    parts = [p.strip() for p in location.split(",")]

    if len(parts) >= 2:
        result["city"] = parts[0]
        # Try to map last part to ISO country code
        country_candidate = parts[-1].strip().lower()
        if country_candidate in COUNTRY_MAP:
            result["country"] = COUNTRY_MAP[country_candidate]
            if len(parts) == 3:
                result["region"] = parts[1]
        else:
            # Could be a region, not a country — don't guess
            result["region"] = parts[-1] if len(parts) == 2 else None
    elif len(parts) == 1:
        # Bare city string — store as city, leave country null
        # (Never guess a country from a bare city name)
        result["city"] = parts[0]

    return result


def _normalize_years(raw_value) -> Optional[float]:
    """Normalize years of experience to a number."""
    if isinstance(raw_value, (int, float)):
        return float(raw_value)
    try:
        return float(str(raw_value).strip())
    except (ValueError, TypeError):
        return None
