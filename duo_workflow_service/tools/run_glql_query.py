import json
import re
from typing import Any, Type

import yaml
from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, Field

from duo_workflow_service.interceptors.gitlab_version_interceptor import gitlab_version
from duo_workflow_service.tools.duo_base_tool import DuoBaseTool
from duo_workflow_service.tracking.errors import log_exception


class GLQLQueryInput(BaseModel):
    glql_query: str = Field(
        description="""Complete GLQL query block including all parameters.

        Example:
        ```glql
        display: table
        fields: title, state, author, created
        title: "All Issues in Test Project"
        sort: created desc
        limit: 100
        query: type = Issue and project = "gitlab-duo/test"
        ```

        The query parameter is required. All other parameters (display, fields, title, sort, limit, etc)
        are optional and will use API defaults if not specified.
        """
    )


class RunGLQLQuery(DuoBaseTool):
    name: str = "run_glql_query"
    description: str = """Execute a GLQL (GitLab Query Language) query and return results.

    Accepts a complete GLQL query block as a string. GLQL is transformed internally
    to GraphQL and returns structured data about GitLab issues, merge requests, and epics.

    Example GLQL query block:
    ```glql
    display: table
    fields: title, state, author, created
    sort: created desc
    limit: 100
    query: type = Issue and project = "gitlab-duo/test"
    ```

    Returns structured data including query results, pagination info, and field metadata.
    """
    args_schema: Type[BaseModel] = GLQLQueryInput
    handle_tool_error: bool = True

    def _extract_and_validate_glql(self, glql_query: str) -> str:
        """Extract YAML from markdown wrapper and validate it.

        Returns the raw YAML string (without markdown wrapper). Raises ValueError if invalid.
        """
        # Extract content between ```glql and ``` markers
        glql_pattern = r"```glql\s*\n(.*?)\n\s*```"
        match = re.search(glql_pattern, glql_query, re.DOTALL | re.MULTILINE)

        if match:
            yaml_content = match.group(1).strip()
        else:
            raise ValueError("No GLQL block found")

        # Validate that it's valid YAML and contains 'query' parameter
        try:
            parsed = yaml.safe_load(yaml_content)
            if not parsed:
                raise ValueError("Empty GLQL query")
            if not isinstance(parsed, dict):
                raise ValueError("GLQL query must be a YAML object")
            if "query" not in parsed:
                raise ValueError("GLQL query must include a 'query' parameter")
            if not isinstance(parsed["query"], str):
                raise ValueError("Query parameter must be a string")
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML syntax: {e}")

        return yaml_content

    async def _execute(self, glql_query: str) -> str:
        """Execute a GLQL query and return the results."""
        # GLQL API is only available from 18.6+
        version_18_6 = Version("18.6.0")
        version_18_5 = Version("18.5.0")

        try:
            gl_version = Version(gitlab_version.get())  # type: ignore[arg-type]
        except (InvalidVersion, TypeError) as ex:
            log_exception(ex)
            gl_version = version_18_5

        if gl_version < version_18_6:
            return json.dumps(
                {
                    "error": "GLQL API is only available in GitLab 18.6 and later. "
                    f"Current GitLab version: {gitlab_version.get() or 'unknown'}"
                }
            )

        try:
            # Extract and validate YAML, then send raw YAML string to API
            yaml_content = self._extract_and_validate_glql(glql_query)

            response = await self.gitlab_client.apost(
                path="/api/v4/glql",
                body=json.dumps({"glql_yaml": yaml_content}),
            )

            if not response.is_success():
                return json.dumps(
                    {
                        "error": f"GLQL API response status {response.status_code}: {response.body}"
                    }
                )

            return json.dumps(response.body)

        except ValueError as e:
            return json.dumps({"error": str(e)})

    def format_display_message(
        self, args: GLQLQueryInput, _tool_response: Any = None
    ) -> str:
        return "Execute GLQL query"
