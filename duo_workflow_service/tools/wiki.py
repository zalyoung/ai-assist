import json
import logging
from typing import Any, Optional, Type, Union
from urllib.parse import quote

from gitlab_cloud_connector import GitLabUnitPrimitive
from langchain_core.tools import ToolException
from pydantic import BaseModel, Field

from duo_workflow_service.gitlab.url_parser import GitLabUrlParseError, GitLabUrlParser
from duo_workflow_service.tools.duo_base_tool import DuoBaseTool

logger = logging.getLogger(__name__)

# editorconfig-checker-disable
WIKI_IDENTIFICATION_DESCRIPTION = """To identify a wiki page you can provide either:
- A GitLab URL (e.g., https://gitlab.com/namespace/project/-/wikis/home), or
- project_id or group_id along with a slug

When extracting from URLs:
- https://gitlab.com/namespace/project/-/wikis/home
  > project_id="namespace/project", slug="home"
- https://gitlab.com/groups/namespace/group/-/wikis/home
  > group_id="namespace/group", slug="home"
- https://gitlab.com/namespace/project/-/wikis/dir/page_name
  > project_id="namespace/project", slug="dir/page_name"

The slug is the unique identifier for the wiki page.
"""
# editorconfig-checker-enable


class WikiBaseTool(DuoBaseTool):
    unit_primitive: GitLabUnitPrimitive = GitLabUnitPrimitive.DUO_AGENT_PLATFORM


class WikiResourceInput(BaseModel):
    """Input model for wiki page resources that can belong to either a project or group."""

    url: Optional[str] = Field(
        default=None,
        description="GitLab URL for the wiki page (alternative to providing project_id/group_id + slug).",
    )
    project_id: Optional[Union[int, str]] = Field(
        default=None,
        description=(
            "The ID or path of the project (e.g., '123' or 'namespace/project'). "
            "Required if group_id is not provided."
        ),
    )
    group_id: Optional[Union[int, str]] = Field(
        default=None,
        description=(
            "The ID or path of the group (e.g., '456' or 'namespace/group'). "
            "Required if project_id is not provided."
        ),
    )
    slug: Optional[str] = Field(
        default=None,
        description=(
            "The slug of the wiki page (e.g., 'home', 'dir/page_name'). "
            "URL encoding is handled automatically. Required when not using url parameter."
        ),
    )


