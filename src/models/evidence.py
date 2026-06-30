"""
Evidence model — raw extracted data from source adapters (Layer 1 output).

An EvidenceRecord represents a single piece of data extracted from one source.
Evidence is never modified after creation — the golden record is always recomputed
from evidence + survivorship rules, making the pipeline explainable and deterministic.
"""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class EvidenceRecord:
    """A single piece of extracted data tagged with its origin."""

    source: str
    """Which source this came from: 'recruiter_csv', 'ats_json', 'github_api', 'recruiter_notes'."""

    method: str
    """How the value was extracted: 'direct_field', 'api_field', 'regex_extract',
    'keyword_match', 'inferred', 'assumed_default_region', 'not_found', 'rate_limited'."""

    field: str
    """The canonical field name this maps to (e.g., 'full_name', 'emails', 'phones')."""

    raw_value: Any
    """The original value before any normalization."""

    normalized_value: Any = None
    """The value after normalization (filled in by the normalizer). None if normalization failed."""

    confidence: float = 0.0
    """Confidence score for this specific evidence (filled in by the confidence scorer)."""

    candidate_key: Optional[str] = None
    """Best-available identifier from this source for clustering (usually email or name)."""

    extra: dict = field(default_factory=dict)
    """Additional metadata (e.g., GitHub repo name for a skill, recruiter note filename)."""

    def __repr__(self) -> str:
        return (
            f"Evidence(source={self.source!r}, field={self.field!r}, "
            f"raw={self.raw_value!r}, norm={self.normalized_value!r})"
        )
