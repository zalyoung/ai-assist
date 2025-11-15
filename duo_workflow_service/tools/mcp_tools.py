import json
from functools import partialmethod
from typing import Any

import structlog
from langchain.tools import BaseTool

from contract import contract_pb2
from duo_workflow_service.executor.action import _execute_action
from lib.internal_events.context import current_event_context

# • Call Path
#   - DuoWorkflowService.ExecuteWorkflow copies
#     any MCP tools that GitLab Rails attached
#     to the gRPC StartWorkflowRequest and passes
#     them into the workflow when it instantiates
#     it (duo_workflow_service/server.py:301-359).
#   - AbstractWorkflow.__init__ turns
#     those protobuf tool descriptions into
#     runnable LangChain tool classes via
#     convert_mcp_tools_to_langchain_tool_classes
#     so they can be registered just like built-
#     in tools (duo_workflow_service/workflows/
#     abstract_workflow.py:100-144).
#   - During tool registration the MCP classes
#     are slotted into the synthetic run_mcp_tools
#     privilege so agents can pick them up, but
#     they still receive the standard ToolMetadata
#     (outbox, GitLab HTTP client, etc.) like
#     every other tool (duo_workflow_service/
#     components/tools_registry.py:109-233).
#
#   How Semantic Code Search Executes
#
#   - The implementation of an MCP tool is
#     the McpTool class: when the agent calls
#     semantic_code_search it simply builds a
#     contract_pb2.Action with the runMCPTool
#     payload and hands it to _execute_action
#     (duo_workflow_service/tools/mcp_tools.py:13-
#     88).
#   - _execute_action never performs HTTP itself;
#     it enqueues the action on the workflow
#     outbox, waits for the external executor to
#     respond, and only unmarshals the plaintext
#     body before returning (duo_workflow_service/
#     executor/action.py:16-80).
#   - The gRPC server’s send_events loop streams
#     those queued actions (including runMCPTool)
#     to the connected Duo Workflow Executor
#     client (duo_workflow_service/server.py:364-
#     415). That executor is the component that
#     actually makes the HTTP call to the GitLab
#     Rails MCP Tools API (e.g., to trigger
#     semantic_code_search) and then pushes the
#     response back over the stream.
#
#   Answer to Your Question
#
#   - There is no place in this repository where
#     semantic_code_search (or any MCP tool)
#     directly issues a Rails REST call; the
#     workflow service only packages the request
#     and relays it over gRPC. The Rails API
#     invocation happens inside the Duo Workflow
#     Executor (Go service) that consumes the
#     runMCPTool action, not inside Duo Workflow
#     Service itself.
#   - Direct GitLab Rails calls only exist
#     for “classic” tools that inherit from
#     DuoBaseTool and use GitlabHttpClient;
#     MCP tools intentionally bypass that and
#     rely on the executor so Rails stays in
#     charge of defining and serving the tool
#     implementations.



class McpTool(BaseTool):
    """A tool that executes MCP (Model Control Protocol) operations asynchronously."""

    def _run(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("This tool can only be run asynchronously")

    async def _arun(self, **arguments):
        metadata = self.metadata or {}
        log = structlog.stdlib.get_logger("workflow")

        # Get event context for enhanced logging
        event_context = current_event_context.get()

        # Build logging context with tool name and event context
        log_context = {
            "tool_name": self.name,
            "mcp_tool_args_count": len(arguments),
        }

        # Add event context fields (safe attribute access pattern from MR 3364)
        if event_context is not None:
            log_context.update(
                {
                    "instance_id": (
                        str(event_context.instance_id)
                        if event_context.instance_id
                        else "None"
                    ),
                    "host_name": (
                        str(event_context.host_name)
                        if event_context.host_name
                        else "None"
                    ),
                    "realm": (
                        str(event_context.realm) if event_context.realm else "None"
                    ),
                    "is_gitlab_team_member": (
                        str(event_context.is_gitlab_team_member)
                        if event_context.is_gitlab_team_member
                        else "None"
                    ),
                    "global_user_id": (
                        str(event_context.global_user_id)
                        if event_context.global_user_id
                        else "None"
                    ),
                    "correlation_id": (
                        str(event_context.correlation_id)
                        if event_context.correlation_id
                        else "None"
                    ),
                }
            )

        log.info(
            "Executing MCP tool",
            extra=log_context,
        )

        response = await _execute_action(
            metadata,
            contract_pb2.Action(
                runMCPTool=contract_pb2.RunMCPTool(
                    name=self.name, args=json.dumps(arguments)
                )
            ),
        )
        log.info(
            "tgao h1 calling semantic code search 101 MCP tool response",
            tool_name=self.name,
            response_preview=str(response)[:1024],
        )
        return response

    def format_display_message(self, arguments, _tool_response: Any = None) -> str:
        return f"Run MCP tool {self.name}: {arguments}"


def convert_mcp_tools_to_langchain_tool_classes(
    mcp_tools: list[contract_pb2.McpTool],
) -> list[type[BaseTool]]:
    """Converts a list of MCP tools into LangChain tool classes.

    This function dynamically creates tool classes that inherit from McpTool
    for each MCP tool in the provided list. Each generated class is configured
    with the name, description, and input schema of the corresponding MCP tool.

    Args:
        mcp_tools: A list of MCP tools defined using the contract_pb2.McpTool protocol buffer.

    Returns:
        A list of dynamically created tool classes that inherit from BaseTool.
    """

    result: list[type[BaseTool]] = []

    for tool in mcp_tools:
        try:
            args_schema = json.loads(tool.inputSchema)
        except json.JSONDecodeError:
            args_schema = {}

        tool_cls = type(
            f"McpTool_{tool.name}",
            (McpTool,),
            {
                "__init__": partialmethod(
                    McpTool.__init__,
                    name=tool.name,
                    description=tool.description,
                    args_schema=args_schema,
                )
            },
        )
        setattr(tool_cls, "name", tool.name)

        result.append(tool_cls)

    return result
