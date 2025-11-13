"""Test suite for json_schema_to_pydantic_model function."""

import pytest
from pydantic import ValidationError

from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model


class TestBasicSchemaConversion:
    """Test suite for basic JSON schema to Pydantic model conversion."""

    def test_basic_schema_conversion(self):
        """Test converting a basic JSON schema to Pydantic model."""
        schema = {
            "title": "test_tool",
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "The name"},
                "age": {"type": "integer", "description": "The age"},
            },
            "required": ["name"],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Verify model class name and tool_title
        assert Model.__name__ == "test_tool"
        assert Model.tool_title == "test_tool"

        # Verify model can be instantiated with valid data
        instance = Model(name="John", age=30)
        assert instance.name == "John"
        assert instance.age == 30

    def test_model_is_frozen(self):
        """Test that generated models are frozen (immutable)."""
        schema = {
            "title": "frozen_tool",
            "type": "object",
            "properties": {
                "value": {"type": "string", "description": "A value"},
            },
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(value="test")

        # Attempt to modify should raise error
        with pytest.raises(ValidationError):
            instance.value = "new_value"


class TestRequiredFields:
    """Test suite for required field handling."""

    def test_required_fields(self):
        """Test that required fields are enforced."""
        schema = {
            "title": "required_test_tool",
            "type": "object",
            "properties": {
                "required_field": {"type": "string", "description": "Required"},
                "optional_field": {"type": "string", "description": "Optional"},
            },
            "required": ["required_field"],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Should succeed with required field
        instance = Model(required_field="value")
        assert instance.required_field == "value"
        assert instance.optional_field is None

        # Should fail without required field
        with pytest.raises(ValidationError):
            Model(optional_field="value")

    def test_all_fields_required(self):
        """Test schema where all fields are required."""
        schema = {
            "title": "all_required_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "Field 1"},
                "field2": {"type": "integer", "description": "Field 2"},
                "field3": {"type": "boolean", "description": "Field 3"},
            },
            "required": ["field1", "field2", "field3"],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Should succeed with all fields
        instance = Model(field1="test", field2=42, field3=True)
        assert instance.field1 == "test"
        assert instance.field2 == 42
        assert instance.field3 is True

        # Should fail with missing field
        with pytest.raises(ValidationError):
            Model(field1="test", field2=42)


class TestOptionalFields:
    """Test suite for optional field handling."""

    def test_optional_fields(self):
        """Test that optional fields can be omitted."""
        schema = {
            "title": "optional_test_tool",
            "type": "object",
            "properties": {
                "required_field": {"type": "string", "description": "Required"},
                "optional_field": {"type": "string", "description": "Optional"},
            },
            "required": ["required_field"],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Create instance without optional field
        instance = Model(required_field="value")
        assert instance.required_field == "value"
        assert instance.optional_field is None

        # Create instance with optional field
        instance2 = Model(required_field="value", optional_field="optional")
        assert instance2.optional_field == "optional"

    def test_no_required_fields(self):
        """Test schema with no required fields."""
        schema = {
            "title": "all_optional_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "Field 1"},
                "field2": {"type": "integer", "description": "Field 2"},
            },
            "required": [],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Should succeed with no fields
        instance = Model()
        assert instance.field1 is None
        assert instance.field2 is None

        # Should succeed with some fields
        instance2 = Model(field1="test")
        assert instance2.field1 == "test"
        assert instance2.field2 is None


class TestToolTitle:
    """Test suite for tool_title class variable."""

    def test_tool_title_as_class_var(self):
        """Test that tool_title is set as a ClassVar."""
        schema = {
            "title": "my_custom_tool",
            "type": "object",
            "properties": {
                "data": {"type": "string", "description": "Some data"},
            },
        }

        Model = json_schema_to_pydantic_model(schema)

        # Verify tool_title is accessible as class attribute
        assert Model.tool_title == "my_custom_tool"

        # Verify it's not an instance attribute
        instance = Model(data="test")
        assert Model.tool_title == "my_custom_tool"
        # Instance should not have tool_title in its dict
        assert "tool_title" not in instance.model_dump()


class TestFieldTypes:
    """Test suite for different field types."""

    def test_string_field(self):
        """Test string field type."""
        schema = {
            "title": "string_tool",
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text field"},
            },
            "required": ["text"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(text="hello")
        assert instance.text == "hello"
        assert isinstance(instance.text, str)

    def test_integer_field(self):
        """Test integer field type."""
        schema = {
            "title": "integer_tool",
            "type": "object",
            "properties": {
                "count": {"type": "integer", "description": "Count field"},
            },
            "required": ["count"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(count=42)
        assert instance.count == 42
        assert isinstance(instance.count, int)

    def test_number_field(self):
        """Test number (float) field type."""
        schema = {
            "title": "number_tool",
            "type": "object",
            "properties": {
                "value": {"type": "number", "description": "Number field"},
            },
            "required": ["value"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(value=3.14)
        assert instance.value == 3.14
        assert isinstance(instance.value, float)

    def test_boolean_field(self):
        """Test boolean field type."""
        schema = {
            "title": "boolean_tool",
            "type": "object",
            "properties": {
                "flag": {"type": "boolean", "description": "Boolean field"},
            },
            "required": ["flag"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(flag=True)
        assert instance.flag is True
        assert isinstance(instance.flag, bool)

    def test_array_field(self):
        """Test array (list) field type."""
        schema = {
            "title": "array_tool",
            "type": "object",
            "properties": {
                "items": {"type": "array", "description": "Array field"},
            },
            "required": ["items"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(items=[1, 2, 3])
        assert instance.items == [1, 2, 3]
        assert isinstance(instance.items, list)

    def test_object_field(self):
        """Test object (dict) field type."""
        schema = {
            "title": "object_tool",
            "type": "object",
            "properties": {
                "data": {"type": "object", "description": "Object field"},
            },
            "required": ["data"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(data={"key": "value"})
        assert instance.data == {"key": "value"}
        assert isinstance(instance.data, dict)

    def test_mixed_field_types(self):
        """Test schema with multiple field types."""
        schema = {
            "title": "mixed_tool",
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text"},
                "count": {"type": "integer", "description": "Count"},
                "score": {"type": "number", "description": "Score"},
                "active": {"type": "boolean", "description": "Active"},
                "tags": {"type": "array", "description": "Tags"},
                "metadata": {"type": "object", "description": "Metadata"},
            },
            "required": ["text", "count"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(
            text="test",
            count=5,
            score=9.5,
            active=True,
            tags=["a", "b"],
            metadata={"key": "value"},
        )

        assert instance.text == "test"
        assert instance.count == 5
        assert instance.score == 9.5
        assert instance.active is True
        assert instance.tags == ["a", "b"]
        assert instance.metadata == {"key": "value"}


class TestFieldDescriptions:
    """Test suite for field descriptions."""

    def test_field_descriptions_are_preserved(self):
        """Test that field descriptions are preserved in the model."""
        schema = {
            "title": "described_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "This is field 1"},
                "field2": {"type": "integer", "description": "This is field 2"},
            },
            "required": ["field1"],
        }

        Model = json_schema_to_pydantic_model(schema)

        # Verify descriptions are in the model schema
        model_schema = Model.model_json_schema()
        assert model_schema["properties"]["field1"]["description"] == "This is field 1"
        assert model_schema["properties"]["field2"]["description"] == "This is field 2"


class TestEdgeCases:
    """Test suite for edge cases."""

    def test_schema_without_title(self):
        """Test schema without title defaults to 'DynamicModel'."""
        schema = {
            "type": "object",
            "properties": {
                "field": {"type": "string", "description": "A field"},
            },
        }

        Model = json_schema_to_pydantic_model(schema)
        assert Model.__name__ == "DynamicModel"
        assert Model.tool_title == "DynamicModel"

    def test_schema_without_properties(self):
        """Test schema without properties creates empty model."""
        schema = {
            "title": "empty_tool",
            "type": "object",
            "properties": {},
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model()
        assert Model.tool_title == "empty_tool"

    def test_schema_without_required(self):
        """Test schema without required field treats all as optional."""
        schema = {
            "title": "no_required_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "Field 1"},
                "field2": {"type": "string", "description": "Field 2"},
            },
        }

        Model = json_schema_to_pydantic_model(schema)

        # Should succeed with no fields
        instance = Model()
        assert instance.field1 is None
        assert instance.field2 is None

    def test_unknown_type_defaults_to_string(self):
        """Test that unknown types default to string."""
        schema = {
            "title": "unknown_type_tool",
            "type": "object",
            "properties": {
                "field": {"type": "unknown_type", "description": "Unknown type field"},
            },
            "required": ["field"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(field="test")
        assert instance.field == "test"
        assert isinstance(instance.field, str)


class TestModelDump:
    """Test suite for model serialization."""

    def test_model_dump(self):
        """Test that model can be dumped to dict."""
        schema = {
            "title": "dump_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "Field 1"},
                "field2": {"type": "integer", "description": "Field 2"},
            },
            "required": ["field1"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(field1="test", field2=42)

        dumped = instance.model_dump()
        assert dumped == {"field1": "test", "field2": 42}

    def test_model_dump_with_none_values(self):
        """Test that model dump includes None values for optional fields."""
        schema = {
            "title": "dump_none_tool",
            "type": "object",
            "properties": {
                "field1": {"type": "string", "description": "Field 1"},
                "field2": {"type": "string", "description": "Field 2"},
            },
            "required": ["field1"],
        }

        Model = json_schema_to_pydantic_model(schema)
        instance = Model(field1="test")

        dumped = instance.model_dump()
        assert dumped == {"field1": "test", "field2": None}
