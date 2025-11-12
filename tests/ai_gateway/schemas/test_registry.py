import json
from pathlib import Path

import pytest

from ai_gateway.schemas.registry import LocalSchemaRegistry


@pytest.fixture
def schema_registry():
    """Create a LocalSchemaRegistry instance for testing."""
    return LocalSchemaRegistry()


@pytest.fixture
def temp_schema_dir(tmp_path):
    """Create a temporary schema directory structure for testing."""
    schema_dir = tmp_path / "schemas" / "definitions" / "test" / "example" / "base"
    schema_dir.mkdir(parents=True)
    
    # Create test schema files
    schema_1_0_0 = {
        "title": "test_schema",
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "A test message"}
        },
        "required": ["message"]
    }
    
    schema_1_1_0 = {
        "title": "test_schema",
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "A test message"},
            "count": {"type": "integer", "description": "A count value"}
        },
        "required": ["message"]
    }
    
    with open(schema_dir / "1.0.0.json", "w") as f:
        json.dump(schema_1_0_0, f)
    
    with open(schema_dir / "1.1.0.json", "w") as f:
        json.dump(schema_1_1_0, f)
    
    return tmp_path / "schemas" / "definitions"


class TestLocalSchemaRegistry:
    def test_get_schema_with_exact_version(self, schema_registry):
        """Test retrieving a schema with an exact version."""
        schema = schema_registry.get(
            "general/structured_response",
            "1.0.0"
        )
        
        assert schema is not None
        assert schema["title"] == "structured_response_tool"
        assert schema["type"] == "object"
        assert "final_response" in schema["properties"]
        assert "final_response" in schema["required"]
    
    def test_get_schema_with_version_constraint(self, schema_registry):
        """Test retrieving a schema with a version constraint."""
        schema = schema_registry.get(
            "general/structured_response",
            "^1.0.0"
        )
        
        assert schema is not None
        assert schema["title"] == "structured_response_tool"
    
    def test_get_schema_with_default_version(self, schema_registry):
        """Test retrieving a schema with default version (None)."""
        schema = schema_registry.get(
            "general/structured_response",
            None
        )
        
        assert schema is not None
        assert schema["title"] == "structured_response_tool"
    
    def test_get_schema_missing_schema_id(self, schema_registry):
        """Test error handling for missing schema ID."""
        with pytest.raises(ValueError, match="Failed to load schema definition"):
            schema_registry.get(
                "nonexistent/schema",
                "1.0.0"
            )
    
    def test_get_schema_missing_version(self, schema_registry):
        """Test error handling for missing version."""
        with pytest.raises(ValueError, match="No schema version found matching"):
            schema_registry.get(
                "general/structured_response",
                "99.0.0"
            )
    
    def test_resolve_id_with_family(self, schema_registry):
        """Test schema ID resolution with family parameter."""
        # Should resolve to base family
        path = schema_registry._resolve_id(
            "general/structured_response",
            []
        )
        
        assert path.exists()
        assert path.name == "base"
    
    def test_load_schema_definition(self, schema_registry):
        """Test loading schema definitions from directory."""
        path = schema_registry._resolve_id(
            "general/structured_response",
            []
        )
        
        schema_registered = schema_registry._load_schema_definition(
            "general/structured_response",
            path
        )
        
        assert "1.0.0" in schema_registered.versions
        assert schema_registered.versions["1.0.0"]["title"] == "structured_response_tool"
    
    def test_get_schema_config_with_constraint(self, schema_registry):
        """Test getting schema config with version constraint."""
        versions = {
            "1.0.0": {"title": "v1"},
            "1.1.0": {"title": "v1.1"},
            "2.0.0": {"title": "v2"}
        }
        
        # Should get latest 1.x version
        config = schema_registry._get_schema_config(versions, "^1.0.0")
        assert config["title"] == "v1.1"
        
        # Should get exact version
        config = schema_registry._get_schema_config(versions, "1.0.0")
        assert config["title"] == "v1"
        
        # Should get latest 2.x version
        config = schema_registry._get_schema_config(versions, "^2.0.0")
        assert config["title"] == "v2"
    
    def test_backward_compatibility(self, schema_registry):
        """Test backward compatibility with existing schemas."""
        # Ensure the default structured_response schema exists
        schema = schema_registry.get(
            "general/structured_response",
            "^1.0.0"
        )
        
        assert schema is not None
        assert "properties" in schema
        assert "required" in schema
        
        # Ensure code_review_output schema exists
        schema = schema_registry.get(
            "analysis/code_review_output",
            "^1.0.0"
        )
        
        assert schema is not None
        assert "summary" in schema["properties"]
        assert "issues_found" in schema["properties"]
        assert "recommendations" in schema["properties"]
        assert "overall_score" in schema["properties"]
