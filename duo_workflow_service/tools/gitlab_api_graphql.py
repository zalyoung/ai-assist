from typing import Any, Type, Optional, Dict
import os

import structlog
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool
from duo_workflow_service.gitlab.direct_http_client import DirectGitLabHttpClient

log = structlog.stdlib.get_logger(__name__)


class GitLabApiGraphQLInput(BaseModel):
    query: str = Field(
        description="The GraphQL query string to execute (e.g., 'query { currentUser { id name } }')"
    )
    variables: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional variables to pass to the GraphQL query (e.g., {'projectPath': 'gitlab-org/gitlab', 'first': 10})"
    )


class GitLabApiGraphQL(DuoBaseTool):
    name: str = "gitlab_api_graphql"
    description: str = """Execute a GraphQL query against the GitLab API of the GitLab instance the user is using right now.

    Use this tool to fetch data using GraphQL queries from the GitLab API.
    GraphQL allows you to request exactly the data you need in a single request.

    Examples:
    - Get current user: query='query { currentUser { id name username } }'
    - Get project details: query='query($path: ID!) { project(fullPath: $path) { id name description } }', variables={'path': 'gitlab-org/gitlab'}
    - Get merge requests: query='query($path: ID!) { project(fullPath: $path) { mergeRequests(first: 10) { nodes { id title state } } } }', variables={'path': 'gitlab-org/gitlab'}
    - Get issues with filters: query='query($path: ID!, $state: IssuableState) { project(fullPath: $path) { issues(first: 20, state: $state) { nodes { id title state } } } }', variables={'path': 'gitlab-org/gitlab', 'state': 'opened'}
    """
    args_schema: Type[BaseModel] = GitLabApiGraphQLInput  # type: ignore

    async def _execute(self, query: str, variables: Optional[Dict[str, Any]] = None) -> str:
        gl_client = DirectGitLabHttpClient(base_url="http://gdk.test:3333", gitlab_token=os.getenv("GDK_API_TOKEN", None))

        log.info("Making GitLab GraphQL request", query=query[:100], variables=variables)

        try:
            response = await gl_client.graphql(
                query=query,
                variables=variables,
            )

            log.info(
                "GitLab GraphQL request successful",
                query=query[:100],
            )

            # Convert response to JSON string for consistent return type
            import json
            return json.dumps(response, indent=2)

        except Exception as e:
            log.error(
                "GitLab GraphQL request failed: %s",
                str(e),
            )
            return f"GraphQL request failed: {str(e)}"

    def format_display_message(
        self, args: GitLabApiGraphQLInput, _tool_response: Any = None
    ) -> str:
        # Truncate query for display if it's too long
        query_preview = args.query[:100] + "..." if len(args.query) > 100 else args.query
        variables_str = f" with variables {args.variables}" if args.variables else ""
        return f"Making GraphQL request to GitLab API: {query_preview}{variables_str}"
