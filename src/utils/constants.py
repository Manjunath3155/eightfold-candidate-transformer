"""
Constants — source trust table, field importance weights, and configuration.

These values are central to the deterministic behavior of the pipeline.
Changing them changes the output, so they are documented here in one place
rather than scattered across modules.
"""

# Default phone region when no country code is present and no location signal exists.
# Documented assumption: this pipeline is Bengaluru-based.
DEFAULT_PHONE_REGION = "IN"

# Source trust weights by field category.
# Higher = more trusted for that field type.
# These are used in the confidence formula:
#   field_confidence = source_trust × extraction_certainty × agreement_boost
SOURCE_TRUST: dict[str, dict[str, float]] = {
    "recruiter_csv": {
        "full_name": 0.9,
        "emails": 0.95,
        "phones": 0.9,
        "location": 0.8,
        "headline": 0.8,
        "skills": 0.6,
        "company": 0.9,
        "title": 0.8,
        "experience": 0.7,
        "education": 0.6,
    },
    "ats_json": {
        "full_name": 0.85,
        "emails": 0.9,
        "phones": 0.85,
        "location": 0.85,
        "headline": 0.85,
        "skills": 0.7,
        "company": 0.85,
        "title": 0.85,
        "experience": 0.75,
        "education": 0.7,
    },
    "github_api": {
        "full_name": 0.7,
        "emails": 0.6,
        "phones": 0.0,  # GitHub doesn't provide phones
        "location": 0.5,
        "headline": 0.8,
        "skills": 0.9,  # GitHub languages are authoritative for tech skills
        "company": 0.4,
        "title": 0.4,
        "experience": 0.3,
        "education": 0.0,
    },
    "recruiter_notes": {
        "full_name": 0.6,
        "emails": 0.5,
        "phones": 0.5,
        "location": 0.4,
        "headline": 0.5,
        "skills": 0.5,
        "company": 0.5,
        "title": 0.5,
        "experience": 0.5,
        "education": 0.5,
    },
}

# Extraction certainty multipliers — how the value was obtained affects confidence.
EXTRACTION_CERTAINTY: dict[str, float] = {
    "direct_field": 1.0,      # Read directly from a structured field
    "api_field": 1.0,         # Read from a structured API response
    "regex_extract": 0.7,     # Extracted via regex pattern match
    "keyword_match": 0.5,     # Matched against a keyword list
    "inferred": 0.5,          # Derived or inferred from context
    "assumed_default_region": 0.8,  # Phone parsed with assumed region
    "not_found": 0.0,         # Source lookup returned 404
    "rate_limited": 0.0,      # Source lookup was rate-limited (403/429)
}

# Field importance weights for overall_confidence calculation.
# Higher = more important when computing the weighted average.
FIELD_IMPORTANCE: dict[str, float] = {
    "full_name": 3.0,
    "emails": 3.0,
    "phones": 2.0,
    "skills": 2.0,
    "headline": 1.0,
    "location": 1.0,
    "experience": 1.5,
    "education": 1.0,
    "links": 0.5,
}

# Source priority for survivorship tie-breaking on scalar fields.
# Lower index = higher priority. Used when trust scores are equal.
SOURCE_PRIORITY = [
    "ats_json",
    "recruiter_csv",
    "github_api",
    "recruiter_notes",
]

# Known country mappings for location parsing.
# Maps common country names/codes to ISO-3166 alpha-2.
COUNTRY_MAP: dict[str, str] = {
    "india": "IN",
    "in": "IN",
    "ind": "IN",
    "united states": "US",
    "usa": "US",
    "us": "US",
    "united kingdom": "UK",
    "uk": "GB",
    "gb": "GB",
    "canada": "CA",
    "ca": "CA",
    "australia": "AU",
    "au": "AU",
    "germany": "DE",
    "de": "DE",
    "france": "FR",
    "fr": "FR",
    "japan": "JP",
    "jp": "JP",
    "singapore": "SG",
    "sg": "SG",
    "china": "CN",
    "cn": "CN",
}
