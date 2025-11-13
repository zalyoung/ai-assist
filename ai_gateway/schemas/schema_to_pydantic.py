from typing import Any, ClassVar, Type

from pydantic import BaseModel, ConfigDict, Field, create_model

__all__ = ["json_schema_to_pydantic_model"]


def json_schema_to_pydantic_model(json_schema: dict[str, Any]) -> Type[BaseModel]:
    """Convert a JSON schema to a Pydantic model dynamically.

    Args:
        json_schema: A JSON schema dictionary with 'title', 'properties', and optionally 'required' fields

    Returns:
        A dynamically created Pydantic BaseModel class

    Example:
        >>> schema = {
        ...     "title": "my_tool",
        ...     "type": "object",
        ...     "properties": {
        ...         "summary": {"type": "string", "description": "A summary"},
        ...         "details": {"type": "string", "description": "Details"}
        ...     },
        ...     "required": ["summary"]
        ... }
        >>> Model = json_schema_to_pydantic_model(schema)
        >>> Model.tool_title
        'my_tool'
    """
    title = json_schema.get("title", "DynamicModel")
    properties = json_schema.get("properties", {})
    required_fields = json_schema.get("required", [])

    # Map JSON schema types to Python types
    type_mapping = {
        "string": str,
        "integer": int,
        "number": float,
        "boolean": bool,
        "array": list,
        "object": dict,
    }

    # Build field definitions for create_model
    field_definitions: dict[str, Any] = {}

    for field_name, field_schema in properties.items():
        field_type = type_mapping.get(field_schema.get("type", "string"), str)
        field_description = field_schema.get("description", "")

        # Determine if field is required
        is_required = field_name in required_fields

        if is_required:
            # Required field: (type, Field(...))
            field_definitions[field_name] = (
                field_type,
                Field(..., description=field_description),
            )
        else:
            # Optional field: (type | None, Field(None, ...))
            field_definitions[field_name] = (
                field_type | None,
                Field(None, description=field_description),
            )

    # Add tool_title as a ClassVar
    field_definitions["tool_title"] = (ClassVar[str], title)

    # Create the model with frozen config
    model = create_model(
        title,
        **field_definitions,
        __config__=ConfigDict(title=title, frozen=True),
    )

    return model
