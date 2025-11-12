from typing import Any, Optional

from ai_gateway.schemas.base import BaseSchemaRegistry
from ai_gateway.schemas.registry import LocalSchemaRegistry

__all__ = ["InMemorySchemaRegistry"]


class InMemorySchemaRegistry(BaseSchemaRegistry):
    """Registry for flow-local schemas defined inline within flow YAML configurations.

    This registry enables flows to define schemas locally within their YAML config
    rather than requiring separate schema definition files. It provides automatic
    routing between local (in-memory) and remote (repo-based) schemas based on
    whether schema_version is provided.

    Routing Logic:
        - schema_version=None: Use local schemas from flow YAML
        - schema_version="^1.0.0": Delegate to shared file-based registry

    Example Flow YAML:
        schemas:
            - schema_id: "my_local_schema"
              schema:
                title: "my_response"
                type: "object"
                properties:
                  result: {type: "string"}
                required: ["result"]
    """

    _DEFAULT_VERSION = None

    def __init__(self, shared_registry: LocalSchemaRegistry):
        # Shared singleton to avoid duplication
        self.shared_registry = shared_registry
        self._raw_schema_data: dict[str, dict[str, Any]] = {}

    def register_schema(self, schema_id: str, schema_data: dict[str, Any]) -> None:
        """Register a schema from flow yaml data.

        Args:
            schema_id: The schema identifier from flow yaml
            schema_data: Raw schema dict from flow yaml (JSON schema format)
        """
        self._raw_schema_data[schema_id] = schema_data

    def get(
        self,
        schema_id: str,
        schema_version: Optional[str],
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Retrieve a schema by ID and version.
        
        If schema_version is None, returns from in-memory storage.
        Otherwise, delegates to the shared file-based registry.
        
        Args:
            schema_id: The schema identifier
            schema_version: Version constraint or None for in-memory lookup
            **kwargs: Additional arguments passed to shared registry
            
        Returns:
            dict: The JSON schema definition
            
        Raises:
            ValueError: If schema is not found
        """
        if not schema_version:
            schema_data = self._raw_schema_data.get(schema_id)
            if not schema_data:
                raise ValueError(f"Local schema not found: {schema_id}")
            return schema_data
        
        return self.shared_registry.get(
            schema_id,
            schema_version,
            **kwargs,
        )
