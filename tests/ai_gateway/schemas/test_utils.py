import pytest
from pydantic import ValidationError

from ai_gateway.schemas.utils import json_schema_to_pydantic_model


class TestJsonSchemaToPydanticModel:
    def test_simple_schema(self):
        """Test converting a simple JSON schema to Pydantic model."""
        schema = {
            "title": "SimpleModel",
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "The name"},
                "age": {"type": "integer"}
            },
            "required": ["name"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        # Test model creation
        instance = Model(name="Alice", age=30)
        assert instance.name == "Alice"
        assert instance.age == 30
        
        # Test required field
        instance2 = Model(name="Bob")
        assert instance2.name == "Bob"
        assert instance2.age is None
        
        # Test validation error for missing required field
        with pytest.raises(ValidationError):
            Model(age=25)
    
    def test_all_basic_types(self):
        """Test all basic JSON schema types."""
        schema = {
            "title": "AllTypes",
            "type": "object",
            "properties": {
                "str_field": {"type": "string"},
                "int_field": {"type": "integer"},
                "float_field": {"type": "number"},
                "bool_field": {"type": "boolean"}
            },
            "required": ["str_field", "int_field"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        instance = Model(
            str_field="test",
            int_field=42,
            float_field=3.14,
            bool_field=True
        )
        
        assert instance.str_field == "test"
        assert instance.int_field == 42
        assert instance.float_field == 3.14
        assert instance.bool_field is True
    
    def test_array_type(self):
        """Test array type conversion."""
        schema = {
            "title": "ArrayModel",
            "type": "object",
            "properties": {
                "tags": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            },
            "required": ["tags"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        instance = Model(tags=["tag1", "tag2", "tag3"])
        assert instance.tags == ["tag1", "tag2", "tag3"]
    
    def test_nested_object(self):
        """Test nested object conversion."""
        schema = {
            "title": "NestedModel",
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
        
        Model = json_schema_to_pydantic_model(schema)
        
        instance = Model(user={"name": "Alice", "email": "alice@example.com"})
        assert instance.user.name == "Alice"
        assert instance.user.email == "alice@example.com"
    
    def test_field_descriptions(self):
        """Test that field descriptions are preserved."""
        schema = {
            "title": "DescribedModel",
            "type": "object",
            "properties": {
                "field1": {
                    "type": "string",
                    "description": "This is field 1"
                }
            },
            "required": ["field1"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        # Check that the model has the field
        assert "field1" in Model.model_fields
        assert Model.model_fields["field1"].description == "This is field 1"
    
    def test_optional_fields(self):
        """Test that optional fields work correctly."""
        schema = {
            "title": "OptionalModel",
            "type": "object",
            "properties": {
                "required_field": {"type": "string"},
                "optional_field": {"type": "string"}
            },
            "required": ["required_field"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        # Should work without optional field
        instance = Model(required_field="test")
        assert instance.required_field == "test"
        assert instance.optional_field is None
        
        # Should work with optional field
        instance2 = Model(required_field="test", optional_field="optional")
        assert instance2.optional_field == "optional"
    
    def test_invalid_schema_not_dict(self):
        """Test error handling for non-dict schema."""
        with pytest.raises(ValueError, match="Schema must be a dictionary"):
            json_schema_to_pydantic_model("not a dict")
    
    def test_invalid_schema_not_object_type(self):
        """Test error handling for non-object schema type."""
        schema = {
            "title": "InvalidModel",
            "type": "string"
        }
        
        with pytest.raises(ValueError, match="Schema type must be 'object'"):
            json_schema_to_pydantic_model(schema)
    
    def test_unsupported_type(self):
        """Test error handling for unsupported JSON schema types."""
        schema = {
            "title": "UnsupportedModel",
            "type": "object",
            "properties": {
                "field": {"type": "null"}  # null is not a supported type
            },
            "required": ["field"]
        }
        
        with pytest.raises(ValueError, match="Unsupported JSON schema type"):
            json_schema_to_pydantic_model(schema)
    
    def test_custom_model_name(self):
        """Test providing a custom model name."""
        schema = {
            "type": "object",
            "properties": {
                "field": {"type": "string"}
            },
            "required": ["field"]
        }
        
        Model = json_schema_to_pydantic_model(schema, model_name="CustomName")
        
        # The model should use the custom name
        assert Model.__name__ == "CustomName"
    
    def test_structured_response_schema(self):
        """Test converting the default structured_response schema."""
        schema = {
            "title": "structured_response_tool",
            "type": "object",
            "properties": {
                "final_response": {
                    "type": "string",
                    "description": "The final response to the user"
                }
            },
            "required": ["final_response"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        instance = Model(final_response="This is the final response")
        assert instance.final_response == "This is the final response"
        
        # Test validation
        with pytest.raises(ValidationError):
            Model()
    
    def test_code_review_schema(self):
        """Test converting the code review output schema."""
        schema = {
            "title": "code_review_output_tool",
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "issues_found": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "severity": {"type": "string"},
                            "description": {"type": "string"},
                            "file_path": {"type": "string"},
                            "line_number": {"type": "integer"}
                        },
                        "required": ["severity", "description", "file_path", "line_number"]
                    }
                },
                "recommendations": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "overall_score": {"type": "integer"}
            },
            "required": ["summary", "issues_found", "recommendations", "overall_score"]
        }
        
        Model = json_schema_to_pydantic_model(schema)
        
        instance = Model(
            summary="Code looks good overall",
            issues_found=[
                {
                    "severity": "medium",
                    "description": "Missing error handling",
                    "file_path": "src/main.py",
                    "line_number": 42
                }
            ],
            recommendations=["Add error handling", "Improve documentation"],
            overall_score=7
        )
        
        assert instance.summary == "Code looks good overall"
        assert len(instance.issues_found) == 1
        assert instance.issues_found[0].severity == "medium"
        assert len(instance.recommendations) == 2
        assert instance.overall_score == 7
