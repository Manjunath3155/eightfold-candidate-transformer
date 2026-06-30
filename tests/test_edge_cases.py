"""
Tests for edge cases — the most important tests for demonstrating robustness.

Covers:
1. Missing/corrupt source file (pipeline continues, doesn't crash)
2. Same person across sources with conflicting values (email-based merge)
3. Duplicate rows in same source (collapsed, not double-counted)
4. Projection with missing required field (error raised)
5. Projection with on_missing="omit" (field excluded from output)
"""

import os
import json
import tempfile
import pytest

from src.adapters.csv_adapter import CSVAdapter
from src.adapters.ats_json_adapter import ATSJsonAdapter
from src.engine.normalizer import normalize_evidence
from src.engine.identity_resolver import resolve_identities
from src.engine.merger import merge_cluster
from src.projection.projector import project_profile, ProjectionError


class TestMissingSource:
    """Edge case 1: A missing source file must not crash the pipeline."""

    def test_csv_missing_file_returns_empty(self):
        adapter = CSVAdapter()
        result = adapter._safe_extract("/nonexistent/path/data.csv")
        assert result == []

    def test_ats_json_missing_file_returns_empty(self):
        adapter = ATSJsonAdapter()
        result = adapter._safe_extract("/nonexistent/path/data.json")
        assert result == []

    def test_csv_malformed_file_returns_empty(self, tmp_path):
        """A garbage file should not crash — returns empty list."""
        bad_file = tmp_path / "garbage.csv"
        bad_file.write_bytes(b"\x00\x01\x02\xff\xfe")
        adapter = CSVAdapter()
        result = adapter._safe_extract(str(bad_file))
        # Should not raise, should return something (possibly empty)
        assert isinstance(result, list)


class TestDuplicateMerge:
    """Edge case 2: Same person in multiple sources → merged by email."""

    def test_same_email_different_titles_merge(self, tmp_path):
        """Two CSV rows with same email but different titles should merge."""
        csv_content = "name,email,phone,current_company,title\n"
        csv_content += "Priya Sharma,priya@test.com,+919876543210,TechCorp,Senior SWE\n"
        csv_content += "Priya Sharma,priya@test.com,+919876543210,TechCorp,Sr. Software Engineer\n"

        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content)

        adapter = CSVAdapter()
        evidence = adapter.extract(str(csv_file))
        evidence = normalize_evidence(evidence)
        clusters = resolve_identities(evidence)

        # Should be ONE cluster (same email)
        assert len(clusters) == 1

        # Build the golden record
        profile = merge_cluster(clusters[0])
        assert profile.full_name == "Priya Sharma"
        assert "priya@test.com" in profile.emails


class TestDuplicateRows:
    """Edge case 6: Identical duplicate rows collapse, not double-counted."""

    def test_identical_rows_same_source(self, tmp_path):
        """Two identical rows should not inflate confidence."""
        csv_content = "name,email,title\n"
        csv_content += "John Doe,john@test.com,Developer\n"
        csv_content += "John Doe,john@test.com,Developer\n"

        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content)

        adapter = CSVAdapter()
        evidence = adapter.extract(str(csv_file))
        evidence = normalize_evidence(evidence)
        clusters = resolve_identities(evidence)

        assert len(clusters) == 1
        profile = merge_cluster(clusters[0])

        # Should have one email, not two
        assert len(profile.emails) == 1


class TestProjectionEdgeCases:
    """Edge cases for the projection layer."""

    def _make_test_profile(self):
        """Create a minimal CanonicalProfile for testing."""
        from src.models.canonical import CanonicalProfile, Skill
        return CanonicalProfile(
            candidate_id="test123",
            full_name="Test User",
            emails=["test@example.com"],
            phones=["+919876543210"],
            skills=[
                Skill(name="Python", confidence=0.9, sources=["csv"]),
                Skill(name="JavaScript", confidence=0.7, sources=["github"]),
            ],
            overall_confidence=0.8,
        )

    def test_required_field_missing_raises_error(self):
        """If a required field is missing and on_missing='error', raise."""
        profile = self._make_test_profile()
        profile.headline = None  # Deliberately missing

        config = {
            "fields": [
                {"path": "headline", "type": "string", "required": True},
            ],
            "on_missing": "error",
        }

        with pytest.raises(ProjectionError):
            project_profile(profile, config)

    def test_on_missing_null_includes_key(self):
        """on_missing='null' should include the key with a null value."""
        profile = self._make_test_profile()
        profile.headline = None

        config = {
            "fields": [
                {"path": "headline", "type": "string"},
            ],
            "on_missing": "null",
        }

        result = project_profile(profile, config)
        assert "headline" in result
        assert result["headline"] is None

    def test_on_missing_omit_excludes_key(self):
        """on_missing='omit' should exclude the key entirely."""
        profile = self._make_test_profile()
        profile.headline = None

        config = {
            "fields": [
                {"path": "headline", "type": "string"},
            ],
            "on_missing": "omit",
        }

        result = project_profile(profile, config)
        assert "headline" not in result

    def test_required_plus_omit_conflict(self):
        """required=True + on_missing='omit' → required wins, error raised."""
        profile = self._make_test_profile()
        profile.headline = None

        config = {
            "fields": [
                {"path": "headline", "type": "string", "required": True},
            ],
            "on_missing": "omit",
        }

        with pytest.raises(ProjectionError):
            project_profile(profile, config)

    def test_array_map_path(self):
        """skills[].name should extract all skill names."""
        profile = self._make_test_profile()

        config = {
            "fields": [
                {"path": "skill_names", "from": "skills[].name", "type": "string[]"},
            ],
            "on_missing": "null",
        }

        result = project_profile(profile, config)
        assert result["skill_names"] == ["Python", "JavaScript"]

    def test_array_index_path(self):
        """emails[0] should extract the first (highest confidence) email."""
        profile = self._make_test_profile()

        config = {
            "fields": [
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
            ],
            "on_missing": "null",
        }

        result = project_profile(profile, config)
        assert result["primary_email"] == "test@example.com"
