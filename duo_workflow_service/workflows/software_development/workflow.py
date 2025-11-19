# pylint: disable=unknown-option-value,direct-environment-variable-reference
import os
from datetime import datetime, timezone
from enum import StrEnum
from functools import partial
from typing import Annotated, List

# pylint disables are going to be fixed via
# https://gitlab.com/gitlab-org/duo-workflow/duo-workflow-service/-/issues/78
from langchain_core.messages import (  # pylint: disable=no-langgraph-langchain-imports
    AIMessage,
    BaseMessage,
    HumanMessage,
)
from langgraph.checkpoint.memory import (  # pylint: disable=no-langgraph-langchain-imports
    BaseCheckpointSaver,
)
from langgraph.graph import (  # pylint: disable=no-langgraph-langchain-imports
    END,
    StateGraph,
)

from duo_workflow_service.agents import (
    HandoverAgent,
    PlanSupervisorAgent,
    PlanTerminatorAgent,
    ToolsExecutor,
)
from duo_workflow_service.agents.agent import build_agent
from duo_workflow_service.agents.chat_agent import ChatAgent
from duo_workflow_service.agents.chat_agent_factory import create_agent
from duo_workflow_service.components import (
    PlanApprovalComponent,
    ToolsApprovalComponent,
    ToolsRegistry,
)
from duo_workflow_service.components.executor.component import ExecutorComponent
from duo_workflow_service.components.planner.component import PlannerComponent
from duo_workflow_service.entities import (
    MessageTypeEnum,
    Plan,
    ToolStatus,
    UiChatLog,
    WorkflowState,
    WorkflowStatusEnum,
)
from duo_workflow_service.entities.agent_user_environment import (
    process_agent_user_environment,
)
from duo_workflow_service.tools.handover import HandoverTool
from duo_workflow_service.tracking.errors import log_exception
from duo_workflow_service.workflows.abstract_workflow import AbstractWorkflow

# Constants
QUEUE_MAX_SIZE = 1
MAX_TOKENS_TO_SAMPLE = 16384
RECURSION_LIMIT = 300
DEBUG = os.getenv("DEBUG")
MAX_MESSAGES_TO_DISPLAY = 5
MAX_MESSAGE_LENGTH = 200

# Unified tool list for simplified single-agent workflow
SOFTWARE_DEVELOPMENT_TOOLS = [
    # Read-only tools
    "get_previous_session_context",
    "get_job_logs",
    "get_merge_request",
    "get_pipeline_errors",
    "get_project",
    "list_all_merge_request_notes",
    "list_merge_request_diffs",
    "gitlab_issue_search",
    "gitlab_blob_search",
    "gitlab_merge_request_search",
    "read_file",
    "read_files",
    "get_repository_file",
    "list_dir",
    "find_files",
    "grep",
    "get_commit",
    "list_commits",
    "get_commit_comments",
    "get_commit_diff",
    "list_issues",
    "get_issue",
    "list_issue_notes",
    "get_issue_note",
    "get_epic",
    "list_epics",
    "list_epic_notes",
    "get_work_item",
    "list_work_items",
    "get_work_item_notes",
    "get_vulnerability_details",
    # Mutation tools
    "create_file_with_contents",
    "edit_file",
    "mkdir",
    "create_issue",
    "update_issue",
    "create_issue_note",
    "create_merge_request",
    "create_merge_request_note",
    "create_epic",
    "update_epic",
    "create_work_item",
    "create_work_item_note",
    "dismiss_vulnerability",
    "confirm_vulnerability",
    "update_vulnerability_severity",
    "revert_to_detected_vulnerability",
    "post_duo_code_review",
    # Command and Git tools
    "run_command",
    "run_git_command",
    # Plan management tools
    "get_plan",
    "add_new_task",
    "remove_task",
    "update_task_description",
    "set_task_status",
    "create_plan",
    "handover_tool",
]

# Keep old tool lists for reference (not used in simplified workflow)
EXECUTOR_TOOLS = [
    "create_issue",
    "list_issues",
    "get_issue",
    "update_issue",
    "dismiss_vulnerability",
    "confirm_vulnerability",
    "create_issue_note",
    "get_vulnerability_details",
    "create_merge_request_note",
    "list_issue_notes",
    "get_issue_note",
    "create_merge_request",
    "get_job_logs",
    "get_merge_request",
    "get_pipeline_errors",
    "get_project",
    "list_all_merge_request_notes",
    "list_merge_request_diffs",
    "gitlab_issue_search",
    "gitlab_blob_search",
    "gitlab_merge_request_search",
    "run_command",
    "read_file",
    "read_files",
    "update_vulnerability_severity",
    "revert_to_detected_vulnerability",
    "create_file_with_contents",
    "edit_file",
    "find_files",
    "grep",
    "mkdir",
    "add_new_task",
    "remove_task",
    "update_task_description",
    "get_plan",
    "set_task_status",
    "handover_tool",
    "get_epic",
    "list_epics",
    "create_epic",
    "update_epic",
    "get_repository_file",
    "list_dir",
    "list_epic_notes",
    "get_commit",
    "list_commits",
    "get_commit_comments",
    "get_commit_diff",
    "get_work_item",
    "list_work_items",
    "get_work_item_notes",
    "create_work_item",
    "create_work_item_note",
    "post_duo_code_review",
]

