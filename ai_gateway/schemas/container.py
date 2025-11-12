from dependency_injector import containers, providers

from ai_gateway.schemas.registry import LocalSchemaRegistry

__all__ = [
    "ContainerSchemas",
]


class ContainerSchemas(containers.DeclarativeContainer):
    config = providers.Configuration(strict=True)

    schema_registry = providers.Singleton(
        LocalSchemaRegistry,
    )
