from abc import ABC, abstractmethod
from typing import Any, Optional

__all__ = ["BaseSchemaRegistry"]


class BaseSchemaRegistry(ABC):
    """Abstract base class for schema registries.
    
    Schema registries provide access to JSON schemas that can be used to
    dynamically generate Pydantic models for structured outputs.
    """

    _DEFAULT_VERSION: str | None = "^1.0.0"

    @abstractmethod
    def get(
        self,
        schema_id: str,
        schema_version: str | None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Retrieve a JSON schema by ID and version.
        
        Args:
            schema_id: The schema identifier (e.g., "general/structured_response")
            schema_version: Version constraint (e.g., "^1.0.0") or None for default
            **kwargs: Additional arguments for schema retrieval
            
        Returns:
            dict: The JSON schema definition
            
        Raises:
            ValueError: If schema is not found or version doesn't match
        """
        pass
