"""Generic GitLab API tools for read-only operations.

These tools provide generic access to GitLab REST API and GraphQL API for read operations,
reducing token consumption and maintenance overhead compared to specialized tools.
"""

import json
import re
from typing import Any, Dict, Optional, Type, Union
from urllib.parse import parse_qs, urlencode, urlparse

import structlog
from gitlab_cloud_connector import GitLabUnitPrimitive
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from duo_workflow_service.gitlab.url_parser import GitLabUrlParseError, GitLabUrlParser
from duo_workflow_service.tools.duo_base_tool import DuoBaseTool

log = structlog.stdlib.get_logger("workflow")


class GitLabApiGetInput(BaseModel):
    """Input schema for gitlab_api_get tool."""

    endpoint: Optional[str] = Field(
        default=None,
        description=(
            "The GitLab API endpoint path (e.g., '/api/v4/projects/13/merge_requests/42'). "
            "Must start with '/api/v4/'. Either endpoint or url must be provided."
        ),
    )
    url: Optional[str] = Field(
        default=None,
        description=(
            "A GitLab resource URL (e.g., 'https://gitlab.com/namespace/project/-/merge_requests/42'). "
            "The tool will parse the URL and convert it to the appropriate API endpoint. "
            "Either endpoint or url must be provided."
        ),
    )
    params: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Optional query parameters as a dictionary. "
            "Example: {'state': 'opened', 'per_page': 20, 'page': 1}"
        ),
    )


class GitLabGraphQLInput(BaseModel):
    """Input schema for gitlab_graphql tool."""

    query: str = Field(
        description=(
            "The GraphQL query string. Only queries are supported, not mutations. "
            "Example: 'query($projectPath: ID!) { project(fullPath: $projectPath) { name description } }'"
        )
    )
    variables: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional variables for the GraphQL query as a dictionary.",
    )


