# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from dependency_injector import containers, providers

from ai_gateway.schemas.in_memory_registry import InMemorySchemaRegistry
from ai_gateway.schemas.registry import LocalSchemaRegistry

__all__ = ["ContainerSchemas"]


class ContainerSchemas(containers.DeclarativeContainer):
    """Dependency injection container for schema registries."""

    local_schema_registry = providers.Singleton(LocalSchemaRegistry)

    schema_registry = providers.Singleton(
        InMemorySchemaRegistry,
        shared_registry=local_schema_registry,
    )
