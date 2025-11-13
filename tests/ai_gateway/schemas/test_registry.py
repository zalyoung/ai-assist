"""Test suite for SchemaRegistry class."""

import json
from pathlib import Path
from unittest.mock import mock_open, patch

import pytest

from ai_gateway.schemas.registry import SchemaRegistry


@pytest.fixture(name="schema_registry")
def schema_registry_fixture():
    """Fixture for SchemaRegistry instance."""
    return SchemaRegistry()


@pytest.fixture(name="sample_schema")
def sample_schema_fixture():
    """Fixture for sample JSON schema."""
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "test_tool",
        "type": "object",
        "properties": {
            "field1": {"type": "string", "description": "First field"},
            "field2": {"type": "integer", "description": "Second field"},
        },
        "required": ["field1"],
    }


class TestSchemaRegistryResolveId:
    """Test suite for SchemaRegistry._resolve_id method."""

    def test_resolve_id_with_base_family(self, schema_registry):
        """Test resolving schema ID with base family."""
        schema_id = "general/structured_response"
        family = "base"

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_dir", return_value=True),
        ):
            result = schema_registry._resolve_id(schema_id, family)

            assert isinstance(result, Path)
            assert str(result).endswith("general/structured_response/base")

    def test_resolve_id_raises_error_when_not_found(self, schema_registry):
        """Test that FileNotFoundError is raised when schema directory doesn't exist."""
        schema_id = "nonexistent/schema"
        family = "base"

        with patch("pathlib.Path.exists", return_value=False):
            with pytest.raises(
                FileNotFoundError, match="Schema definition directory not found"
            ):
                schema_registry._resolve_id(schema_id, family)


class TestSchemaRegistryLoadSchemaDefinition:
    """Test suite for SchemaRegistry._load_schema_definition method."""

    def test_load_schema_definition_success(self, schema_registry, sample_schema):
        """Test successfully loading a schema definition."""
        schema_id = "general/structured_response"
        schema_version = "1.0.0"
        schema_path = Path("/fake/path/to/schema")

        mock_file_content = json.dumps(sample_schema)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("builtins.open", mock_open(read_data=mock_file_content)),
        ):
            result = schema_registry._load_schema_definition(
                schema_id, schema_path, schema_version
            )

            assert result == sample_schema
            assert result["title"] == "test_tool"
            assert "properties" in result

    def test_load_schema_definition_file_not_found(self, schema_registry):
        """Test that FileNotFoundError is raised when schema file doesn't exist."""
        schema_id = "general/structured_response"
        schema_version = "1.0.0"
        schema_path = Path("/fake/path/to/schema")

        with patch("pathlib.Path.exists", return_value=False):
            with pytest.raises(FileNotFoundError, match="Schema file not found"):
                schema_registry._load_schema_definition(
                    schema_id, schema_path, schema_version
                )

    def test_load_schema_definition_invalid_json(self, schema_registry):
        """Test that ValueError is raised for invalid JSON."""
        schema_id = "general/structured_response"
        schema_version = "1.0.0"
        schema_path = Path("/fake/path/to/schema")

        invalid_json = "{ invalid json content"

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("builtins.open", mock_open(read_data=invalid_json)),
        ):
            with pytest.raises(ValueError, match="Invalid JSON in schema file"):
                schema_registry._load_schema_definition(
                    schema_id, schema_path, schema_version
                )


class TestSchemaRegistryGet:
    """Test suite for SchemaRegistry.get method."""

    def test_get_schema_with_version(self, schema_registry, sample_schema):
        """Test getting a schema with specific version."""
        schema_id = "general/structured_response"
        schema_version = "1.0.0"

        mock_file_content = json.dumps(sample_schema)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_dir", return_value=True),
            patch("builtins.open", mock_open(read_data=mock_file_content)),
        ):
            result = schema_registry.get(schema_id, schema_version)

            assert result == sample_schema
            assert result["title"] == "test_tool"

    def test_get_schema_with_default_version(self, schema_registry, sample_schema):
        """Test getting a schema with default version."""
        schema_id = "general/structured_response"

        mock_file_content = json.dumps(sample_schema)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_dir", return_value=True),
            patch("builtins.open", mock_open(read_data=mock_file_content)),
        ):
            result = schema_registry.get(schema_id)

            assert result == sample_schema

    def test_get_schema_with_custom_family(self, schema_registry, sample_schema):
        """Test getting a schema with custom family."""
        schema_id = "general/structured_response"
        schema_version = "1.0.0"
        family = "extended"

        mock_file_content = json.dumps(sample_schema)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_dir", return_value=True),
            patch("builtins.open", mock_open(read_data=mock_file_content)),
        ):
            result = schema_registry.get(schema_id, schema_version, family)

            assert result == sample_schema

    def test_get_schema_not_found_raises_error(self, schema_registry):
        """Test that ValueError is raised when schema is not found."""
        schema_id = "nonexistent/schema"
        schema_version = "1.0.0"

        with patch("pathlib.Path.exists", return_value=False):
            with pytest.raises(ValueError, match="Failed to load schema definition"):
                schema_registry.get(schema_id, schema_version)
