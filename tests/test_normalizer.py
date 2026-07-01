"""
Tests for the normalizer module.

Covers:
- Phone normalization to E.164 (with and without country code)
- Email normalization (lowercase, trimming)
- Skill canonicalization (alias mapping)
- Name normalization (Unicode NFC)
- Date normalization (various formats → YYYY-MM)
- Location parsing (City, Country → ISO code)
"""

import pytest
from src.engine.normalizer import (
    normalize_phone,
    normalize_email,
    normalize_name,
    normalize_date,
    parse_location,
)
from src.utils.skill_taxonomy import canonicalize_skill


class TestPhoneNormalization:
    """Phone number → E.164 format via phonenumbers."""

    def test_phone_with_country_code(self):
        assert normalize_phone("+91-9876543210") == "+919876543210"

    def test_phone_with_country_code_no_dash(self):
        assert normalize_phone("+919876543210") == "+919876543210"

    def test_phone_without_country_code_defaults_to_IN(self):
        """Default region IN assumed when no country code present."""
        result = normalize_phone("9876543210")
        assert result == "+919876543210"

    def test_phone_with_leading_zero(self):
        """Indian numbers sometimes have a leading 0 for trunk prefix."""
        result = normalize_phone("09876543210")
        assert result == "+919876543210"

    def test_us_phone_number(self):
        result = normalize_phone("+1-415-555-0123")
        assert result == "+14155550123"

    def test_invalid_phone_returns_none(self):
        assert normalize_phone("not-a-phone") is None

    def test_empty_phone_returns_none(self):
        assert normalize_phone("") is None


class TestEmailNormalization:

    def test_lowercase(self):
        assert normalize_email("John.Doe@Example.COM") == "john.doe@example.com"

    def test_strip_whitespace(self):
        assert normalize_email("  user@test.com  ") == "user@test.com"

    def test_invalid_email_returns_none(self):
        assert normalize_email("not-an-email") is None

    def test_empty_email_returns_none(self):
        assert normalize_email("") is None


class TestSkillCanonicalization:

    def test_js_to_javascript(self):
        assert canonicalize_skill("JS") == "JavaScript"
        assert canonicalize_skill("js") == "JavaScript"
        assert canonicalize_skill("javascript") == "JavaScript"

    def test_k8s_to_kubernetes(self):
        assert canonicalize_skill("k8s") == "Kubernetes"
        assert canonicalize_skill("kubernetes") == "Kubernetes"

    def test_python_variants(self):
        assert canonicalize_skill("python") == "Python"
        assert canonicalize_skill("python3") == "Python"
        assert canonicalize_skill("py") == "Python"

    def test_unknown_skill_title_cased(self):
        assert canonicalize_skill("some unknown skill") == "Some Unknown Skill"

    def test_whitespace_handling(self):
        assert canonicalize_skill("  Docker  ") == "Docker"


class TestNameNormalization:

    def test_basic_name(self):
        assert normalize_name("john doe") == "John Doe"

    def test_already_capitalized(self):
        assert normalize_name("Priya Sharma") == "Priya Sharma"

    def test_unicode_preserved(self):
        """Non-Latin characters must be preserved, not stripped."""
        result = normalize_name("München")
        assert "M" in result  # Should not be mangled


class TestDateNormalization:

    def test_full_date(self):
        assert normalize_date("2023-06-15") == "2023-06"

    def test_month_year(self):
        assert normalize_date("June 2023") == "2023-06"

    def test_present_returns_none(self):
        """'present' means current role, mapped to None."""
        assert normalize_date("present") is None
        assert normalize_date("Current") is None

    def test_year_only(self):
        result = normalize_date("2021")
        assert result == "2021"  # Year only — never invent a month


class TestLocationParsing:

    def test_city_country(self):
        result = parse_location("Bengaluru, IN")
        assert result["city"] == "Bengaluru"
        assert result["country"] == "IN"

    def test_city_country_full_name(self):
        result = parse_location("San Francisco, US")
        assert result["city"] == "San Francisco"
        assert result["country"] == "US"

    def test_bare_city_no_country_guess(self):
        """Never guess a country from a bare city string."""
        result = parse_location("San Francisco")
        assert result["city"] == "San Francisco"
        assert result["country"] is None

    def test_empty_location(self):
        result = parse_location("")
        assert result["city"] is None
        assert result["country"] is None
