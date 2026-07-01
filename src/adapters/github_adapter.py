"""
GitHub adapter — extracts evidence from GitHub public REST API.

Fetches:
- User profile: name, bio (→ headline), location, email, blog, company
- Repos: language usage across repos → skills
  
Handles two distinct failure modes:
- HTTP 404: user does not exist → fields tagged method='not_found'
- HTTP 403/429: rate limited (~60 req/hr unauthenticated) → method='rate_limited'
These are meaningfully different and tagged accordingly in provenance.
"""

import logging
import os
from typing import List

import requests

from src.adapters.base import BaseAdapter
from src.models.evidence import EvidenceRecord

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"
REPOS_PER_PAGE = 30  # Enough to get a representative language sample


def _build_headers() -> dict[str, str]:
    """Build API request headers, with optional token for higher rate limits.
    
    Unauthenticated: 60 requests/hour.
    With GITHUB_TOKEN env var: 5000 requests/hour.
    """
    headers = {"Accept": "application/vnd.github.v3+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class GitHubAdapter(BaseAdapter):
    """Adapter for GitHub public REST API."""

    SOURCE_NAME = "github_api"

    def extract(self, source_path: str) -> List[EvidenceRecord]:
        """
        Extract evidence from GitHub profiles.
        
        Args:
            source_path: Path to a text file with one GitHub username per line,
                         OR a single GitHub username string.
        """
        records: List[EvidenceRecord] = []

        # Read usernames from file or treat as single username
        usernames = self._read_usernames(source_path)

        for username in usernames:
            username = username.strip().rstrip("/")
            # Handle full URLs: extract username
            if "/" in username:
                username = username.split("/")[-1]
            if not username:
                continue

            profile_records = self._fetch_profile(username)
            records.extend(profile_records)

        logger.info(f"[{self.SOURCE_NAME}] Extracted {len(records)} evidence records")
        return records

    def _read_usernames(self, source_path: str) -> List[str]:
        """Read GitHub usernames from a file (one per line) or return as single-item list."""
        try:
            with open(source_path, "r", encoding="utf-8") as f:
                usernames = [line.strip() for line in f if line.strip() and not line.startswith("#")]
            return usernames
        except FileNotFoundError:
            # Maybe it's a direct username string
            if "/" not in source_path and "." not in source_path:
                return [source_path]
            logger.warning(f"[{self.SOURCE_NAME}] File not found: {source_path}")
            return []
        except Exception as e:
            logger.warning(f"[{self.SOURCE_NAME}] Error reading {source_path}: {e}")
            return []

    def _fetch_profile(self, username: str) -> List[EvidenceRecord]:
        """Fetch a single GitHub user's profile and repos."""
        records: List[EvidenceRecord] = []
        candidate_key = None  # Will be set from profile data

        # --- Fetch user profile ---
        try:
            resp = requests.get(
                f"{GITHUB_API_BASE}/users/{username}",
                headers=_build_headers(),
                timeout=10,
            )

            if resp.status_code == 404:
                logger.warning(f"[{self.SOURCE_NAME}] User not found: {username}")
                return [EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="not_found",
                    field="full_name",
                    raw_value=None,
                    candidate_key=username,
                )]

            if resp.status_code == 429:
                # Explicit rate limit response
                logger.warning(f"[{self.SOURCE_NAME}] Rate limited (429) for user: {username}")
                return [EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="rate_limited",
                    field="full_name",
                    raw_value=None,
                    candidate_key=username,
                )]

            if resp.status_code == 403:
                # 403 can mean rate limit OR genuine forbidden (private, IP block, etc.)
                # Check x-ratelimit-remaining header to distinguish.
                remaining = resp.headers.get("x-ratelimit-remaining")
                if remaining is not None and int(remaining) == 0:
                    method = "rate_limited"
                    logger.warning(f"[{self.SOURCE_NAME}] Rate limited (403, x-ratelimit-remaining=0) for user: {username}")
                else:
                    method = "forbidden"
                    logger.warning(f"[{self.SOURCE_NAME}] Forbidden (403) for user: {username}")
                return [EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method=method,
                    field="full_name",
                    raw_value=None,
                    candidate_key=username,
                )]

            if resp.status_code == 401:
                logger.warning(
                    f"[{self.SOURCE_NAME}] Unauthorized (401) for user: {username}. "
                    f"Set GITHUB_TOKEN env var for authenticated access."
                )
                return [EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="auth_required",
                    field="full_name",
                    raw_value=None,
                    candidate_key=username,
                )]

            resp.raise_for_status()
            profile = resp.json()

            # Extract profile fields
            candidate_key = profile.get("email") or profile.get("name") or username

            if profile.get("name"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="full_name",
                    raw_value=profile["name"],
                    candidate_key=candidate_key,
                ))

            if profile.get("email"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="emails",
                    raw_value=profile["email"],
                    candidate_key=candidate_key,
                ))

            if profile.get("bio"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="headline",
                    raw_value=profile["bio"],
                    candidate_key=candidate_key,
                ))

            if profile.get("location"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="location",
                    raw_value=profile["location"],
                    candidate_key=candidate_key,
                ))

            if profile.get("company"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="company",
                    raw_value=profile["company"].lstrip("@"),  # GitHub prefixes with @
                    candidate_key=candidate_key,
                ))

            # Add GitHub profile link
            if profile.get("html_url"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="links_github",
                    raw_value=profile["html_url"],
                    candidate_key=candidate_key,
                ))

            if profile.get("blog"):
                records.append(EvidenceRecord(
                    source=self.SOURCE_NAME,
                    method="api_field",
                    field="links_portfolio",
                    raw_value=profile["blog"],
                    candidate_key=candidate_key,
                ))

        except requests.RequestException as e:
            logger.warning(f"[{self.SOURCE_NAME}] Network error fetching {username}: {e}")
            return records

        # --- Fetch repos for language/skills extraction ---
        try:
            resp = requests.get(
                f"{GITHUB_API_BASE}/users/{username}/repos",
                params={"sort": "updated", "per_page": REPOS_PER_PAGE, "type": "owner"},
                headers=_build_headers(),
                timeout=10,
            )

            if resp.status_code == 200:
                repos = resp.json()
                language_counts: dict[str, int] = {}

                for repo in repos:
                    if isinstance(repo, dict) and not repo.get("fork", False):
                        lang = repo.get("language")
                        if lang:
                            language_counts[lang] = language_counts.get(lang, 0) + 1

                # Each language becomes a skill evidence record
                for lang, count in sorted(language_counts.items(), key=lambda x: -x[1]):
                    records.append(EvidenceRecord(
                        source=self.SOURCE_NAME,
                        method="api_field",
                        field="skills",
                        raw_value=lang,
                        candidate_key=candidate_key,
                        extra={"repo_count": count},
                    ))

        except requests.RequestException as e:
            logger.warning(f"[{self.SOURCE_NAME}] Error fetching repos for {username}: {e}")

        return records
