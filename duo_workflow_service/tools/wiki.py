import json
import logging
from typing import Any, Optional, Type
from urllib.parse import quote

from gitlab_cloud_connector import GitLabUnitPrimitive
from langchain_core.tools import ToolException
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool

logger = logging.getLogger(__name__)

# editorconfig-checker-disable
WIKI_IDENTIFICATION_DESCRIPTION = """To identify a wiki page, you must provide:
- project_id (namespace path) or group_id (namespace path) along with a slug

If you encounter a GitLab URL, extract the parameters as follows:
- https://gitlab.com/namespace/project/-/wikis/home
  > project_id="namespace/project", slug="home"
- https://gitlab.com/groups/namespace/group/-/wikis/home
  > group_id="namespace/group", slug="home"
- https://gitlab.com/namespace/project/-/wikis/dir/page_name
  > project_id="namespace/project", slug="dir/page_name"

The slug is the unique identifier for the wiki page. It comes after the '/-/wikis/' part of the URL.
For group wikis, the group_id is the path that comes after '/groups/' and before '/-/wikis/'.
For project wikis, the project_id is the full namespace/project path before '/-/wikis/'.
"""
# editorconfig-checker-enable


class WikiBaseTool(DuoBaseTool):
    unit_primitive: GitLabUnitPrimitive = GitLabUnitPrimitive.DUO_AGENT_PLATFORM


class WikiResourceInput(BaseModel):
    """Input model for wiki page resources that can belong to either a project or group."""

    project_id: Optional[str] = Field(
        default=None,
        description=(
            "The namespace path of the project (e.g., 'namespace/project'). "
            "Required if group_id is not provided."
        ),
    )
    group_id: Optional[str] = Field(
        default=None,
        description=(
            "The namespace path of the group (e.g., 'namespace/group'). "
            "Required if project_id is not provided."
        ),
    )
    slug: str = Field(
        description=(
            "The slug of the wiki page (e.g., 'home', 'dir/page_name'). Required."
        ),
    )


class GetWikiPage(WikiBaseTool):
    name: str = "get_wiki_page"
    description: str = f"""Get a single wiki page from a GitLab project or group, including all its comments.

{WIKI_IDENTIFICATION_DESCRIPTION}

Examples:
- Get wiki page from a project:
    get_wiki_page(project_id="namespace/project", slug="home")
- Get wiki page from a group:
    get_wiki_page(group_id="namespace/group", slug="documentation")
- Get nested wiki page:
    get_wiki_page(project_id="namespace/project", slug="dir/page_name")
"""
    args_schema: Type[BaseModel] = WikiResourceInput  # type: ignore

    # pylint: disable=too-many-branches
    async def _execute(self, slug: str, **kwargs: Any) -> str:
        project_id = kwargs.get("project_id")
        group_id = kwargs.get("group_id")

        # Validate that we have the required parameters
        if project_id and group_id:
            raise ToolException(
                "Only one of 'project_id' or 'group_id' should be provided, not both"
            )

        if not project_id and not group_id:
            raise ToolException("Either 'project_id' or 'group_id' must be provided")

        # Determine resource type based on which ID is provided
        resource_type = "project" if project_id else "group"
        resource_id = project_id if project_id else group_id

        # Type assertion for mypy - validation above ensures resource_id is not None
        assert resource_id is not None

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
        resource_type = "project" if args.project_id else "group"
        resource_id = args.project_id if args.project_id else args.group_id
        return f"Read wiki page '{args.slug}' in {resource_type} {resource_id}"
