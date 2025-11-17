# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest
from pydantic import BaseModel
from pyfakefs.fake_filesystem import FakeFilesystem

from ai_gateway.schemas.registry import LocalSchemaRegistry


# Clear the cache before and after each test
@pytest.fixture(autouse=True)
def clear_schema_cache():
    """Clear cache before and after each test to ensure test isolation."""
    cache_clear = getattr(
        LocalSchemaRegistry._load_schema_definition, "cache_clear", None
    )

    if cache_clear is not None:
        cache_clear()

    yield

    if cache_clear is not None:
        cache_clear()


@pytest.fixture(name="mock_fs")
def mock_fs_fixture(fs: FakeFilesystem):
    ai_gateway_dir = Path(__file__).parent.parent.parent.parent / "ai_gateway"
    schemas_definitions_dir = ai_gateway_dir / "schemas" / "definitions"

    # Create test schema files
    fs.create_file(
        schemas_definitions_dir / "general" / "structured_response" / "base" / "1.0.0.json",
        contents="""{
  "title": "final_response_tool",
  "type": "object",
  "properties": {
    "final_response": {
      "type": "string",
      "description": "The final response to the user"
    }
  },
  "required": ["final_response"]
}""",
    )

    fs.create_file(
        schemas_definitions_dir / "general" / "structured_response" / "base" / "1.0.1.json",
        contents="""{
  "title": "final_response_tool",
  "type": "object",
  "properties": {
    "final_response": {
      "type": "string",
      "description": "The final response to the user to communicate work completion"
    }
  },
  "required": ["final_response"]
}""",
    )

    fs.create_file(
        schemas_definitions_dir / "analysis" / "code_review_output" / "base" / "1.0.0.json",
        contents="""{
  "title": "code_review_response_tool",
  "type": "object",
  "properties": {
    "summary": {
      "type": "string",
      "description": "Overall summary of the code review"
    },
    "issues_found": {
      "type": "array",
      "description": "List of issues found",
      "items": {
        "type": "object",
        "properties": {
          "severity": {
            "type": "string",
            "enum": ["critical", "major", "minor", "info"]
          },
          "description": {
            "type": "string"
          }
        },
        "required": ["severity", "description"]
      }
    },
    "overall_score": {
      "type": "integer",
      "description": "Overall code quality score from 1 to 10"
    }
  },
  "required": ["summary", "issues_found", "overall_score"]
}""",
    )

    yield


@pytest.fixture(name="registry")
def registry_fixture():
    return LocalSchemaRegistry()


class TestLocalSchemaRegistry:
    @pytest.mark.usefixtures("mock_fs")
    def test_load_schema_definition(self, registry: LocalSchemaRegistry):
        """Test loading a schema definition from the filesystem."""
        model = registry.get("general/structured_response", "^1.0.0")
        
        assert issubclass(model, BaseModel)
        assert model.model_config.get("title") == "final_response_tool"
        
        # Test that we can instantiate the model
        instance = model(final_response="Test response")
        assert instance.final_response == "Test response"

    @pytest.mark.usefixtures("mock_fs")
    def test_get_schema_with_version_constraint(self, registry: LocalSchemaRegistry):
        """Test version constraint resolution."""
        # Should get 1.0.1 (highest compatible version)
        model = registry.get("general/structured_response", "^1.0.0")
        
        # Verify it's the right version by checking the description
        field_info = model.model_fields["final_response"]
        assert "work completion" in field_info.description

    @pytest.mark.usefixtures("mock_fs")
    def test_get_schema_exact_version(self, registry: LocalSchemaRegistry):
        """Test getting an exact version."""
        model = registry.get("general/structured_response", "1.0.0")
        
        field_info = model.model_fields["final_response"]
        assert "work completion" not in field_info.description

    @pytest.mark.usefixtures("mock_fs")
    def test_schema_not_found_raises_error(self, registry: LocalSchemaRegistry):
        """Test that appropriate error is raised when schema is not found."""
        with pytest.raises(ValueError, match="Failed to load schema definition"):
            registry.get("nonexistent/schema", "1.0.0")

    @pytest.mark.usefixtures("mock_fs")
    def test_no_compatible_version_raises_error(self, registry: LocalSchemaRegistry):
        """Test that error is raised when no compatible version exists."""
        with pytest.raises(ValueError, match="No schema version found matching the query"):
            registry.get("general/structured_response", "2.0.0")

    @pytest.mark.usefixtures("mock_fs")
    def test_json_schema_to_pydantic_conversion(self, registry: LocalSchemaRegistry):
        """Test that JSON schema is correctly converted to Pydantic model."""
        model = registry.get("analysis/code_review_output", "1.0.0")
        
        # Test model structure
        assert "summary" in model.model_fields
        assert "issues_found" in model.model_fields
        assert "overall_score" in model.model_fields
        
        # Test instantiation with valid data
        instance = model(
            summary="Code looks good",
            issues_found=[
                {"severity": "minor", "description": "Missing docstring"}
            ],
            overall_score=8
        )
        assert instance.summary == "Code looks good"
        assert len(instance.issues_found) == 1
        assert instance.overall_score == 8

    @pytest.mark.usefixtures("mock_fs")
    def test_schema_validation(self, registry: LocalSchemaRegistry):
        """Test that Pydantic validation works correctly."""
        model = registry.get("general/structured_response", "1.0.0")
        
        # Valid data should work
        instance = model(final_response="Test")
        assert instance.final_response == "Test"
        
        # Missing required field should raise error
        with pytest.raises(Exception):  # Pydantic ValidationError
            model()

    @pytest.mark.usefixtures("mock_fs")
    def test_empty_schema_directory_raises_error(
        self, fs: FakeFilesystem, registry: LocalSchemaRegistry
    ):
        """Test that error is raised when schema directory has no JSON files."""
        schemas_definitions_dir = (
            Path(__file__).parent.parent.parent.parent
            / "ai_gateway"
            / "schemas"
            / "definitions"
        )
        empty_schema_dir = schemas_definitions_dir / "empty" / "schema" / "base"
        fs.create_dir(empty_schema_dir)
        
        with pytest.raises(ValueError, match="No version JSON files found"):
            registry.get("empty/schema", "1.0.0")
