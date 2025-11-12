# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

import json
from functools import cache
from pathlib import Path
from typing import NamedTuple, Optional, Type

import structlog
from poetry.core.constraints.version import Version, parse_constraint
from pydantic import BaseModel

from ai_gateway.schemas.base import BaseSchemaRegistry
from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model

__all__ = ["LocalSchemaRegistry", "SchemaRegistered"]

log = structlog.stdlib.get_logger("schemas")


class SchemaRegistered(NamedTuple):
    versions: dict[str, Type[BaseModel]]


class LocalSchemaRegistry(BaseSchemaRegistry):
    """Registry for loading JSON schemas from the local filesystem.

    Schemas are stored in ai_gateway/schemas/definitions/ following the pattern:
    {category}/{schema_id}/{family}/{version}.json

    For example:
    - ai_gateway/schemas/definitions/general/structured_response/base/1.0.0.json
    - ai_gateway/schemas/definitions/analysis/code_review_output/base/1.0.0.json
    """

    key_schema_type_base: str = "base"

    def __init__(self):
        pass

    def _resolve_id(
        self,
        schema_id: str,
        family: list[str] | None = None,
    ) -> Path:
        """Resolve the schema ID to a filesystem path.

        Args:
            schema_id: The schema identifier (e.g., "general/structured_response")
            family: Optional list of family names to search (e.g., ["custom", "base"])

        Returns:
            Path to the schema directory

        Raises:
            FileNotFoundError: If the schema directory is not found
        """
        base_path = Path(__file__).parent
        schemas_definitions_dir = base_path / "definitions" / schema_id

        # Look for the first existing schema definition in the family, or `base` as a last option
        families_to_check = (family or []) + [self.key_schema_type_base]
        for schema_folder in families_to_check:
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
        """Load all versions of a schema from the filesystem.

        Args:
            schema_id: The schema identifier
            schema_path: Path to the schema directory

        Returns:
            SchemaRegistered containing all versions of the schema

        Raises:
            ValueError: If no version JSON files are found
        """
        versions = {
            version.stem: self._process_version_file(version, schema_id)
            for version in schema_path.glob("*.json")
        }

        if not versions:
            raise ValueError(f"No version JSON files found for schema id: {schema_id}")

        log.info(
            "Loaded schema definition",
            schema_id=schema_id,
            versions=list(versions.keys()),
        )

        return SchemaRegistered(versions=versions)

    def _get_schema_model(
        self, versions: dict[str, Type[BaseModel]], schema_version: str
    ) -> Type[BaseModel]:
        """Get a specific schema version using version constraint resolution.

        Args:
            versions: Dictionary of available versions
            schema_version: Version constraint (e.g., "^1.0.0", "1.2.3")

        Returns:
            The Pydantic model for the matching version

        Raises:
            ValueError: If no compatible version is found
        """
        # Parse constraint according to poetry rules
        constraint = parse_constraint(schema_version)
        all_versions = [Version.parse(version) for version in versions.keys()]

        # If the query is not "simple" (specific version), only consider stable versions
        if not constraint.is_simple():
            all_versions = [version for version in all_versions if version.is_stable()]

        compatible_versions = list(filter(constraint.allows, all_versions))
        if not compatible_versions:
            log.info(
                "No compatible versions found",
                versions=list(versions.keys()),
                schema_version=schema_version,
            )
            raise ValueError(
                f"No schema version found matching the query: {schema_version}"
            )

        # Sort in descending order and return the highest compatible version
        compatible_versions.sort(reverse=True)
        selected_version = str(compatible_versions[0])

        log.info(
            "Selected schema version",
            requested=schema_version,
            selected=selected_version,
        )

        return versions[selected_version]

    def get(
        self,
        schema_id: str,
        schema_version: str | None,
    ) -> Type[BaseModel]:
        """Get a Pydantic model for the specified schema.

        Args:
            schema_id: The identifier for the schema (e.g., "general/structured_response")
            schema_version: The version constraint (e.g., "^1.0.0", "1.2.3")

        Returns:
            A Pydantic model class generated from the JSON schema

        Raises:
            ValueError: If the schema is not found or version constraint cannot be satisfied
        """
        try:
            schema_path = self._resolve_id(schema_id, family=None)
            log.info("Resolved schema id", schema_id=schema_id, schema_path=schema_path)

            schema_registered = self._load_schema_definition(schema_id, schema_path)
        except (FileNotFoundError, ValueError) as e:
            raise ValueError(
                f"Failed to load schema definition for '{schema_id}': {e}"
            ) from e

        version = schema_version or self._DEFAULT_VERSION
        if version is None:
            raise ValueError("Schema version must be specified")

        return self._get_schema_model(schema_registered.versions, version)

    @classmethod
    def _process_version_file(
        cls, version_file: Path, schema_id: str
    ) -> Type[BaseModel]:
        """Process a single version JSON file and return a Pydantic model.

        Args:
            version_file: Path to the version JSON file
            schema_id: The schema identifier (used for model naming)

        Returns:
            A Pydantic model class
        """
        with open(version_file, "r") as fp:
            schema_dict = json.load(fp)

        # Generate a meaningful model name from the schema_id and version
        model_name = f"{schema_id.replace('/', '_')}_{version_file.stem}".replace(
            ".", "_"
        )

        return json_schema_to_pydantic_model(schema_dict, model_name)