class GitLabApiGet(DuoBaseTool):
    """Generic tool for making read-only GitLab REST API GET requests.

    This tool provides access to any GitLab REST API GET endpoint, reducing the need
    for specialized tools for every read operation. It supports both direct API endpoint
    paths and GitLab resource URLs which are automatically parsed.

    Security: Only supports GET requests. All write operations (POST, PUT, DELETE) must
    use specialized tools with proper validation.

    Examples:
        # Using endpoint directly
        gitlab_api_get(endpoint="/api/v4/projects/13/merge_requests/42")

        # Using endpoint with parameters
        gitlab_api_get(
            endpoint="/api/v4/projects/13/merge_requests",
            params={"state": "opened", "author_username": "janedoe"}
        )

        # Using GitLab URL (automatically parsed)
        gitlab_api_get(url="https://gitlab.com/namespace/project/-/merge_requests/42")

        # Get project information
        gitlab_api_get(endpoint="/api/v4/projects/13")

        # List merge request notes
        gitlab_api_get(endpoint="/api/v4/projects/13/merge_requests/42/notes")

        # List issues with filters
        gitlab_api_get(
            endpoint="/api/v4/projects/13/issues",
            params={"state": "opened", "labels": "bug,urgent"}
        )
    """

    name: str = "gitlab_api_get"
    description: str = (
        "Make read-only GET requests to any GitLab REST API endpoint. "
        "Supports both direct API endpoint paths and GitLab resource URLs. "
        "Use this to retrieve information about projects, merge requests, issues, pipelines, "
        "commits, users, or any other GitLab resource. "
        "\n\nCommon API patterns:\n"
        "- Projects: /api/v4/projects/{id}\n"
        "- Merge Requests: /api/v4/projects/{id}/merge_requests/{iid}\n"
        "- Issues: /api/v4/projects/{id}/issues/{iid}\n"
        "- Pipelines: /api/v4/projects/{id}/pipelines/{id}\n"
        "- Commits: /api/v4/projects/{id}/repository/commits/{sha}\n"
        "- Users: /api/v4/users/{id}\n"
        "\nSee https://docs.gitlab.com/ee/api/ for full API documentation."
    )
    args_schema: Type[BaseModel] = GitLabApiGetInput
    unit_primitive: Optional[GitLabUnitPrimitive] = None

    async def _execute(
        self,
        endpoint: Optional[str] = None,
        url: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> str:
        """Execute the generic GitLab API GET request.

        Args:
            endpoint: The API endpoint path (must start with /api/v4/)
            url: A GitLab resource URL to parse and convert to an endpoint
            params: Optional query parameters
            **kwargs: Additional keyword arguments (ignored)

        Returns:
            JSON string with the API response or error information
        """
        # Validate that at least one of endpoint or url is provided
        if not endpoint and not url:
            return json.dumps(
                {
                    "error": "Either 'endpoint' or 'url' parameter must be provided",
                    "details": "Please provide either an API endpoint path or a GitLab resource URL",
                }
            )

        # If url is provided, parse it to get the endpoint
        if url and not endpoint:
            try:
                endpoint = self._parse_gitlab_url_to_endpoint(url)
            except GitLabUrlParseError as e:
                return json.dumps(
                    {
                        "error": "Failed to parse GitLab URL",
                        "url": url,
                        "details": str(e),
                    }
                )

        # Validate endpoint format
        if not endpoint.startswith("/api/v4/"):
            return json.dumps(
                {
                    "error": "Invalid endpoint format",
                    "endpoint": endpoint,
                    "details": "Endpoint must start with '/api/v4/'",
                }
            )

        # Build query string if params are provided
        query_string = ""
        if params:
            # Filter out None values
            filtered_params = {k: v for k, v in params.items() if v is not None}
            if filtered_params:
                query_string = "?" + urlencode(filtered_params, doseq=True)

        # Construct full path
        full_path = f"{endpoint}{query_string}"

        try:
            log.info("Making generic GitLab API GET request", extra={"path": full_path})

            response = await self.gitlab_client.aget(
                path=full_path,
                use_http_response=True,
            )

            if not response.is_success():
                # Safely handle response body for logging
                body_preview = None
                if response.body:
                    if isinstance(response.body, str):
                        body_preview = response.body[:500]
                    else:
                        body_preview = str(response.body)[:500]

                log.warning(
                    "GitLab API GET request failed",
                    extra={
                        "status_code": response.status_code,
                        "path": full_path,
                        "response_body": body_preview,
                    },
                )
                return json.dumps(
                    {
                        "error": f"API request failed with status {response.status_code}",
                        "status_code": response.status_code,
                        "endpoint": endpoint,
                        "details": (
                            response.body
                            if response.body
                            else "No error details provided"
                        ),
                    }
                )

            # Parse response body
            try:
                # Response body might already be parsed
                if isinstance(response.body, (dict, list)):
                    result = response.body
                else:
                    result = json.loads(response.body)

                return json.dumps(
                    {
                        "status": "success",
                        "data": result,
                    }
                )
            except json.JSONDecodeError:
                # If response is not JSON, return as string
                return json.dumps(
                    {
                        "status": "success",
                        "data": response.body,
                    }
                )

        except Exception as e:
            log.error(
                "Exception during GitLab API GET request",
                extra={"path": full_path, "error": str(e)},
                exc_info=True,
            )
            return json.dumps(
                {
                    "error": "Request failed with exception",
                    "endpoint": endpoint,
                    "details": str(e),
                }
            )

    def _parse_gitlab_url_to_endpoint(self, url: str) -> str:
        """Parse a GitLab resource URL and convert it to an API endpoint.

        Args:
            url: A GitLab resource URL (e.g., https://gitlab.com/namespace/project/-/merge_requests/42)

        Returns:
            The corresponding API endpoint path

        Raises:
            GitLabUrlParseError: If the URL cannot be parsed
        """
        parsed_url = urlparse(url)
        path = parsed_url.path

        # Define URL patterns and their corresponding API endpoints
        # Merge Request URL: /namespace/project/-/merge_requests/42
        mr_pattern = r"^/(.+?)/-/merge_requests/(\d+)"
        mr_match = re.match(mr_pattern, path)
        if mr_match:
            project_path = mr_match.group(1)
            mr_iid = mr_match.group(2)
            # URL-encode the project path
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}/merge_requests/{mr_iid}"

        # Issue URL: /namespace/project/-/issues/10
        issue_pattern = r"^/(.+?)/-/issues/(\d+)"
        issue_match = re.match(issue_pattern, path)
        if issue_match:
            project_path = issue_match.group(1)
            issue_iid = issue_match.group(2)
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}/issues/{issue_iid}"

        # Pipeline URL: /namespace/project/-/pipelines/123
        pipeline_pattern = r"^/(.+?)/-/pipelines/(\d+)"
        pipeline_match = re.match(pipeline_pattern, path)
        if pipeline_match:
            project_path = pipeline_match.group(1)
            pipeline_id = pipeline_match.group(2)
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}/pipelines/{pipeline_id}"

        # Job/Build URL: /namespace/project/-/jobs/456
        job_pattern = r"^/(.+?)/-/jobs/(\d+)"
        job_match = re.match(job_pattern, path)
        if job_match:
            project_path = job_match.group(1)
            job_id = job_match.group(2)
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}/jobs/{job_id}"

        # Commit URL: /namespace/project/-/commit/abc123
        commit_pattern = r"^/(.+?)/-/commit/([0-9a-f]+)"
        commit_match = re.match(commit_pattern, path)
        if commit_match:
            project_path = commit_match.group(1)
            commit_sha = commit_match.group(2)
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}/repository/commits/{commit_sha}"

        # Epic URL: /groups/namespace/-/epics/5
        epic_pattern = r"^/groups/(.+?)/-/epics/(\d+)"
        epic_match = re.match(epic_pattern, path)
        if epic_match:
            group_path = epic_match.group(1)
            epic_iid = epic_match.group(2)
            encoded_group_path = group_path.replace("/", "%2F")
            return f"/api/v4/groups/{encoded_group_path}/epics/{epic_iid}"

        # Project URL: /namespace/project
        # This is a bit tricky as we need to distinguish from other URLs
        # We'll check if it's a simple project path without resource indicators
        project_pattern = r"^/([^/]+(?:/[^/]+)*?)/?$"
        project_match = re.match(project_pattern, path)
        if project_match and "/-/" not in path:
            project_path = project_match.group(1)
            encoded_project_path = project_path.replace("/", "%2F")
            return f"/api/v4/projects/{encoded_project_path}"

        # If no pattern matches, raise an error
        raise GitLabUrlParseError(
            f"Unable to parse GitLab URL: {url}. "
            "Supported URL formats: projects, merge requests, issues, pipelines, jobs, commits, epics. "
            "Please provide a valid GitLab resource URL or use the 'endpoint' parameter instead."
        )

    def format_display_message(
        self, args: GitLabApiGetInput, _tool_response: Any = None
    ) -> str:
        """Format a display message for the tool execution."""
        if args.url:
            return f"Fetching GitLab resource: {args.url}"
        elif args.endpoint:
            params_str = f" with params {args.params}" if args.params else ""
            return f"Making GitLab API request: {args.endpoint}{params_str}"
        return "Making GitLab API request"


