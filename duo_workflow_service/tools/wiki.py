import json
import logging
from typing import Any, List, NamedTuple, Optional, Type, Union
from urllib.parse import quote

from gitlab_cloud_connector import GitLabUnitPrimitive
from pydantic import BaseModel, Field

from duo_workflow_service.gitlab.url_parser import GitLabUrlParseError, GitLabUrlParser
from duo_workflow_service.tools.duo_base_tool import DuoBaseTool

logger = logging.getLogger(__name__)

# editorconfig-checker-disable
WIKI_IDENTIFICATION_DESCRIPTION = """To identify a wiki page you must provide either:
- project_id or group_id and slug, or
- A GitLab URL like:
  - https://gitlab.com/namespace/project/-/wikis/home
  - https://gitlab.com/groups/namespace/group/-/wikis/home
  - https://gitlab.com/namespace/project/-/wikis/dir%2Fpage_name

The slug is a unique string identifier for the wiki page (URL-encoded for nested pages).
"""
# editorconfig-checker-enable


class WikiURLValidationResult(NamedTuple):
    resource_type: Optional[str]  # "project" or "group"
    resource_id: Optional[str]
    slug: Optional[str]
    errors: List[str]


class WikiBaseTool(DuoBaseTool):
    unit_primitive: GitLabUnitPrimitive = GitLabUnitPrimitive.DUO_AGENT_PLATFORM

    # pylint: disable=too-many-branches
    def _validate_wiki_url(
        self,
        url: Optional[str],
        project_id: Optional[Union[int, str]],
        group_id: Optional[Union[int, str]],
        slug: Optional[str],
    ) -> WikiURLValidationResult:
        """Validate wiki URL and extract resource type, ID, and slug.

        Args:
            url: The GitLab URL to parse
            project_id: The project ID provided by the user
            group_id: The group ID provided by the user
            slug: The wiki page slug provided by the user

        Returns:
            WikiURLValidationResult containing:
                - The resource type ("project" or "group")
                - The validated resource ID
                - The validated slug
                - A list of error messages (empty if validation succeeded)
        """
        errors = []

        if not url:
            # No URL provided, must have either project_id or group_id, and slug
            if not project_id and not group_id:
                errors.append(
                    "'project_id' or 'group_id' must be provided when 'url' is not"
                )
            if project_id and group_id:
                errors.append(
                    "Only one of 'project_id' or 'group_id' should be provided, not both"
                )
            if not slug:
                errors.append("'slug' must be provided when 'url' is not")

            if errors:
                return WikiURLValidationResult(None, None, None, errors)

            resource_type = "project" if project_id else "group"
            resource_id = str(project_id) if project_id else str(group_id)
            return WikiURLValidationResult(resource_type, resource_id, slug, errors)

        try:
            # Parse URL to determine if it's a project or group wiki
            url_resource_type = "group" if "/groups/" in url else "project"

            if url_resource_type == "project":
                url_resource_id, url_slug = GitLabUrlParser.parse_project_wiki_url(
                    url, self.gitlab_host
                )
            else:
                url_resource_id, url_slug = GitLabUrlParser.parse_group_wiki_url(
                    url, self.gitlab_host
                )

            # Validate consistency if IDs are also provided
            if project_id is not None and url_resource_type == "project":
                if str(project_id) != url_resource_id:
                    errors.append(
                        f"Project ID mismatch: provided '{project_id}' but URL contains '{url_resource_id}'"
                    )
            elif group_id is not None and url_resource_type == "group":
                if str(group_id) != url_resource_id:
                    errors.append(
                        f"Group ID mismatch: provided '{group_id}' but URL contains '{url_resource_id}'"
                    )
            elif project_id is not None and url_resource_type == "group":
                errors.append("URL is for a group wiki but project_id was provided")
            elif group_id is not None and url_resource_type == "project":
                errors.append("URL is for a project wiki but group_id was provided")

            if slug is not None and slug != url_slug:
                errors.append(
                    f"Slug mismatch: provided '{slug}' but URL contains '{url_slug}'"
                )

            return WikiURLValidationResult(
                url_resource_type, url_resource_id, url_slug, errors
            )
        except GitLabUrlParseError as e:
            errors.append(f"Failed to parse URL: {str(e)}")
            fallback_resource_type: Optional[str] = (
                "project" if project_id else ("group" if group_id else None)
            )
            fallback_resource_id: Optional[str] = (
                str(project_id) if project_id else (str(group_id) if group_id else None)
            )
            return WikiURLValidationResult(
                fallback_resource_type, fallback_resource_id, slug, errors
            )


