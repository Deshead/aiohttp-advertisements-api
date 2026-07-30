from __future__ import annotations

from typing import Any

from errors import APIError


FIELD_LIMITS = {
    "title": 200,
    "owner": 100,
}
EDITABLE_FIELDS = {"title", "description", "owner"}


def validate_advertisement(
    payload: Any,
    *,
    partial: bool = False,
) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise APIError(400, "JSON body must be an object")

    unknown_fields = sorted(set(payload) - EDITABLE_FIELDS)
    if unknown_fields:
        raise APIError(
            400,
            "Unknown fields",
            details={"fields": unknown_fields},
        )

    if partial:
        if not payload:
            raise APIError(400, "At least one field is required")
        fields_to_validate = set(payload)
    else:
        missing_fields = sorted(EDITABLE_FIELDS - set(payload))
        if missing_fields:
            raise APIError(
                400,
                "Required fields are missing",
                details={"fields": missing_fields},
            )
        fields_to_validate = EDITABLE_FIELDS

    result: dict[str, str] = {}
    errors: dict[str, str] = {}

    for field in fields_to_validate:
        value = payload[field]
        if not isinstance(value, str):
            errors[field] = "Must be a string"
            continue

        cleaned_value = value.strip()
        if not cleaned_value:
            errors[field] = "Must not be empty"
            continue

        max_length = FIELD_LIMITS.get(field)
        if max_length is not None and len(cleaned_value) > max_length:
            errors[field] = f"Must contain at most {max_length} characters"
            continue

        result[field] = cleaned_value

    if errors:
        raise APIError(400, "Validation error", details=errors)

    return result
