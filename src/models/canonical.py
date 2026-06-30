"""
Canonical profile model — the golden record (Layer 2 output).

This is the single, trusted, merged profile for one candidate, built from
all available evidence through normalization, identity resolution, and
survivorship rules. It matches the default output schema from the assignment.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class Location(BaseModel):
    """Geographic location with ISO-3166 alpha-2 country code."""
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None  # ISO-3166 alpha-2, only if unambiguous


class Links(BaseModel):
    """Profile links for the candidate."""
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: List[str] = Field(default_factory=list)


class Skill(BaseModel):
    """A canonicalized skill with per-skill confidence and source tracking."""
    name: str
    confidence: float = 0.0
    sources: List[str] = Field(default_factory=list)


class Experience(BaseModel):
    """A single work experience entry with YYYY-MM dates."""
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None  # YYYY-MM
    end: Optional[str] = None    # YYYY-MM or null for current
    summary: Optional[str] = None


class Education(BaseModel):
    """A single education entry."""
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None


class ProvenanceEntry(BaseModel):
    """Tracks where a specific field value came from and how it was extracted."""
    field: str
    source: str
    method: str


class CanonicalProfile(BaseModel):
    """
    The golden record — one canonical profile per candidate.
    
    This is the output of Layer 2 (Canonical Engine) and the input to
    Layer 3 (Projection). All fields are normalized, deduplicated, and
    confidence-scored. Array fields are sorted by confidence descending
    for deterministic ordering (emails[0] = highest confidence email).
    """
    candidate_id: str
    full_name: str
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)  # E.164 format
    location: Location = Field(default_factory=Location)
    links: Links = Field(default_factory=Links)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[Skill] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    provenance: List[ProvenanceEntry] = Field(default_factory=list)
    overall_confidence: float = 0.0
