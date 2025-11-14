import json
import logging
from typing import Any, Optional, Type

from gitlab_cloud_connector import GitLabUnitPrimitive
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool

logger = logging.getLogger(__name__)


class TodoBaseTool(DuoBaseTool):
    unit_primitive: GitLabUnitPrimitive = GitLabUnitPrimitive.ASK_ISSUE


class ListTodosInput(BaseModel):
    action: Optional[str] = Field(
        default=None,
        description=(
            "The action to be filtered. Can be assigned, mentioned, build_failed, "
            "marked, approval_required, unmergeable, directly_addressed, "
            "merge_train_removed, or review_requested."
        ),
    )
    author_id: Optional[int] = Field(
        default=None,
        description="The ID of an author",
    )
    project_id: Optional[int] = Field(
        default=None,
        description="The ID of a project",
    )
    group_id: Optional[int] = Field(
        default=None,
        description="The ID of a group",
    )
    state: Optional[str] = Field(
        default=None,
        description="The state of the to-do item. Can be either pending or done",
    )
    type: Optional[str] = Field(
        default=None,
        description=(
            "The type of to-do item. Can be either Issue, MergeRequest, "
            "DesignManagement::Design, or AlertManagement::Alert"
        ),
    )
    page: Optional[int] = Field(
        default=1,
        description="Page number. Default is 1.",
    )
    per_page: Optional[int] = Field(
        default=20,
        description="Number of items to list per page. Default is 20.",
    )


class ListTodos(TodoBaseTool):
    name: str = "list_todos"
    description: str = """Get a list of to-do items for the current user.
    By default, only returns the first 20 to-do items - use page parameter to get complete results.

    For example:
    - Get all pending to-do items:
        list_todos(state="pending")
    - Get to-do items for a specific project:
        list_todos(project_id=13)
    - Get to-do items where you were mentioned:
        list_todos(action="mentioned")
    - Get to-do items for merge requests:
        list_todos(type="MergeRequest")
    """
    args_schema: Type[BaseModel] = ListTodosInput

    async def _execute(self, **kwargs: Any) -> str:
        params = {k: v for k, v in kwargs.items() if v is not None}

        try:
            response = await self.gitlab_client.aget(
                path="/api/v4/todos",
                params=params,
                parse_json=False,
                use_http_response=True,
            )

            if not response.is_success():
                logger.error(
                    "API error - Status: %s, Body: %s",
                    response.status_code,
                    response.body,
                )

            return json.dumps({"todos": response.body})
        except Exception as e:
            return json.dumps({"error": str(e)})

    def format_display_message(
        self, args: ListTodosInput, _tool_response: Any = None
    ) -> str:
        filters = []
        if args.action:
            filters.append(f"action: {args.action}")
        if args.author_id:
            filters.append(f"author ID: {args.author_id}")
        if args.project_id:
            filters.append(f"project ID: {args.project_id}")
        if args.group_id:
            filters.append(f"group ID: {args.group_id}")
        if args.state:
            filters.append(f"state: {args.state}")
        if args.type:
            filters.append(f"type: {args.type}")

        filter_text = f" with filters: {', '.join(filters)}" if filters else ""
        return f"List to-do items{filter_text}"


class MarkTodoAsDoneInput(BaseModel):
    id: int = Field(
        description="The ID of the to-do item to mark as done",
    )


class MarkTodoAsDone(TodoBaseTool):
    name: str = "mark_todo_as_done"
    description: str = """Mark a single to-do item as done.

    For example:
    - Mark to-do item with ID 123 as done:
        mark_todo_as_done(id=123)
    """
    args_schema: Type[BaseModel] = MarkTodoAsDoneInput

    async def _execute(self, id: int, **kwargs: Any) -> str:
        try:
            response = await self.gitlab_client.apost(
                path=f"/api/v4/todos/{id}/mark_as_done",
                body=json.dumps({}),
                use_http_response=True,
            )

            if not response.is_success():
                logger.error(
                    "API error - Status: %s, Body: %s",
                    response.status_code,
                    response.body,
                )
                return json.dumps(
                    {"error": f"Failed to mark to-do as done: {response.status_code}"}
                )

            return json.dumps({"status": "success", "todo": response.body})
        except Exception as e:
            return json.dumps({"error": str(e)})

    def format_display_message(
        self, args: MarkTodoAsDoneInput, _tool_response: Any = None
    ) -> str:
        return f"Mark to-do item #{args.id} as done"


class MarkAllTodosAsDoneInput(BaseModel):
    pass


class MarkAllTodosAsDone(TodoBaseTool):
    name: str = "mark_all_todos_as_done"
    description: str = """Mark all pending to-do items for the current user as done.

    For example:
    - Mark all to-do items as done:
        mark_all_todos_as_done()
    """
    args_schema: Type[BaseModel] = MarkAllTodosAsDoneInput

    async def _execute(self, **kwargs: Any) -> str:
        try:
            response = await self.gitlab_client.apost(
                path="/api/v4/todos/mark_as_done",
                body=json.dumps({}),
                use_http_response=True,
            )

            if not response.is_success():
                logger.error(
                    "API error - Status: %s, Body: %s",
                    response.status_code,
                    response.body,
                )
                return json.dumps(
                    {
                        "error": f"Failed to mark all to-dos as done: {response.status_code}"
                    }
                )

            # The response is a 204 No Content, so we just return success
            return json.dumps(
                {"status": "success", "message": "All to-do items marked as done"}
            )
        except Exception as e:
            return json.dumps({"error": str(e)})

    def format_display_message(
        self, args: MarkAllTodosAsDoneInput, _tool_response: Any = None
    ) -> str:
        return "Mark all to-do items as done"
