import json
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple, Optional

import structlog
from poetry.core.constraints.version import Version, parse_constraint

from ai_gateway.schemas.base import BaseSchemaRegistry

__all__ = ["LocalSchemaRegistry", "SchemaRegistered"]

log = structlog.stdlib.get_logger("schemas")


class SchemaRegistered(NamedTuple):
    versions: dict[str, dict[str, Any]]


class LocalSchemaRegistry(BaseSchemaRegistry):
    """Registry for JSON schemas loaded from the local filesystem.
    
    Schemas are organized in a directory structure:
    ai_gateway/schemas/definitions/{schema_id}/{type}/{version}.json
    
    Example:
        ai_gateway/schemas/definitions/general/structured_response/base/1.0.0.json
    """

    key_schema_type_base: str = "base"

    def __init__(self):
        pass

    def _resolve_id(
        self,
        schema_id: str,
        family: list[str],
    ) -> Path:
        """Resolve schema ID to a filesystem path.
        
        Args:
            schema_id: The schema identifier (e.g., "general/structured_response")
            family: List of schema type families to search (e.g., ["custom", "base"])
            
        Returns:
            Path: The resolved directory path containing schema versions
            
        Raises:
            FileNotFoundError: If no matching schema directory is found
        """
        base_path = Path(__file__).parent
        schemas_definitions_dir = base_path / "definitions" / schema_id

        # Look for the first existing schema definition in the family, or `base` as a last option
        for schema_folder in family + [self.key_schema_type_base]:
            schema_path = schemas_definitions_dir / schema_folder
            if schema_path.exists() and schema_path.is_dir():
                return schema_path

        raise FileNotFoundError(
            f"Schema definition directory not found: {schemas_definitions_dir}"
        )

    @cache  # pylint: disable=method-cache-max-size-none
    def _load_schema_definition(
        self,
        schema_id: str,
        schema_path: Path,
    ) -> SchemaRegistered:
        """Load all schema versions from a directory.
        
        Args:
            schema_id: The schema identifier
            schema_path: Path to the directory containing version files
            
        Returns:
            SchemaRegistered: Container with all available versions
            
        Raises:
            ValueError: If no version JSON files are found
        """
        versions = {}
        for version_file in schema_path.glob("*.json"):
            with open(version_file, "r") as fp:
                versions[version_file.stem] = json.load(fp)

        if not versions:
            raise ValueError(f"No version JSON files found for schema id: {schema_id}")

        return SchemaRegistered(versions=versions)

    def _get_schema_config(
        self, versions: dict[str, dict[str, Any]], schema_version: str
    ) -> dict[str, Any]:
        """Get a specific schema version matching the version constraint.
        
        Args:
            versions: Dictionary of available versions
            schema_version: Version constraint (e.g., "^1.0.0", "1.0.0")
            
        Returns:
            dict: The JSON schema definition
            
        Raises:
            ValueError: If no compatible version is found
        """
        # Parse constraint according to poetry rules
        constraint = parse_constraint(schema_version)
        all_versions = [Version.parse(version) for version in versions.keys()]

        # If the query is not "simple", only consider stable versions
        if not constraint.is_simple():
            all_versions = [version for version in all_versions if version.is_stable()]

        compatible_versions = list(filter(constraint.allows, all_versions))
        if not compatible_versions:
            log.info(
                "No compatible schema versions found",
                versions=versions,
                schema_version=schema_version,
            )
            raise ValueError(
                f"No schema version found matching the query: {schema_version}"
            )
        compatible_versions.sort(reverse=True)

        return versions[str(compatible_versions[0])]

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
            **kwargs: Additional arguments (family for schema type resolution)
            
        Returns:
            dict: The JSON schema definition
            
        Raises:
            ValueError: If schema is not found or version doesn't match
        """
        try:
            family = kwargs.get("family", [])
            schema_path = self._resolve_id(schema_id, family)

            log.info("Resolved schema id", schema_id=schema_id, schema_path=schema_path)

            schema_registered = self._load_schema_definition(schema_id, schema_path)
        except (FileNotFoundError, ValueError) as e:
            raise ValueError(
                f"Failed to load schema definition for '{schema_id}': {e}"
            ) from e

        version = schema_version or self._DEFAULT_VERSION
        config = self._get_schema_config(schema_registered.versions, version)  # type: ignore[arg-type]

        log.info(
            "Returning schema from the registry",
            schema_id=schema_id,
            schema_version=schema_version,
        )

        return config
