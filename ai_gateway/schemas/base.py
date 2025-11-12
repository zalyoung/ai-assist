# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from abc import ABC, abstractmethod
from typing import Optional, Type

from pydantic import BaseModel

__all__ = ["BaseSchemaRegistry"]


class BaseSchemaRegistry(ABC):
    """Base class for schema registries that provide Pydantic models from JSON schemas."""

    _DEFAULT_VERSION: str | None = "^1.0.0"

    @abstractmethod
    def get(
        self,
        schema_id: str,
        schema_version: str | None,
    ) -> Type[BaseModel]:
        """Get a Pydantic model for the specified schema.

        Args:
            schema_id: The identifier for the schema
            schema_version: The version constraint for the schema (e.g., "^1.0.0", "1.2.3")

        Returns:
            A Pydantic model class generated from the JSON schema

        Raises:
            ValueError: If the schema is not found or version constraint cannot be satisfied
        """
        pass

    def get_on_behalf(
        self,
        user,
        schema_id: str,
        schema_version: Optional[str] = None,
    ) -> Type[BaseModel]:
        """Get a Pydantic model on behalf of a user.

        This method provides a hook for access control and auditing.
        Default implementation delegates to get().

        Args:
            user: The user requesting the schema
            schema_id: The identifier for the schema
            schema_version: The version constraint for the schema

        Returns:
            A Pydantic model class generated from the JSON schema
        """
        return self.get(schema_id, schema_version or self._DEFAULT_VERSION)
