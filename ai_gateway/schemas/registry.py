import json
from functools import cache
from pathlib import Path
from typing import Any

import structlog

__all__ = ["SchemaRegistry"]

log = structlog.stdlib.get_logger("schemas")


class SchemaRegistry:
    """Registry for loading JSON schemas from the definitions directory."""

    key_schema_type_base: str = "base"

    def __init__(self):
        pass

    def _resolve_id(
        self,
        schema_id: str,
        family: str,
    ) -> Path:
        """Resolve the path to a schema definition directory.

        Args:
            schema_id: The schema identifier (e.g., 'general/structured_response')
            family: The schema family (e.g., 'base')

        Returns:
            Path to the schema definition directory

        Raises:
            FileNotFoundError: If the schema directory doesn't exist
        """
        base_path = Path(__file__).parent
        schemas_definitions_dir = base_path / "definitions" / schema_id / family

        if schemas_definitions_dir.exists() and schemas_definitions_dir.is_dir():
            return schemas_definitions_dir

        raise FileNotFoundError(
            f"Schema definition directory not found: {schemas_definitions_dir}"
        )

    @cache  # pylint: disable=method-cache-max-size-none
    def _load_schema_definition(
        self,
        schema_id: str,
        schema_path: Path,
        schema_version: str,
    ) -> dict[str, Any]:
        """Load a JSON schema definition from a file.

        Args:
            schema_id: The schema identifier
            schema_path: Path to the schema directory
            schema_version: The schema version (e.g., '1.0.0')

        Returns:
            The loaded JSON schema as a dictionary

        Raises:
            FileNotFoundError: If the schema file doesn't exist
            ValueError: If the schema file is invalid JSON
        """
        schema_file = schema_path / f"{schema_version}.json"

        if not schema_file.exists():
            raise FileNotFoundError(
                f"Schema file not found: {schema_file} for schema_id: {schema_id}"
            )

        try:
            with open(schema_file, "r") as fp:
                schema_data = json.load(fp)
                log.info(
                    "Loaded schema definition",
                    schema_id=schema_id,
                    schema_version=schema_version,
                    schema_file=str(schema_file),
                )
                return schema_data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in schema file {schema_file}: {e}") from e

    def get(
        self,
        schema_id: str,
        schema_version: str | None = None,
        family: str | None = None,
    ) -> dict[str, Any]:
        """Get a JSON schema by ID and version.

        Args:
            schema_id: The schema identifier (e.g., 'general/structured_response')
            schema_version: The schema version (e.g., '1.0.0'). Defaults to '1.0.0'
            family: The schema family (e.g., 'base'). Defaults to 'base'

        Returns:
            The JSON schema as a dictionary

        Raises:
            FileNotFoundError: If the schema directory or file doesn't exist
            ValueError: If the schema file is invalid
        """
        if schema_version is None:
            schema_version = "1.0.0"

        if family is None:
            family = self.key_schema_type_base

        try:
            schema_path = self._resolve_id(schema_id, family)
            log.info(
                "Resolved schema id",
                schema_id=schema_id,
                schema_path=schema_path,
                schema_version=schema_version,
            )

            return self._load_schema_definition(schema_id, schema_path, schema_version)
        except (FileNotFoundError, ValueError) as e:
            raise ValueError(
                f"Failed to load schema definition for '{schema_id}' version '{schema_version}': {e}"
            ) from e
