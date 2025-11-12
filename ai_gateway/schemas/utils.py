from typing import Any, Dict, Optional, Type

from pydantic import BaseModel, Field, create_model

__all__ = ["json_schema_to_pydantic_model"]


def json_schema_to_pydantic_model(
    schema: dict[str, Any],
    model_name: Optional[str] = None,
) -> Type[BaseModel]:
    """Convert a JSON schema to a Pydantic BaseModel.
    
    This function dynamically generates a Pydantic model from a JSON schema definition.
    It supports basic types, nested objects, required fields, and descriptions.
    
    Args:
        schema: JSON schema dictionary with properties, required fields, etc.
        model_name: Optional name for the generated model (defaults to schema title)
        
    Returns:
        Type[BaseModel]: A dynamically created Pydantic model class
        
    Raises:
        ValueError: If schema is invalid or missing required fields
        
    Example:
        >>> schema = {
        ...     "title": "MyResponse",
        ...     "type": "object",
        ...     "properties": {
        ...         "message": {"type": "string", "description": "The message"},
        ...         "count": {"type": "integer"}
        ...     },
        ...     "required": ["message"]
        ... }
        >>> Model = json_schema_to_pydantic_model(schema)
        >>> instance = Model(message="hello", count=5)
    """
    if not isinstance(schema, dict):
        raise ValueError("Schema must be a dictionary")
    
    if schema.get("type") != "object":
        raise ValueError("Schema type must be 'object'")
    
    properties = schema.get("properties", {})
    required_fields = set(schema.get("required", []))
    title = schema.get("title", model_name or "DynamicModel")
    
    # Build field definitions for create_model
    field_definitions: Dict[str, Any] = {}
    
    for field_name, field_schema in properties.items():
        field_type = _json_type_to_python_type(field_schema)
        field_description = field_schema.get("description")
        
        # Determine if field is required
        is_required = field_name in required_fields
        
        if is_required:
            if field_description:
                field_definitions[field_name] = (
                    field_type,
                    Field(description=field_description),
                )
            else:
                field_definitions[field_name] = (field_type, ...)
        else:
            if field_description:
                field_definitions[field_name] = (
                    Optional[field_type],
                    Field(default=None, description=field_description),
                )
            else:
                field_definitions[field_name] = (Optional[field_type], None)
    
    # Create the dynamic model
    model = create_model(
        title,
        __config__=type("Config", (), {"title": title}),
        **field_definitions,
    )
    
    return model


def _json_type_to_python_type(field_schema: dict[str, Any]) -> Type:
    """Convert JSON schema type to Python type.
    
    Args:
        field_schema: JSON schema field definition
        
    Returns:
        Type: Corresponding Python type
        
    Raises:
        ValueError: If type is not supported
    """
    json_type = field_schema.get("type")
    
    if json_type == "string":
        return str
    elif json_type == "integer":
        return int
    elif json_type == "number":
        return float
    elif json_type == "boolean":
        return bool
    elif json_type == "array":
        items_schema = field_schema.get("items", {})
        item_type = _json_type_to_python_type(items_schema)
        return list[item_type]  # type: ignore[return-value]
    elif json_type == "object":
        # Recursively create nested model
        nested_model = json_schema_to_pydantic_model(field_schema)
        return nested_model
    else:
        raise ValueError(f"Unsupported JSON schema type: {json_type}")
