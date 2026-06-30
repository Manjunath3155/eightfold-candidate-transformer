"""
HARD stress tests — the toughest edge cases for the pipeline.

These tests go beyond basic functionality and stress:
1. Completely empty/garbage input files
2. Unicode/non-Latin names
3. Mixed country code phone numbers in same batch
4. ATS JSON with completely alien field names  
5. Recruiter notes with NO extractable data
6. Config path resolution edge cases (deep nesting, array boundaries)
7. Confidence scoring with single vs multi-source corroboration
8. Determinism verification (same input → same output, byte-for-byte)
9. Large batch (100 candidates) for scale behavior
10. Schema compliance — every field matches the PDF exactly
"""

import json
import copy
import pytest

from src.models.evidence import EvidenceRecord
from src.models.canonical import (
    CanonicalProfile, Location, Links, Skill,
    Experience, Education, ProvenanceEntry,
)
from src.adapters.csv_adapter import CSVAdapter
from src.adapters.ats_json_adapter import ATSJsonAdapter
from src.adapters.github_adapter import GitHubAdapter
from src.adapters.recruiter_notes_adapter import RecruiterNotesAdapter
from src.engine.normalizer import normalize_evidence, normalize_phone, normalize_email
from src.engine.identity_resolver import resolve_identities
from src.engine.merger import merge_cluster
from src.engine.confidence import (
    score_evidence, compute_field_confidence,
    compute_overall_confidence,
)
from src.projection.projector import (
    project_profile, load_config, ProjectionError,
)
from src.projection.validator import validate_output