CONTEXT_BUILDER_TOOLS = [
    "get_previous_session_context",
    "list_issues",
    "get_issue",
    "list_issue_notes",
    "get_issue_note",
    "get_job_logs",
    "get_merge_request",
    "get_project",
    "get_pipeline_errors",
    "list_all_merge_request_notes",
    "list_merge_request_diffs",
    "gitlab_issue_search",
    "gitlab_blob_search",
    "gitlab_merge_request_search",
    "read_file",
    "read_files",
    "find_files",
    "list_dir",
    "grep",
    "handover_tool",
    "get_epic",
    "list_epics",
    "get_repository_file",
    "list_epic_notes",
    "get_commit",
    "list_commits",
    "get_commit_comments",
    "get_commit_diff",
    "get_work_item",
    "list_work_items",
    "get_work_item_notes",
    "create_work_item",
]

PLANNER_TOOLS = [
    "get_previous_session_context",
    "get_plan",
    "add_new_task",
    "remove_task",
    "update_task_description",
    "handover_tool",
    "create_plan",
]


class Routes(StrEnum):
    TOOL_USE = "tool_use"
    STOP = "stop"




class Workflow(AbstractWorkflow):
    _agent: ChatAgent

    async def _agent_wrapper(self, state: WorkflowState) -> dict:
        """Wrapper around agent to prevent INPUT_REQUIRED status for auto-completing workflows."""
        result = await self._agent.run(state)

        # ChatAgent sets INPUT_REQUIRED for text responses, but this workflow should auto-complete
        # Keep status as EXECUTION instead so the complete node can transition EXECUTION -> COMPLETED
        if result.get("status") == WorkflowStatusEnum.INPUT_REQUIRED:
            result["status"] = WorkflowStatusEnum.EXECUTION

        return result

    def _are_tools_called(self, state: WorkflowState) -> Routes:
        if state["status"] in [WorkflowStatusEnum.CANCELLED, WorkflowStatusEnum.ERROR]:
            return Routes.STOP

        if state["status"] == WorkflowStatusEnum.TOOL_CALL_APPROVAL_REQUIRED:
            return Routes.STOP

        history: List[BaseMessage] = state["conversation_history"][self._agent.name]
        last_message = history[-1]
        if isinstance(last_message, AIMessage) and len(last_message.tool_calls) > 0:
            return Routes.TOOL_USE

        return Routes.STOP

    async def _handle_workflow_failure(
        self, error: BaseException, compiled_graph, graph_config
    ):
        log_exception(
            error, extra={"workflow_id": self._workflow_id, "source": __name__}
        )

    def _compile(
        self,
        goal: str,
        tools_registry: ToolsRegistry,
        checkpointer: BaseCheckpointSaver,
    ):
        self.log.info(
            "SoftwareDevelopmentWorkflow._compile: Starting simplified single-agent compilation",
            workflow_id=self._workflow_id,
        )

        self._goal = goal
        graph = StateGraph(WorkflowState)

        # Create unified toolset
        agents_toolset = tools_registry.toolset(SOFTWARE_DEVELOPMENT_TOOLS)

        # Create single agent using chat agent factory
        self._agent: ChatAgent = create_agent(
            user=self._user,
            tools_registry=tools_registry,
            internal_event_category=__name__,
            tools=agents_toolset,
            prompt_registry=self._prompt_registry,
            workflow_id=self._workflow_id,
            workflow_type=self._workflow_type,
            system_template_override=None,
        )

        # Create tools executor
        tools_runner = ToolsExecutor(
            tools_agent_name=self._agent.name,
            toolset=agents_toolset,
            workflow_id=self._workflow_id,
            workflow_type=self._workflow_type,
        ).run

        # Create completion handler to set status before END
        complete_handler = HandoverAgent(
            new_status=WorkflowStatusEnum.COMPLETED,
            handover_from=self._agent.name,
        )

        # Add nodes (use wrapper to prevent INPUT_REQUIRED status)
        graph.add_node("agent", self._agent_wrapper)
        graph.add_node("run_tools", tools_runner)
        graph.add_node("complete", complete_handler.run)

        # Set entry point
        graph.set_entry_point("agent")

        # Add edges
        graph.add_conditional_edges(
            "agent",
            self._are_tools_called,
            {
                Routes.TOOL_USE: "run_tools",
                Routes.STOP: "complete",
            },
        )
        graph.add_edge("run_tools", "agent")
        graph.add_edge("complete", END)

        return graph.compile(checkpointer=checkpointer)

    def get_workflow_state(self, goal: str) -> WorkflowState:
        initial_ui_chat_log = UiChatLog(
            message_sub_type=None,
            message_type=MessageTypeEnum.USER,
            content=goal,
            timestamp=datetime.now(timezone.utc).isoformat(),
            status=ToolStatus.SUCCESS,
            correlation_id=None,
            tool_info=None,
            additional_context=self._additional_context,
        )

        # Pre-populate conversation history with the goal
        conversation_history: List[BaseMessage] = []
        conversation_history.append(
            HumanMessage(
                content=goal,
                additional_kwargs={"additional_context": self._additional_context},
            ),
        )

        return WorkflowState(
            plan=Plan(steps=[]),
            status=WorkflowStatusEnum.NOT_STARTED,
            conversation_history={self._agent.name: conversation_history},
            last_human_input=None,
            handover=[],
            ui_chat_log=[initial_ui_chat_log],
            project=self._project,
            goal=goal,
            additional_context=self._additional_context,
        )