class GitLabGraphQL(DuoBaseTool):
    """Generic tool for making read-only GitLab GraphQL queries.

    This tool provides access to GitLab's GraphQL API for complex read operations.
    It only supports queries, not mutations, maintaining read-only access.

    Security: Only supports GraphQL queries. All mutations (write operations) must
    use specialized tools with proper validation.

    Examples:
        # Get merge request with notes
        gitlab_graphql(
            query='''
                query($projectPath: ID!, $iid: String!) {
                    project(fullPath: $projectPath) {
                        mergeRequest(iid: $iid) {
                            title
                            description
                            author { username }
                            diffStats { additions deletions }
                            notes { nodes { body author { username } } }
                        }
                    }
                }
            ''',
            variables={"projectPath": "namespace/project", "iid": "42"}
        )

        # Get project with recent merge requests
        gitlab_graphql(
            query='''
                query($projectPath: ID!) {
                    project(fullPath: $projectPath) {
                        name
                        description
                        mergeRequests(first: 10, state: opened) {
                            nodes {
                                title
                                author { username }
                                createdAt
                            }
                        }
                    }
                }
            ''',
            variables={"projectPath": "namespace/project"}
        )
    """

    name: str = "gitlab_graphql"
    description: str = (
        "Execute read-only GraphQL queries against the GitLab GraphQL API. "
        "Use this for complex queries that need to fetch data from multiple related resources "
        "or when you need more flexibility than the REST API provides. "
        "Only queries are supported; mutations (write operations) are not allowed. "
        "\n\nSee https://docs.gitlab.com/ee/api/graphql/ for GraphQL API documentation."
    )
    args_schema: Type[BaseModel] = GitLabGraphQLInput
    unit_primitive: Optional[GitLabUnitPrimitive] = None

    async def _execute(
        self, query: str, variables: Optional[Dict[str, Any]] = None, **kwargs: Any
    ) -> str:
        """Execute a GraphQL query against the GitLab GraphQL API.

        Args:
            query: The GraphQL query string
            variables: Optional variables for the query
            **kwargs: Additional keyword arguments (ignored)

        Returns:
            JSON string with the GraphQL response or error information
        """
        # Validate that the query is not a mutation
        # Simple check: look for "mutation" keyword at the start of the query
        query_stripped = query.strip().lower()
        if query_stripped.startswith("mutation"):
            return json.dumps(
                {
                    "error": "GraphQL mutations are not allowed",
                    "details": "This tool only supports read-only queries. Use specialized tools for write operations.",
                }
            )

        # Build the GraphQL request payload
        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        try:
            log.info(
                "Making GitLab GraphQL query", extra={"has_variables": bool(variables)}
            )

            response = await self.gitlab_client.apost(
                path="/api/graphql",
                body=json.dumps(payload),
                use_http_response=True,
            )

            if not response.is_success():
                log.warning(
                    "GitLab GraphQL query failed",
                    extra={
                        "status_code": response.status_code,
                        "response_body": response.body[:500] if response.body else None,
                    },
                )
                return json.dumps(
                    {
                        "error": f"GraphQL query failed with status {response.status_code}",
                        "status_code": response.status_code,
                        "details": (
                            response.body
                            if response.body
                            else "No error details provided"
                        ),
                    }
                )

            # Parse response body
            try:
                if isinstance(response.body, dict):
                    result = response.body
                else:
                    result = json.loads(response.body)

                # Check for GraphQL errors in the response
                if "errors" in result and result["errors"]:
                    return json.dumps(
                        {
                            "error": "GraphQL query returned errors",
                            "graphql_errors": result["errors"],
                            "data": result.get("data"),
                        }
                    )

                return json.dumps(
                    {
                        "status": "success",
                        "data": result.get("data"),
                    }
                )

            except json.JSONDecodeError as e:
                return json.dumps(
                    {
                        "error": "Failed to parse GraphQL response",
                        "details": str(e),
                    }
                )

        except Exception as e:
            log.error(
                "Exception during GitLab GraphQL query",
                extra={"error": str(e)},
                exc_info=True,
            )
            return json.dumps(
                {
                    "error": "GraphQL query failed with exception",
                    "details": str(e),
                }
            )

    def format_display_message(
        self, args: GitLabGraphQLInput, _tool_response: Any = None
    ) -> str:
        """Format a display message for the tool execution."""
        has_vars = " with variables" if args.variables else ""
        return f"Executing GitLab GraphQL query{has_vars}"