class GetWikiPage(WikiBaseTool):
    name: str = "get_wiki_page"
    description: str = f"""Get a single wiki page from a GitLab project or group, including all its comments.

{WIKI_IDENTIFICATION_DESCRIPTION}

Examples:
- Get wiki page using URL:
    get_wiki_page(url="https://gitlab.com/namespace/project/-/wikis/home")
- Get wiki page from a project by ID:
    get_wiki_page(project_id=13, slug="home")
- Get wiki page from a project by path:
    get_wiki_page(project_id="namespace/project", slug="home")
- Get wiki page from a group:
    get_wiki_page(group_id="namespace/group", slug="documentation")
- Get nested wiki page:
    get_wiki_page(project_id=13, slug="dir/page_name")
"""
    args_schema: Type[BaseModel] = WikiResourceInput  # type: ignore

    # pylint: disable=too-many-branches
    async def _execute(self, slug: Optional[str] = None, **kwargs: Any) -> str:
        url = kwargs.get("url")
        project_id = kwargs.get("project_id")
        group_id = kwargs.get("group_id")

        # Determine resource type, ID, and slug from inputs
        if url:
            # Parse URL to extract resource type, ID, and slug
            try:
                # Determine if it's a project or group wiki based on URL structure
                url_resource_type = "group" if "/groups/" in url else "project"

                if url_resource_type == "project":
                    resource_id, slug = GitLabUrlParser.parse_project_wiki_url(
                        url, self.gitlab_host
                    )
                    resource_type = "project"
                else:
                    resource_id, slug = GitLabUrlParser.parse_group_wiki_url(
                        url, self.gitlab_host
                    )
                    resource_type = "group"

                # URL parser already returns encoded IDs and slugs, so use them directly
                encoded_resource_id = resource_id
                encoded_slug = slug

            except GitLabUrlParseError as e:
                raise ToolException(f"Failed to parse URL: {str(e)}")
        else:
            # Validate that we have the required parameters
            if project_id and group_id:
                raise ToolException(
                    "Only one of 'project_id' or 'group_id' should be provided, not both"
                )

            if not project_id and not group_id:
                raise ToolException(
                    "Either 'project_id' or 'group_id' must be provided (or provide a URL)"
                )

            if not slug:
                raise ToolException("'slug' parameter is required when not using URL")

            # Determine resource type based on which ID is provided
            resource_type = "project" if project_id else "group"
            resource_id = str(project_id) if project_id else str(group_id)

            # URL-encode the slug and resource_id for API calls
            encoded_slug = quote(slug, safe="")
            encoded_resource_id = quote(resource_id, safe="")

        # Determine API path for wiki page based on resource type
        if resource_type == "project":
            wiki_path = f"/api/v4/projects/{encoded_resource_id}/wikis/{encoded_slug}"
        else:  # group
            wiki_path = f"/api/v4/groups/{encoded_resource_id}/wikis/{encoded_slug}"

        # First API call: Get the wiki page
        wiki_response = await self.gitlab_client.aget(
            path=wiki_path,
            parse_json=False,
            use_http_response=True,
        )

        if not wiki_response.is_success():
            logger.error(
                "Wiki page API error - Status: %s, Body: %s",
                wiki_response.status_code,
                wiki_response.body,
            )
            raise ToolException(
                f"Failed to fetch wiki page: HTTP {wiki_response.status_code}. "
                f"Verify that the {resource_type}_id '{resource_id}' and slug '{slug}' are correct."
            )

        wiki_page = wiki_response.body

        # Parse wiki_page if it's a string (when parse_json=False)
        if isinstance(wiki_page, str):
            try:
                wiki_page_dict = json.loads(wiki_page)
            except json.JSONDecodeError as e:
                logger.error("Failed to parse wiki page JSON: %s", str(e))
                raise ToolException(
                    f"Failed to parse wiki page response as JSON: {str(e)}"
                )
        else:
            wiki_page_dict = wiki_page

        # Extract wiki_page_meta_id from the response for fetching notes
        wiki_page_meta_id = None
        if isinstance(wiki_page_dict, dict):
            wiki_page_meta_id = wiki_page_dict.get("wiki_page_meta_id")

        if not wiki_page_meta_id:
            logger.warning(
                "Could not extract wiki_page_meta_id from response, cannot fetch notes. Response type: %s",
                type(wiki_page_dict).__name__,
            )
            # Return wiki page without notes
            return json.dumps(
                {
                    "wiki_page": wiki_page,
                    "notes_error": "Could not extract wiki_page_meta_id from response",
                }
            )

        # Determine notes API path based on resource type and wiki_page_meta_id
        if resource_type == "project":
            notes_path = f"/api/v4/projects/{encoded_resource_id}/wiki_pages/{wiki_page_meta_id}/notes"
        else:  # group
            notes_path = f"/api/v4/groups/{encoded_resource_id}/wiki_pages/{wiki_page_meta_id}/notes"

        # Second API call: Get the notes/comments for the wiki page
        try:
            notes_response = await self.gitlab_client.aget(
                path=notes_path,
                parse_json=False,
                use_http_response=True,
            )

            if not notes_response.is_success():
                logger.warning(
                    "Wiki notes API error - Status: %s, Body: %s",
                    notes_response.status_code,
                    notes_response.body,
                )
                # Return wiki page with notes error (graceful degradation)
                return json.dumps(
                    {
                        "wiki_page": wiki_page,
                        "notes_error": f"Failed to fetch notes: HTTP {notes_response.status_code}",
                    }
                )

            notes = notes_response.body

            # Both calls succeeded
            return json.dumps({"wiki_page": wiki_page, "notes": notes})

        except Exception as notes_error:
            logger.warning("Exception while fetching wiki notes: %s", str(notes_error))
            # Return wiki page with notes error (graceful degradation)
            return json.dumps(
                {
                    "wiki_page": wiki_page,
                    "notes_error": f"Failed to fetch notes: {str(notes_error)}",
                }
            )

    def format_display_message(
        self, args: WikiResourceInput, _tool_response: Any = None
    ) -> str:
        if args.url:
            return f"Read wiki page {args.url}"
        resource_type = "project" if args.project_id else "group"
        resource_id = args.project_id if args.project_id else args.group_id
        return f"Read wiki page '{args.slug}' in {resource_type} {resource_id}"
