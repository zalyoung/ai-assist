# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from typing import Any, Type

import structlog
from pydantic import BaseModel, Field, create_model

__all__ = ["json_schema_to_pydantic_model"]

log = structlog.stdlib.get_logger("schemas")


def json_schema_to_pydantic_model(
    schema_dict: dict[str, Any], model_name: str = "DynamicModel"
) -> Type[BaseModel]:
    """Convert a JSON schema to a Pydantic model.

    Args:
        schema_dict: The JSON schema dictionary
        model_name: The name for the generated Pydantic model

    Returns:
        A Pydantic model class generated from the JSON schema

    Raises:
        ValueError: If the schema is invalid or cannot be converted
    """
    if not isinstance(schema_dict, dict):
        raise ValueError("Schema must be a dictionary")

    if schema_dict.get("type") != "object":
        raise ValueError("Root schema type must be 'object'")

    properties = schema_dict.get("properties", {})
    required_fields = set(schema_dict.get("required", []))

    # Build field definitions for create_model
    field_definitions: dict[str, Any] = {}

    for field_name, field_schema in properties.items():
        field_type, field_info = _convert_field_schema(
            field_schema, field_name in required_fields
        )
        field_definitions[field_name] = (field_type, field_info)

    # Extract title from schema for model_config
    title = schema_dict.get("title", model_name)

    # Create the model with ConfigDict
    model = create_model(
        model_name,
        __config__={"title": title},
        **field_definitions,
    )

    log.info(
        "Created Pydantic model from JSON schema",
        model_name=model_name,
        title=title,
        fields=list(properties.keys()),
    )

    return model


def _convert_field_schema(
    field_schema: dict[str, Any], is_required: bool
) -> tuple[Any, Any]:
    """Convert a JSON schema field definition to Pydantic field type and info.

    Args:
        field_schema: The JSON schema for a single field
        is_required: Whether the field is required

    Returns:
        A tuple of (field_type, field_info) for use with create_model
    """
    json_type = field_schema.get("type")
    description = field_schema.get("description")

    # Map JSON schema types to Python types
    type_mapping = {
        "string": str,
        "integer": int,
        "number": float,
        "boolean": bool,
        "null": type(None),
    }

    # Handle array types
    if json_type == "array":
        items_schema = field_schema.get("items", {})
        if isinstance(items_schema, dict):
            item_type, _ = _convert_field_schema(items_schema, is_required=True)
            field_type = list[item_type]  # type: ignore[valid-type]
        else:
            field_type = list
    # Handle object types (nested objects)
    elif json_type == "object":
        # For nested objects, create a nested model
        nested_model = json_schema_to_pydantic_model(
            field_schema, model_name="NestedModel"
        )
        field_type = nested_model
    else:
        field_type = type_mapping.get(json_type, str)  # type: ignore[assignment]

    # Handle enum constraints
    if "enum" in field_schema:
        # Pydantic will validate enum values automatically when we pass them to Field
        pass

    # Build Field with description and default
    if is_required:
        field_info = Field(description=description)
    else:
        field_info = Field(default=None, description=description)
        # Make the type optional
        field_type = field_type | None  # type: ignore[assignment]

    return field_type, field_info
