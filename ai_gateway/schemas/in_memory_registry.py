# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from typing import Optional, Type

import structlog
from pydantic import BaseModel

from ai_gateway.schemas.base import BaseSchemaRegistry
from ai_gateway.schemas.registry import LocalSchemaRegistry
from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model

__all__ = ["InMemorySchemaRegistry"]

log = structlog.stdlib.get_logger("schemas")


class InMemorySchemaRegistry(BaseSchemaRegistry):
    """Registry for flow-local schemas defined inline within flow YAML configurations.

    This registry enables flows to define schemas locally within their YAML config
    rather than requiring separate schema definition files. It provides automatic
    routing between local (in-memory) and shared (file-based) schemas based on
    whether schema_version is provided.

    Routing Logic:
        - schema_version=None: Use local schemas from flow YAML
        - schema_version="^1.0.0": Delegate to shared file-based registry

    Example Flow YAML:
        schemas:
            - schema_id: "my_local_schema"
              schema:
                title: "my_response_tool"
                type: "object"
                properties:
                  result:
                    type: "string"
                    description: "The result"
                required: ["result"]
    """

    _DEFAULT_VERSION = None

    def __init__(self, shared_registry: LocalSchemaRegistry):
        # Shared singleton to avoid duplication
        self.shared_registry = shared_registry
        self._raw_schema_data: dict[str, dict] = {}

    def register_schema(self, schema_id: str, schema_data: dict) -> None:
        """Register a schema from flow yaml data.

        Args:
            schema_id: The schema identifier from flow yaml
            schema_data: Raw JSON schema dict from flow yaml
        """
        self._raw_schema_data[schema_id] = schema_data
        log.info("Registered in-memory schema", schema_id=schema_id)

    def _get_in_memory_schema(self, schema_id: str) -> Type[BaseModel]:
        """Retrieve and convert a local schema from in-memory storage.

        Args:
            schema_id: The schema identifier

        Returns:
            A Pydantic model class generated from the JSON schema

        Raises:
            ValueError: If the schema is not found
        """
        schema_data = self._raw_schema_data.get(schema_id)
        if not schema_data:
            raise ValueError(f"Local schema not found: {schema_id}")

        model_name = f"InMemory_{schema_id.replace('/', '_')}"
        return json_schema_to_pydantic_model(schema_data, model_name)

    def get(
        self,
        schema_id: str,
        schema_version: str | None,
    ) -> Type[BaseModel]:
        """Get a Pydantic model for the specified schema.

        Routes to in-memory or shared registry based on schema_version.

        Args:
            schema_id: The identifier for the schema
            schema_version: The version constraint (None for in-memory schemas)

        Returns:
            A Pydantic model class generated from the JSON schema

        Raises:
            ValueError: If the schema is not found
        """
        if not schema_version:
            return self._get_in_memory_schema(schema_id)
        return self.shared_registry.get(schema_id, schema_version)
