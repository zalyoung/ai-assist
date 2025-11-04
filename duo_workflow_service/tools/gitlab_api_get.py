from typing import Any, Type, Optional, Dict
import os

import structlog
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool
from duo_workflow_service.gitlab.direct_http_client import DirectGitLabHttpClient

log = structlog.stdlib.get_logger(__name__)


class GitLabApiGetInput(BaseModel):
    endpoint: str = Field(
        description="The GitLab API endpoint path (e.g., '/api/v4/projects/123' or '/api/v4/users/456')"
    )
    params: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional query parameters to include in the request (e.g., {'per_page': 100, 'page': 1, 'state': 'opened'})"
    )


class GitLabApiGet(DuoBaseTool):
    name: str = "gitlab_api_get"
    description: str = """Make a GET request to the GitLab API endpoint of the GitLab instance the user is using right now.

    Use this tool to fetch data from any GitLab API endpoint.
    The endpoint should be the full path starting with /api/v4/.

    Examples:
    - Get a specific project: endpoint='/api/v4/projects/123'
    - Get a user: endpoint='/api/v4/users/456'
    - Get project issues: endpoint='/api/v4/projects/123/issues'
    - Get merge requests: endpoint='/api/v4/projects/123/merge_requests'
    - Get merge requests with filters: endpoint='/api/v4/projects/123/merge_requests', params={'state': 'opened', 'per_page': 50}
    """
    args_schema: Type[BaseModel] = GitLabApiGetInput  # type: ignore

    async def _execute(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> str:
        gl_client = DirectGitLabHttpClient(base_url="http://gdk.test:3333", gitlab_token=os.getenv("GDK_API_TOKEN", None))

        log.info("Making GitLab API GET request", endpoint=endpoint, params=params)

        response = await gl_client.aget(
            path=endpoint,
            params=params,
            parse_json=True,
            use_http_response=True,
        )

        if not response.is_success():
            log.error(
                "GitLab API GET request failed with status %s: %s",
                response.status_code,
                response.body,
            )
        else:
            log.info(
                "GitLab API GET request successful",
                endpoint=endpoint,
                status_code=response.status_code,
            )

        return response.body

    def format_display_message(
        self, args: GitLabApiGetInput, _tool_response: Any = None
    ) -> str:
        params_str = f" with params {args.params}" if args.params else ""
        return f"Making GET request to GitLab API: {args.endpoint}{params_str}"
