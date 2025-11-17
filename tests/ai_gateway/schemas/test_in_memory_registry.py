# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

import pytest
from pydantic import BaseModel

from ai_gateway.schemas.in_memory_registry import InMemorySchemaRegistry
from ai_gateway.schemas.registry import LocalSchemaRegistry


@pytest.fixture(name="shared_registry")
def shared_registry_fixture():
    return LocalSchemaRegistry()


@pytest.fixture(name="registry")
def registry_fixture(shared_registry: LocalSchemaRegistry):
    return InMemorySchemaRegistry(shared_registry=shared_registry)


class TestInMemorySchemaRegistry:
    def test_register_schema(self, registry: InMemorySchemaRegistry):
        """Test registering a schema in memory."""
        schema_data = {
            "title": "test_tool",
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": "The result"
                }
            },
            "required": ["result"]
        }
        
        registry.register_schema("test/schema", schema_data)
        
        # Verify we can retrieve it
        model = registry.get("test/schema", None)
        assert issubclass(model, BaseModel)
        assert model.model_config.get("title") == "test_tool"

    def test_get_local_schema(self, registry: InMemorySchemaRegistry):
        """Test retrieving a local (in-memory) schema."""
        schema_data = {
            "title": "local_tool",
            "type": "object",
            "properties": {
                "data": {
                    "type": "string"
                }
            },
            "required": ["data"]
        }
        
        registry.register_schema("local/schema", schema_data)
        model = registry.get("local/schema", None)
        
        # Test instantiation
        instance = model(data="test data")
        assert instance.data == "test data"

    def test_get_shared_schema_with_version(
        self, registry: InMemorySchemaRegistry, mock_fs
    ):
        """Test that registry delegates to shared registry when version is provided."""
        # This should delegate to the shared LocalSchemaRegistry
        model = registry.get("general/structured_response", "^1.0.0")
        
        assert issubclass(model, BaseModel)
        assert model.model_config.get("title") == "final_response_tool"

    def test_invalid_schema_raises_error(self, registry: InMemorySchemaRegistry):
        """Test that retrieving non-existent schema raises error."""
        with pytest.raises(ValueError, match="Local schema not found"):
            registry.get("nonexistent/schema", None)

    def test_nested_object_schema(self, registry: InMemorySchemaRegistry):
        """Test schema with nested objects."""
        schema_data = {
            "title": "nested_tool",
            "type": "object",
            "properties": {
                "metadata": {
                    "type": "object",
                    "properties": {
                        "author": {"type": "string"},
                        "version": {"type": "integer"}
                    },
                    "required": ["author"]
                }
            },
            "required": ["metadata"]
        }
        
        registry.register_schema("nested/schema", schema_data)
        model = registry.get("nested/schema", None)
        
        # Test instantiation with nested data
        instance = model(metadata={"author": "John", "version": 1})
        assert instance.metadata.author == "John"
        assert instance.metadata.version == 1

    def test_array_schema(self, registry: InMemorySchemaRegistry):
        """Test schema with array fields."""
        schema_data = {
            "title": "array_tool",
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            },
            "required": ["items"]
        }
        
        registry.register_schema("array/schema", schema_data)
        model = registry.get("array/schema", None)
        
        instance = model(items=["a", "b", "c"])
        assert instance.items == ["a", "b", "c"]
