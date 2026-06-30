"""
Projector — Layer 3: config-driven output reshaping.

Takes a CanonicalProfile (golden record from Layer 2) plus a runtime config
and produces a reshaped output. This layer NEVER touches or mutates the
golden record — it only reads from it.

The config JSON controls:
- Which fields to include (select a subset)
- Renaming/remapping via the "from" key
- Per-field normalization overrides
- Missing value policy (null | omit | error)
- Whether to include provenance and confidence

Path resolution supports three shapes:
1. Plain: "full_name" → profile.full_name
2. Dot: "location.city" → profile.location.city
3. Array map: "skills[].name" → [s.name for s in profile.skills]
"""

import json
import logging
from typing import Any, Optional

from src.models.canonical import CanonicalProfile
from src.utils.skill_taxonomy import canonicalize_skill
from src.engine.normalizer import normalize_phone

logger = logging.getLogger(__name__)


class ProjectionError(Exception):
    """Raised when a required field is missing and on_missing is 'error'."""
    pass


def load_config(config_path: str) -> dict:
    """Load and validate a projection config from a JSON file."""
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # Validate required top-level keys
    if "fields" not in config:
        raise ValueError(f"Config missing 'fields' key: {config_path}")

    return config


def project_profile(
    profile: CanonicalProfile,
    config: dict,
) -> dict[str, Any]:
    """
    Project a canonical profile through a runtime config.
    
    Args:
        profile: The golden record to project.
        config: The projection config dict.
        
    Returns:
        A dict matching the config's requested shape.
        
    Raises:
        ProjectionError: If a required field is missing and on_missing is 'error',
                         or if required=True conflicts with on_missing='omit'.
    """
    result: dict[str, Any] = {}
    on_missing = config.get("on_missing", "null")
    include_confidence = config.get("include_confidence", False)
    include_provenance = config.get("include_provenance", False)

    # Convert profile to dict for path resolution
    profile_dict = profile.model_dump()

    for field_spec in config.get("fields", []):
        path = field_spec["path"]
        from_path = field_spec.get("from", path)
        field_type = field_spec.get("type", "string")
        required = field_spec.get("required", False)
        normalize = field_spec.get("normalize")
        field_on_missing = field_spec.get("on_missing", on_missing)

        # Resolve the value from the golden record
        value = _resolve_path(profile_dict, from_path)

        # Apply per-field normalization if requested
        if value is not None and normalize:
            value = _apply_normalization(value, normalize)

        # Handle missing values — only None is considered "missing".
        # Empty arrays [] and empty dicts {} are valid output 
        # (e.g., education: [] means "no education data", not "unknown").
        if value is None:
            # Conflict resolution: required=True + on_missing="omit" → error
            # (silently dropping a required field is itself "confidently wrong")
            if required and field_on_missing == "omit":
                raise ProjectionError(
                    f"Required field '{path}' is missing and on_missing is 'omit'. "
                    f"This conflict is treated as an error: silently dropping a "
                    f"required field would produce a confidently wrong output."
                )

            if required and field_on_missing == "error":
                raise ProjectionError(
                    f"Required field '{path}' (from '{from_path}') is missing."
                )

            if field_on_missing == "omit":
                continue  # Skip this field entirely
            elif field_on_missing == "error":
                raise ProjectionError(
                    f"Field '{path}' (from '{from_path}') is missing and on_missing is 'error'."
                )
            else:  # "null" — include the key with null value
                result[path] = None
                continue

        result[path] = value

    # Add confidence if requested
    if include_confidence:
        result["overall_confidence"] = profile.overall_confidence

    # Add provenance if requested
    if include_provenance:
        result["provenance"] = [
            p.model_dump() for p in profile.provenance
        ]

    return result


def _resolve_path(data: dict, path: str) -> Any:
    """
    Resolve a config path against the profile dict.
    
    Supports three path shapes:
    1. Plain: "full_name" → data["full_name"]
    2. Dot: "location.city" → data["location"]["city"]
    3. Array map: "skills[].name" → [item["name"] for item in data["skills"]]
    4. Array index: "emails[0]" → data["emails"][0]
    """
    if not path:
        return None

    # Handle array index: e.g., "emails[0]"
    if "[" in path and "[]" not in path:
        return _resolve_array_index(data, path)

    # Handle array map: e.g., "skills[].name"
    if "[]" in path:
        return _resolve_array_map(data, path)

    # Handle dot path: e.g., "location.city"
    parts = path.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
        if current is None:
            return None

    return current


def _resolve_array_index(data: dict, path: str) -> Any:
    """
    Resolve array index path: "emails[0]" → data["emails"][0]
    """
    # Split at the bracket
    bracket_pos = path.index("[")
    field_name = path[:bracket_pos]
    index_str = path[bracket_pos + 1:path.index("]")]

    # Get the array
    parts = field_name.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
        if current is None:
            return None

    # Index into it
    if not isinstance(current, list):
        return None

    try:
        index = int(index_str)
        if 0 <= index < len(current):
            result = current[index]
            # Check if there's more path after the bracket
            rest = path[path.index("]") + 1:]
            if rest.startswith("."):
                rest = rest[1:]
                if isinstance(result, dict):
                    return result.get(rest)
            return result
    except (ValueError, IndexError):
        pass

    return None


def _resolve_array_map(data: dict, path: str) -> Any:
    """
    Resolve array map path: "skills[].name" → [item["name"] for item in data["skills"]]
    """
    # Split at "[]"
    parts = path.split("[]")
    if len(parts) != 2:
        return None

    array_path = parts[0]
    sub_path = parts[1].lstrip(".")

    # Navigate to the array
    current = data
    for part in array_path.split("."):
        if part and isinstance(current, dict):
            current = current.get(part)
        if current is None:
            return None

    if not isinstance(current, list):
        return None

    # Map the sub_path across each element
    if not sub_path:
        return current

    results = []
    for item in current:
        if isinstance(item, dict):
            val = item
            for sp in sub_path.split("."):
                if isinstance(val, dict):
                    val = val.get(sp)
                else:
                    val = None
                    break
            if val is not None:
                results.append(val)

    return results if results else None


def _apply_normalization(value: Any, normalize: str) -> Any:
    """Apply a per-field normalization override."""
    if normalize == "E164":
        if isinstance(value, str):
            result = normalize_phone(value)
            return result if result else value
        return value

    elif normalize == "canonical":
        if isinstance(value, list):
            return [canonicalize_skill(str(v)) for v in value]
        elif isinstance(value, str):
            return canonicalize_skill(value)
        return value

    return value