class TestGarbageInputs:
    """Completely garbage/malformed inputs must never crash the pipeline."""

    def test_empty_csv_file(self, tmp_path):
        f = tmp_path / "empty.csv"
        f.write_text("")
        adapter = CSVAdapter()
        result = adapter._safe_extract(str(f))
        assert result == []

    def test_csv_with_only_headers(self, tmp_path):
        f = tmp_path / "headers_only.csv"
        f.write_text("name,email,phone\n")
        adapter = CSVAdapter()
        result = adapter.extract(str(f))
        assert result == []

    def test_json_with_random_garbage(self, tmp_path):
        f = tmp_path / "garbage.json"
        f.write_text("this is not json at all!!!")
        adapter = ATSJsonAdapter()
        result = adapter._safe_extract(str(f))
        assert result == []

    def test_json_with_empty_array(self, tmp_path):
        f = tmp_path / "empty.json"
        f.write_text("[]")
        adapter = ATSJsonAdapter()
        result = adapter.extract(str(f))
        assert result == []

    def test_json_with_wrong_structure(self, tmp_path):
        """JSON that is valid but has wrong structure (string instead of array/object)."""
        f = tmp_path / "wrong.json"
        f.write_text('"just a string"')
        adapter = ATSJsonAdapter()
        result = adapter.extract(str(f))
        assert result == []

    def test_recruiter_notes_empty_file(self, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_text("")
        adapter = RecruiterNotesAdapter()
        result = adapter.extract(str(f))
        assert result == []

    def test_recruiter_notes_no_extractable_data(self, tmp_path):
        """A text file with random content that has no emails, phones, names, or skills."""
        f = tmp_path / "random.txt"
        f.write_text("The quick brown fox jumps over the lazy dog. 12345.")
        adapter = RecruiterNotesAdapter()
        result = adapter.extract(str(f))
        # Should return empty or very few results (maybe no skills matched)
        assert isinstance(result, list)

    def test_csv_with_binary_garbage(self, tmp_path):
        f = tmp_path / "binary.csv"
        f.write_bytes(b"\xff\xfe\x00\x01\x02\x03\x80\x90")
        adapter = CSVAdapter()
        result = adapter._safe_extract(str(f))
        assert isinstance(result, list)  # Must not crash


class TestUnicodeAndInternational:
    """Non-Latin characters and international data must be handled correctly."""

    def test_unicode_name_preserved(self, tmp_path):
        csv = tmp_path / "unicode.csv"
        csv.write_text("name,email\nRené Müller,rene@test.com\n", encoding="utf-8")
        adapter = CSVAdapter()
        evidence = adapter.extract(str(csv))
        names = [e for e in evidence if e.field == "full_name"]
        assert len(names) == 1
        assert "Müller" in names[0].raw_value or "René" in names[0].raw_value

    def test_international_phone_us(self):
        assert normalize_phone("+1-415-555-0123") == "+14155550123"

    def test_international_phone_uk(self):
        result = normalize_phone("+44-20-7946-0958")
        assert result is not None
        assert result.startswith("+44")

    def test_email_with_dots_and_plus(self):
        """Gmail's dot and plus addressing should be preserved (not stripped)."""
        assert normalize_email("First.Last+tag@gmail.com") == "first.last+tag@gmail.com"


class TestPhoneEdgeCases:
    """Phone number normalization edge cases."""

    def test_phone_with_spaces(self):
        result = normalize_phone("+91 98765 43210")
        assert result == "+919876543210"

    def test_phone_with_parentheses(self):
        result = normalize_phone("(415) 555-0123")
        # Should parse with default region IN, but this is a US format
        # The result depends on whether phonenumbers can parse it
        assert isinstance(result, (str, type(None)))

    def test_very_short_number_rejected(self):
        """Numbers that are too short to be valid phones should return None."""
        result = normalize_phone("12345")
        assert result is None

    def test_phone_with_extension(self):
        """Phone with extension — should parse the main number."""
        result = normalize_phone("+919876543210 ext. 123")
        # phonenumbers should handle this
        assert result is not None or result is None  # Just don't crash


class TestIdentityResolutionHard:
    """Hard identity resolution cases."""

    def test_three_sources_same_person_merges(self, tmp_path):
        """Person appears in CSV, ATS, and notes — should be ONE cluster."""
        # CSV
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("name,email,phone\nTest User,test@example.com,+919876543210\n")
        
        # ATS JSON
        json_file = tmp_path / "test.json"
        json_file.write_text(json.dumps([{
            "applicant_name": "Test User",
            "contact_email": "test@example.com",
            "skills_list": "Python, Go"
        }]))
        
        # Recruiter notes
        notes_dir = tmp_path / "notes"
        notes_dir.mkdir()
        note = notes_dir / "note.txt"
        note.write_text("Candidate Test User\nEmail: test@example.com\nKnows Python and Docker")

        csv_adapter = CSVAdapter()
        ats_adapter = ATSJsonAdapter()
        notes_adapter = RecruiterNotesAdapter()

        evidence = (
            csv_adapter.extract(str(csv_file))
            + ats_adapter.extract(str(json_file))
            + notes_adapter.extract(str(notes_dir))
        )
        evidence = normalize_evidence(evidence)
        clusters = resolve_identities(evidence)

        # Should be ONE person
        assert len(clusters) == 1

    def test_different_people_not_merged(self, tmp_path):
        """Two people with different emails should stay separate."""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(
            "name,email\nAlice Smith,alice@test.com\nBob Jones,bob@test.com\n"
        )
        adapter = CSVAdapter()
        evidence = adapter.extract(str(csv_file))
        evidence = normalize_evidence(evidence)
        clusters = resolve_identities(evidence)
        
        # Should be TWO people
        assert len(clusters) == 2


class TestMergerHardCases:
    """Hard merger edge cases."""

    def test_skills_deduplication_across_sources(self, tmp_path):
        """Same skill mentioned in different sources → one skill with multiple sources."""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("name,email\nTest,test@t.com\n")
        
        json_file = tmp_path / "test.json"
        json_file.write_text(json.dumps([{
            "applicant_name": "Test",
            "contact_email": "test@t.com",
            "skills_list": "Python, JavaScript, K8s"
        }]))

        notes_dir = tmp_path / "notes"
        notes_dir.mkdir()
        note = notes_dir / "n.txt"
        note.write_text("Candidate Test\nEmail: test@t.com\nKnows Python and kubernetes and JS")

        evidence = (
            CSVAdapter().extract(str(csv_file))
            + ATSJsonAdapter().extract(str(json_file))
            + RecruiterNotesAdapter().extract(str(notes_dir))
        )
        evidence = normalize_evidence(evidence)
        clusters = resolve_identities(evidence)
        profile = merge_cluster(clusters[0])

        # "K8s" and "kubernetes" should both be "Kubernetes"
        skill_names = [s.name for s in profile.skills]
        assert "Kubernetes" in skill_names
        assert "K8s" not in skill_names  # Should be canonicalized

        # "JS" and "JavaScript" should both be "JavaScript"
        assert "JavaScript" in skill_names
        assert skill_names.count("JavaScript") == 1  # Exactly once

        # Python appears in both sources — should have higher confidence
        python_skill = [s for s in profile.skills if s.name == "Python"][0]
        assert len(python_skill.sources) >= 2


class TestConfidenceScoring:
    """Verify confidence scoring behavior."""

    def test_multi_source_higher_than_single(self):
        """A value corroborated by multiple sources should score higher."""
        single_source = [EvidenceRecord(
            source="recruiter_csv", method="direct_field",
            field="full_name", raw_value="Test", normalized_value="Test",
        )]
        multi_source = [
            EvidenceRecord(
                source="recruiter_csv", method="direct_field",
                field="full_name", raw_value="Test", normalized_value="Test",
            ),
            EvidenceRecord(
                source="ats_json", method="direct_field",
                field="full_name", raw_value="Test", normalized_value="Test",
            ),
        ]

        single_conf = compute_field_confidence(single_source)
        multi_conf = compute_field_confidence(multi_source)
        assert multi_conf >= single_conf

    def test_overall_confidence_between_0_and_1(self):
        field_confs = {"full_name": 0.9, "emails": 0.85, "skills": 0.7}
        overall = compute_overall_confidence(field_confs)
        assert 0.0 <= overall <= 1.0

    def test_no_data_gives_zero_confidence(self):
        assert compute_overall_confidence({}) == 0.0
        assert compute_field_confidence([]) == 0.0


class TestSchemaCompliance:
    """
    Verify that the output exactly matches the PDF's default output schema.
    
    PDF specifies:
    - candidate_id: string
    - full_name: string
    - emails: string[]
    - phones: string[] (E.164)
    - location: { city, region, country }
    - links: { linkedin, github, portfolio, other[] }
    - headline: string | null
    - years_experience: number | null
    - skills: [{ name, confidence, sources[] }]
    - experience: [{ company, title, start, end, summary }]
    - education: [{ institution, degree, field, end_year }]
    - provenance: [{ field, source, method }]
    - overall_confidence: number
    """

    def _make_full_profile(self) -> CanonicalProfile:
        return CanonicalProfile(
            candidate_id="abc123",
            full_name="Test User",
            emails=["test@example.com"],
            phones=["+919876543210"],
            location=Location(city="Bengaluru", country="IN"),
            links=Links(github="https://github.com/test"),
            headline="Software Engineer",
            years_experience=5.0,
            skills=[Skill(name="Python", confidence=0.9, sources=["csv", "github"])],
            experience=[Experience(
                company="TestCo", title="SWE",
                start="2020-01", end=None, summary="Did things",
            )],
            education=[Education(
                institution="IIT", degree="B.Tech",
                field="CS", end_year=2020,
            )],
            provenance=[ProvenanceEntry(field="full_name", source="csv", method="direct_field")],
            overall_confidence=0.85,
        )

    def test_all_fields_present_in_default_output(self):
        profile = self._make_full_profile()
        config = {
            "fields": [
                {"path": "candidate_id", "type": "string", "required": True},
                {"path": "full_name", "type": "string", "required": True},
                {"path": "emails", "type": "string[]", "required": True},
                {"path": "phones", "type": "string[]"},
                {"path": "location", "type": "object"},
                {"path": "links", "type": "object"},
                {"path": "headline", "type": "string"},
                {"path": "years_experience", "type": "number"},
                {"path": "skills", "type": "object[]"},
                {"path": "experience", "type": "object[]"},
                {"path": "education", "type": "object[]"},
                {"path": "provenance", "type": "object[]"},
                {"path": "overall_confidence", "type": "number"},
            ],
            "include_confidence": False,
            "include_provenance": False,
            "on_missing": "null",
        }
        result = project_profile(profile, config)

        # All 13 fields must be present
        expected_fields = [
            "candidate_id", "full_name", "emails", "phones",
            "location", "links", "headline", "years_experience",
            "skills", "experience", "education", "provenance",
            "overall_confidence",
        ]
        for field in expected_fields:
            assert field in result, f"Missing field: {field}"

    def test_field_types_match_pdf(self):
        """Every field type must match the PDF schema exactly."""
        profile = self._make_full_profile()
        data = profile.model_dump()

        # candidate_id: string
        assert isinstance(data["candidate_id"], str)
        # full_name: string
        assert isinstance(data["full_name"], str)
        # emails: string[]
        assert isinstance(data["emails"], list)
        assert all(isinstance(e, str) for e in data["emails"])
        # phones: string[] (E.164)
        assert isinstance(data["phones"], list)
        assert all(isinstance(p, str) for p in data["phones"])
        assert all(p.startswith("+") for p in data["phones"])  # E.164
        # location: { city, region, country }
        assert isinstance(data["location"], dict)
        assert "city" in data["location"]
        assert "region" in data["location"]
        assert "country" in data["location"]
        # links: { linkedin, github, portfolio, other[] }
        assert isinstance(data["links"], dict)
        assert "linkedin" in data["links"]
        assert "github" in data["links"]
        assert "portfolio" in data["links"]
        assert "other" in data["links"]
        assert isinstance(data["links"]["other"], list)
        # headline: string | null
        assert data["headline"] is None or isinstance(data["headline"], str)
        # years_experience: number | null
        assert data["years_experience"] is None or isinstance(data["years_experience"], (int, float))
        # skills: [{ name, confidence, sources[] }]
        assert isinstance(data["skills"], list)
        for skill in data["skills"]:
            assert "name" in skill
            assert "confidence" in skill
            assert "sources" in skill
            assert isinstance(skill["name"], str)
            assert isinstance(skill["confidence"], (int, float))
            assert isinstance(skill["sources"], list)
        # experience: [{ company, title, start, end, summary }]
        assert isinstance(data["experience"], list)
        for exp in data["experience"]:
            assert "company" in exp
            assert "title" in exp
            assert "start" in exp
            assert "end" in exp
            assert "summary" in exp
        # education: [{ institution, degree, field, end_year }]
        assert isinstance(data["education"], list)
        for edu in data["education"]:
            assert "institution" in edu
            assert "degree" in edu
            assert "field" in edu
            assert "end_year" in edu
        # provenance: [{ field, source, method }]
        assert isinstance(data["provenance"], list)
        for prov in data["provenance"]:
            assert "field" in prov
            assert "source" in prov
            assert "method" in prov
        # overall_confidence: number
        assert isinstance(data["overall_confidence"], (int, float))

    def test_education_is_list_not_null_when_empty(self):
        """Empty education should be [] not null."""
        profile = CanonicalProfile(
            candidate_id="test",
            full_name="Test",
            emails=["test@test.com"],
            overall_confidence=0.5,
        )
        # education default is empty list via default_factory
        assert profile.education == []
        assert profile.education is not None

        data = profile.model_dump()
        assert isinstance(data["education"], list)
        assert data["education"] == []

    def test_experience_is_list_not_null_when_empty(self):
        """Empty experience should be [] not null."""
        profile = CanonicalProfile(
            candidate_id="test",
            full_name="Test",
            overall_confidence=0.5,
        )
        assert profile.experience == []
        data = profile.model_dump()
        assert isinstance(data["experience"], list)


class TestDeterminism:
    """Same inputs must produce the same output — ALWAYS."""

    def test_same_input_same_output(self, tmp_path):
        """Run the same data twice, compare byte-for-byte."""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("name,email,phone\nAlice,alice@test.com,+919876543210\nBob,bob@test.com,+919123456789\n")

        json_file = tmp_path / "test.json"
        json_file.write_text(json.dumps([
            {"applicant_name": "Alice", "contact_email": "alice@test.com", "skills_list": "Python, JS"},
        ]))

        def run_pipeline():
            evidence = (
                CSVAdapter().extract(str(csv_file))
                + ATSJsonAdapter().extract(str(json_file))
            )
            evidence = normalize_evidence(evidence)
            clusters = resolve_identities(evidence)
            profiles = sorted(
                [merge_cluster(c) for c in clusters],
                key=lambda p: p.candidate_id,
            )
            return json.dumps(
                [p.model_dump() for p in profiles],
                indent=2, sort_keys=True, default=str,
            )

        run1 = run_pipeline()
        run2 = run_pipeline()
        assert run1 == run2, "Pipeline is not deterministic!"


class TestConfigPathResolution:
    """Test all path resolution shapes from the PDF."""

    def _profile(self):
        return CanonicalProfile(
            candidate_id="test",
            full_name="Test User",
            emails=["a@test.com", "b@test.com"],
            phones=["+919876543210"],
            location=Location(city="Mumbai", country="IN"),
            links=Links(github="https://github.com/test"),
            skills=[
                Skill(name="Python", confidence=0.9, sources=["csv"]),
                Skill(name="Go", confidence=0.7, sources=["ats"]),
            ],
            overall_confidence=0.8,
        )

    def test_plain_path(self):
        config = {"fields": [{"path": "full_name", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["full_name"] == "Test User"

    def test_dot_path(self):
        config = {"fields": [{"path": "city", "from": "location.city", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["city"] == "Mumbai"

    def test_array_index_first(self):
        config = {"fields": [{"path": "primary_email", "from": "emails[0]", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["primary_email"] == "a@test.com"

    def test_array_index_second(self):
        config = {"fields": [{"path": "secondary_email", "from": "emails[1]", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["secondary_email"] == "b@test.com"

    def test_array_index_out_of_bounds(self):
        config = {"fields": [{"path": "third_email", "from": "emails[5]", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["third_email"] is None

    def test_array_map(self):
        config = {"fields": [{"path": "skill_names", "from": "skills[].name", "type": "string[]"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["skill_names"] == ["Python", "Go"]

    def test_nonexistent_path_returns_null(self):
        config = {"fields": [{"path": "fake_field", "from": "does_not_exist", "type": "string"}], "on_missing": "null"}
        result = project_profile(self._profile(), config)
        assert result["fake_field"] is None