class WikiResourceInput(BaseModel):
    """Input model for wiki page resources that can belong to either a project or group."""

    url: Optional[str] = Field(
        default=None,
        description="GitLab URL for the wiki page. If provided, other ID fields are not required.",
    )
    project_id: Optional[Union[int, str]] = Field(
        default=None,
        description="The ID or URL-encoded path of the project. Required if URL and group_id are not provided.",
    )
    group_id: Optional[Union[int, str]] = Field(
        default=None,
        description="The ID or URL-encoded path of the group. Required if URL and project_id are not provided.",
    )
    slug: Optional[str] = Field(
        default=None,
        description=(
            "The URL-encoded slug of the wiki page (e.g., 'home', 'dir%2Fpage_name'). "
            "Required if URL is not provided."
        ),
    )


class GetWikiPage(WikiBaseTool):
    name: str = "get_wiki_page"
    description: str = f"""Get a single wiki page from a GitLab project or group, including all its comments.

{WIKI_IDENTIFICATION_DESCRIPTION}

For example:
- Given project_id 13 and slug "home", the tool call would be:
    get_wiki_page(project_id=13, slug="home")
- Given the URL https://gitlab.com/namespace/project/-/wikis/home, the tool call would be:
    get_wiki_page(url="https://gitlab.com/namespace/project/-/wikis/home")
- Given group_id "my-group" and slug "documentation", the tool call would be:
    get_wiki_page(group_id="my-group", slug="documentation")
- For nested wiki pages, the slug should be URL-encoded:
    get_wiki_page(project_id=13, slug="dir%2Fpage_name")
"""
    args_schema: Type[BaseModel] = WikiResourceInput  # type: ignore

    # pylint: disable=too-many-return-statements,too-many-branches
    async def _execute(self, slug: Optional[str] = None, **kwargs: Any) -> str:
        url = kwargs.get("url")
        project_id = kwargs.get("project_id")
        group_id = kwargs.get("group_id")

        # Validate inputs and determine resource type
        resource_type, resource_id, validated_slug, errors = self._validate_wiki_url(
            url, project_id, group_id, slug
        )

        if errors:
            return json.dumps({"error": "; ".join(errors)})

        # At this point, validation succeeded so validated_slug should not be None
        if not validated_slug:
            return json.dumps(
                {"error": "Internal error: slug is missing after validation"}
            )

        # URL-encode the slug for API calls
        encoded_slug = quote(validated_slug, safe="")

        # Determine API path for wiki page based on resource type
        if resource_type == "project":
            wiki_path = f"/api/v4/projects/{resource_id}/wikis/{encoded_slug}"
        else:  # group
            wiki_path = f"/api/v4/groups/{resource_id}/wikis/{encoded_slug}"

        try:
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
                return json.dumps(
                    {
                        "error": f"Failed to fetch wiki page: HTTP {wiki_response.status_code}"
                    }
                )

            wiki_page = wiki_response.body

            # Parse wiki_page if it's a string (when parse_json=False)
            if isinstance(wiki_page, str):
                try:
                    wiki_page_dict = json.loads(wiki_page)
                except json.JSONDecodeError as e:
                    logger.error("Failed to parse wiki page JSON: %s", str(e))
                    return json.dumps(
                        {
                            "wiki_page": wiki_page,
                            "notes_error": "Failed to parse wiki page response",
                        }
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
                return json.dumps(
                    {
                        "wiki_page": wiki_page,
                        "notes_error": "Could not extract wiki_page_meta_id from response",
                    }
                )

            # Determine notes API path based on resource type and wiki_page_meta_id
            if resource_type == "project":
                notes_path = f"/api/v4/projects/{resource_id}/wiki_pages/{wiki_page_meta_id}/notes"
            else:  # group
                notes_path = (
                    f"/api/v4/groups/{resource_id}/wiki_pages/{wiki_page_meta_id}/notes"
                )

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
                    # Return wiki page with notes error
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
                logger.warning(
                    "Exception while fetching wiki notes: %s", str(notes_error)
                )
                # Return wiki page with notes error
                return json.dumps(
                    {
                        "wiki_page": wiki_page,
                        "notes_error": f"Failed to fetch notes: {str(notes_error)}",
                    }
                )

        except Exception as e:
            logger.error("Exception while fetching wiki page: %s", str(e))
            return json.dumps({"error": str(e)})

    def format_display_message(
        self, args: WikiResourceInput, _tool_response: Any = None
    ) -> str:
        if args.url:
            return f"Read wiki page {args.url}"
        resource_type = "project" if args.project_id else "group"
        resource_id = args.project_id if args.project_id else args.group_id
        return f"Read wiki page '{args.slug}' in {resource_type} {resource_id}"
