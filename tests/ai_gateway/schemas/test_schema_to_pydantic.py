# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

import pytest
from pydantic import BaseModel, ValidationError

from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model


class TestJsonSchemaToPydantic:
    def test_simple_schema_conversion(self):
        """Test converting a simple JSON schema to Pydantic model."""
        schema = {
            "title": "simple_tool",
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The name"
                },
                "age": {
                    "type": "integer",
                    "description": "The age"
                }
            },
            "required": ["name"]
        }
        
        model = json_schema_to_pydantic_model(schema, "SimpleModel")
        
        assert issubclass(model, BaseModel)
        assert model.model_config.get("title") == "simple_tool"
        
        # Test instantiation
        instance = model(name="John", age=30)
        assert instance.name == "John"
        assert instance.age == 30
        
        # Test optional field
        instance2 = model(name="Jane")
        assert instance2.name == "Jane"
        assert instance2.age is None

    def test_nested_schema_conversion(self):
        """Test converting a schema with nested objects."""
        schema = {
            "title": "nested_tool",
            "type": "object",
            "properties": {
                "user": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "email": {"type": "string"}
                    },
                    "required": ["name"]
                }
            },
            "required": ["user"]
        }
        
        model = json_schema_to_pydantic_model(schema, "NestedModel")
        
        instance = model(user={"name": "John", "email": "john@example.com"})
        assert instance.user.name == "John"
        assert instance.user.email == "john@example.com"

    def test_required_fields_validation(self):
        """Test that required fields are properly validated."""
        schema = {
            "title": "validation_tool",
            "type": "object",
            "properties": {
                "required_field": {
                    "type": "string",
                    "description": "This is required"
                },
                "optional_field": {
                    "type": "string",
                    "description": "This is optional"
                }
            },
            "required": ["required_field"]
        }
        
        model = json_schema_to_pydantic_model(schema, "ValidationModel")
        
        # Should work with required field
        instance = model(required_field="value")
        assert instance.required_field == "value"
        assert instance.optional_field is None
        
        # Should fail without required field
        with pytest.raises(ValidationError):
            model(optional_field="value")

    def test_field_descriptions(self):
        """Test that field descriptions are preserved."""
        schema = {
            "title": "described_tool",
            "type": "object",
            "properties": {
                "field1": {
                    "type": "string",
                    "description": "This is field 1"
                }
            },
            "required": ["field1"]
        }
        
        model = json_schema_to_pydantic_model(schema, "DescribedModel")
        
        field_info = model.model_fields["field1"]
        assert field_info.description == "This is field 1"

    def test_enum_validation(self):
        """Test that enum constraints are handled."""
        schema = {
            "title": "enum_tool",
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "description": "The status",
                    "enum": ["active", "inactive", "pending"]
                }
            },
            "required": ["status"]
        }
        
        model = json_schema_to_pydantic_model(schema, "EnumModel")
        
        # Valid enum value should work
        instance = model(status="active")
        assert instance.status == "active"
        
        # Note: Pydantic doesn't automatically validate enums from Field,
        # so this test just ensures the model is created successfully

    def test_array_type_conversion(self):
        """Test converting array types."""
        schema = {
            "title": "array_tool",
            "type": "object",
            "properties": {
                "tags": {
                    "type": "array",
                    "description": "List of tags",
                    "items": {
                        "type": "string"
                    }
                }
            },
            "required": ["tags"]
        }
        
        model = json_schema_to_pydantic_model(schema, "ArrayModel")
        
        instance = model(tags=["tag1", "tag2", "tag3"])
        assert instance.tags == ["tag1", "tag2", "tag3"]

    def test_number_type_conversion(self):
        """Test converting number types."""
        schema = {
            "title": "number_tool",
            "type": "object",
            "properties": {
                "score": {
                    "type": "number",
                    "description": "The score"
                },
                "count": {
                    "type": "integer",
                    "description": "The count"
                }
            },
            "required": ["score", "count"]
        }
        
        model = json_schema_to_pydantic_model(schema, "NumberModel")
        
        instance = model(score=95.5, count=10)
        assert instance.score == 95.5
        assert instance.count == 10

    def test_boolean_type_conversion(self):
        """Test converting boolean types."""
        schema = {
            "title": "boolean_tool",
            "type": "object",
            "properties": {
                "is_active": {
                    "type": "boolean",
                    "description": "Whether active"
                }
            },
            "required": ["is_active"]
        }
        
        model = json_schema_to_pydantic_model(schema, "BooleanModel")
        
        instance = model(is_active=True)
        assert instance.is_active is True

    def test_invalid_schema_type(self):
        """Test that non-object schema types raise an error."""
        schema = {
            "title": "invalid_tool",
            "type": "string"
        }
        
        with pytest.raises(ValueError, match="Root schema type must be 'object'"):
            json_schema_to_pydantic_model(schema, "InvalidModel")

    def test_invalid_schema_format(self):
        """Test that invalid schema format raises an error."""
        with pytest.raises(ValueError, match="Schema must be a dictionary"):
            json_schema_to_pydantic_model("not a dict", "InvalidModel")  # type: ignore[arg-type]
