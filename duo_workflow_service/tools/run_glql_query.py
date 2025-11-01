import json
import re
from typing import Any, Type

import yaml
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool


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

    def _parse_glql_query(self, glql_query: str) -> dict:
        """Parse a GLQL query block into parameters using YAML parser."""
        # Extract content between ```glql and ``` markers
        glql_pattern = r'```glql\s*\n(.*?)\n\s*```'
        match = re.search(glql_pattern, glql_query, re.DOTALL | re.MULTILINE)
        
        if match:
            yaml_content = match.group(1)
        else:
            raise ValueError("No GLQL block found, eg ```glql ```")
        
        # Remove leading whitespace from each line and filter empty lines
        lines = yaml_content.split('\n')
        yaml_content = '\n'.join(line.strip() for line in lines if line.strip())

        try:
            params = yaml.safe_load(yaml_content)
            if not params:
                raise ValueError("Empty GLQL block")
            return params
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid GLQL syntax: {e}")
    
    def _validate_query_param(self, params: dict) -> str | None:
        """Validate query parameter. Returns error message or None if valid."""
        if "query" not in params:
            return "GLQL block must include a 'query' parameter"
        if not isinstance(params["query"], str):
            return "Query parameter must be a string"
        return None

    async def _execute(self, glql_query: str) -> str:
        """Execute a GLQL query and return the results."""
        try:
            # Parse the GLQL query block
            params = self._parse_glql_query(glql_query)
            
            if error := self._validate_query_param(params):
                return json.dumps({
                    "error": error,
                    "success": False
                })

            # Make the API call with parsed params as-is
            response = await self.gitlab_client.apost(
                path="/api/v4/glql",
                body=json.dumps(params),
                parse_json=True,
                use_http_response=True
            )

            if not response.is_success():
                return json.dumps({
                    "error": f"GLQL API request failed with status {response.status_code}: {response.body}",
                    "success": False
                })

            return json.dumps(response.body)

        except ValueError as e:
            return json.dumps({
                "error": str(e),
                "success": False
            })
        except Exception as e:
            return json.dumps({
                "error": f"Failed to execute GLQL query: {str(e)}",
                "success": False
            })

    def format_display_message(
        self, args: GLQLQueryInput, _tool_response: Any = None
    ) -> str:
        return "Execute GLQL query"
