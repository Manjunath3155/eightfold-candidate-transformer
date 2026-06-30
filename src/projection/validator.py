"""
Validator — validates projected output against the config schema.

The schema is built dynamically from the config itself: each field's
type and required flag become validation constraints. This means adding
a new config never requires touching pipeline code.

Per-candidate validation failures are logged and reported, never aborting
the entire batch. This is the same robustness principle from the brief
applied to the output side.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Maps config type strings to Python type checks
TYPE_CHECKS: dict[str, type | tuple] = {
    "string": str,
    "number": (int, float),
    "string[]": list,
    "object": dict,
    "object[]": list,
}


def validate_output(output: dict[str, Any], config: dict) -> list[str]:
    """
    Validate the projected output against the config schema.
    
    Returns:
        A list of validation error messages. Empty list = valid.
    """
    errors: list[str] = []
    on_missing = config.get("on_missing", "null")

    for field_spec in config.get("fields", []):
        path = field_spec["path"]
        field_type = field_spec.get("type", "string")
        required = field_spec.get("required", False)
        field_on_missing = field_spec.get("on_missing", on_missing)

        # Check presence
        if path not in output:
            if required and field_on_missing != "omit":
                errors.append(f"Required field '{path}' is missing from output")
            continue

        value = output[path]

        # Null check
        if value is None:
            if required:
                errors.append(f"Required field '{path}' is null")
            continue

        # Type check
        expected_type = TYPE_CHECKS.get(field_type)
        if expected_type and not isinstance(value, expected_type):
            errors.append(
                f"Field '{path}' has type {type(value).__name__}, "
                f"expected {field_type}"
            )

        # Array element type check for string[]
        if field_type == "string[]" and isinstance(value, list):
            for i, item in enumerate(value):
                if not isinstance(item, str):
                    errors.append(
                        f"Field '{path}[{i}]' has type {type(item).__name__}, "
                        f"expected string"
                    )

    if errors:
        logger.warning(f"Output validation errors: {errors}")

    return errors
