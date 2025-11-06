import json
from typing import Any, Type

from packaging.version import InvalidVersion, Version
from pydantic import BaseModel, Field

from duo_workflow_service.interceptors.gitlab_version_interceptor import gitlab_version
from duo_workflow_service.tools.duo_base_tool import DuoBaseTool
from duo_workflow_service.tracking.errors import log_exception


class GLQLQueryInput(BaseModel):
    glql_yaml: str = Field(
        description="""GLQL query as a YAML string.

        All YAML parameters (query, display, fields, title, sort, limit, etc) are optional
        and will use API defaults if not specified. The YAML string can also be in simple
        query format.

        An example tool call is presented below
        {
            "glql_yaml": "---\ndisplay: table\nfields: title, state, author, created\nsort: created desc\nlimit: 100\n---\ntype = Issue and project = \"gitlab-duo/test\""
        }
        """
    )


class RunGLQLQuery(DuoBaseTool):
    name: str = "run_glql_query"
    description: str = """Execute a GLQL (GitLab Query Language) query and return results.

    Accepts a GLQL query as a YAML string named "glql_yaml". GLQL is transformed internally
    to GraphQL and returns structured data about GitLab issues, merge requests, and epics.

    Returns structured data including query results, pagination info, and field metadata.
    """
    args_schema: Type[BaseModel] = GLQLQueryInput
    handle_tool_error: bool = True

    async def _execute(self, glql_yaml: str) -> str:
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
            # Send GLQL YAML string directly to the API
            response = await self.gitlab_client.apost(
                path="/api/v4/glql",
                body=json.dumps({"glql_yaml": glql_yaml}),
                parse_json=True,
                use_http_response=True,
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
