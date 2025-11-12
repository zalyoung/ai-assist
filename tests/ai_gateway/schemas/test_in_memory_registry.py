import pytest

from ai_gateway.schemas.in_memory_registry import InMemorySchemaRegistry
from ai_gateway.schemas.registry import LocalSchemaRegistry


@pytest.fixture
def shared_registry():
    """Create a shared LocalSchemaRegistry for testing."""
    return LocalSchemaRegistry()


@pytest.fixture
def in_memory_registry(shared_registry):
    """Create an InMemorySchemaRegistry instance for testing."""
    return InMemorySchemaRegistry(shared_registry)


class TestInMemorySchemaRegistry:
    def test_register_schema(self, in_memory_registry):
        """Test registering a schema in memory."""
        schema_data = {
            "title": "test_schema",
            "type": "object",
            "properties": {
                "result": {"type": "string"}
            },
            "required": ["result"]
        }
        
        in_memory_registry.register_schema("my_test_schema", schema_data)
        
        # Verify schema was registered
        assert "my_test_schema" in in_memory_registry._raw_schema_data
        assert in_memory_registry._raw_schema_data["my_test_schema"] == schema_data
    
    def test_get_in_memory_schema_without_version(self, in_memory_registry):
        """Test retrieving an in-memory schema without version."""
        schema_data = {
            "title": "local_schema",
            "type": "object",
            "properties": {
                "output": {"type": "string"}
            },
            "required": ["output"]
        }
        
        in_memory_registry.register_schema("local_schema", schema_data)
        
        # Get without version should return in-memory schema
        schema = in_memory_registry.get("local_schema", None)
        
        assert schema == schema_data
        assert schema["title"] == "local_schema"
    
    def test_get_shared_schema_with_version(self, in_memory_registry):
        """Test retrieving a schema from shared registry with version."""
        # Should delegate to shared registry
        schema = in_memory_registry.get(
            "general/structured_response",
            "^1.0.0"
        )
        
        assert schema is not None
        assert schema["title"] == "structured_response_tool"
    
    def test_get_missing_in_memory_schema(self, in_memory_registry):
        """Test error handling for missing in-memory schema."""
        with pytest.raises(ValueError, match="Local schema not found"):
            in_memory_registry.get("nonexistent_schema", None)
    
    def test_routing_logic(self, in_memory_registry):
        """Test routing between in-memory and shared registry."""
        # Register a local schema
        local_schema = {
            "title": "local",
            "type": "object",
            "properties": {"data": {"type": "string"}},
            "required": ["data"]
        }
        in_memory_registry.register_schema("test_routing", local_schema)
        
        # Without version: should get local schema
        schema = in_memory_registry.get("test_routing", None)
        assert schema["title"] == "local"
        
        # With version: should delegate to shared registry (will fail for this ID)
        with pytest.raises(ValueError):
            in_memory_registry.get("test_routing", "^1.0.0")
    
    def test_default_version_is_none(self, in_memory_registry):
        """Test that default version is None for in-memory registry."""
        assert in_memory_registry._DEFAULT_VERSION is None
    
    def test_shared_registry_delegation(self, in_memory_registry, shared_registry):
        """Test that in-memory registry properly delegates to shared registry."""
        # Verify shared registry is accessible
        assert in_memory_registry.shared_registry is shared_registry
        
        # Test delegation works
        schema = in_memory_registry.get(
            "general/structured_response",
            "1.0.0"
        )
        
        # Should be the same as calling shared registry directly
        shared_schema = shared_registry.get(
            "general/structured_response",
            "1.0.0"
        )
        
        assert schema == shared_schema
