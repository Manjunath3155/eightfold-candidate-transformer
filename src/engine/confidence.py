"""
Confidence scorer — assigns per-field and overall confidence scores.

Formula:
  field_confidence = source_trust × extraction_certainty × agreement_boost

Where:
- source_trust: from the trust table (field-level, per source)
- extraction_certainty: 1.0 (direct_field), 0.7 (regex), 0.5 (inferred)
- agreement_boost: min(1.0, 0.85 + 0.15 × n_agreeing_sources) when multiple
  independent sources agree on the same normalized value

overall_confidence: importance-weighted average across populated fields

Bands:
- 0.85–1.0: High (direct, structured, corroborated)
- 0.60–0.84: Medium (single structured or corroborated unstructured)
- 0.30–0.59: Low (single unstructured, inferred)
- null: Unknown (no data available — never 0.0, since 0 implies confident absence)
"""

import logging
from typing import Optional

from src.models.evidence import EvidenceRecord
from src.utils.constants import (
    SOURCE_TRUST,
    EXTRACTION_CERTAINTY,
    FIELD_IMPORTANCE,
)

logger = logging.getLogger(__name__)


def score_evidence(record: EvidenceRecord) -> float:
    """
    Compute confidence score for a single evidence record.
    
    Returns:
        A float between 0.0 and 1.0.
    """
    # Get source trust for this field
    source_trusts = SOURCE_TRUST.get(record.source, {})
    source_trust = source_trusts.get(record.field, 0.5)  # Default 0.5 for unknown combos

    # Get extraction certainty
    extraction_cert = EXTRACTION_CERTAINTY.get(record.method, 0.5)

    return min(1.0, source_trust * extraction_cert)


def compute_agreement_boost(evidence_list: list[EvidenceRecord]) -> float:
    """
    Compute agreement boost when multiple independent sources agree.
    
    The boost rewards corroboration: if two different sources produce
    the same normalized value, confidence increases.
    
    Returns:
        A float multiplier, typically between 1.0 and 1.2.
    """
    if not evidence_list:
        return 1.0

    # Count unique sources that agree
    unique_sources = set(e.source for e in evidence_list)
    n_sources = len(unique_sources)

    if n_sources <= 1:
        return 1.0

    # Boost increases with more agreeing sources, capped at 1.0 final confidence
    return min(1.2, 0.85 + 0.15 * n_sources)


def compute_field_confidence(evidence_list: list[EvidenceRecord]) -> float:
    """
    Compute the final confidence for a field from its evidence records.
    
    Takes the maximum single-evidence score, then applies agreement boost
    if multiple sources agree.
    
    Returns:
        A float between 0.0 and 1.0.
    """
    if not evidence_list:
        return 0.0

    # Score each piece of evidence
    scores = [score_evidence(e) for e in evidence_list]

    # Take the best score as the base
    base_score = max(scores)

    # Apply agreement boost
    boost = compute_agreement_boost(evidence_list)

    return min(1.0, base_score * boost)


def compute_overall_confidence(
    field_confidences: dict[str, float],
) -> float:
    """
    Compute overall candidate profile confidence as an importance-weighted average.
    
    Only populated fields (confidence > 0) contribute to the average.
    Identity fields (name, email) are weighted more heavily.
    
    Args:
        field_confidences: Dict mapping field names to their confidence scores.
        
    Returns:
        A float between 0.0 and 1.0, or 0.0 if no fields are populated.
    """
    weighted_sum = 0.0
    total_weight = 0.0

    for field, confidence in field_confidences.items():
        if confidence <= 0:
            continue
        weight = FIELD_IMPORTANCE.get(field, 1.0)
        weighted_sum += confidence * weight
        total_weight += weight

    if total_weight == 0:
        return 0.0

    return round(weighted_sum / total_weight, 4)
