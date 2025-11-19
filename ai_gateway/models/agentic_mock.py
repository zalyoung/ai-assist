"""Agentic mock model that allows responses to be specified in the request. The model will extract responses and tool
calls from tags, enabling multi-node graph execution.

Usage examples:
    Basic response:
    "Summarize https://gitlab.com/example-issue. <response>Here is the summary: The issue discusses...</response>"

    Multi-node workflow with tool calls (must be an array):
    "Analyze the issue.
    <response>
        I need to search for more info then I'll provide analysis.
        <tool_calls>[{"name": "search", "args": {"query": "issue details"}}]</tool_calls>
    </response>"

    Sequential responses for multiple agent calls:
    "Do complex task.
    <responses>
        <response>I'll start by gathering information. <tool_calls>[{"name": "get_info"}]</tool_calls></response>
        <response>Based on the info, here's my analysis...</response>
    </responses>"

    Response with latency simulation:
    "<response latency_ms='500'>This response will be delayed by 500ms</response>"

    Response with streaming simulation:
    "<response stream='true' chunk_delay_ms='50'>This response will be streamed token by token</response>"

    Response from file (for long responses):
    "Analyze this code. <response file='tests/fixtures/long_response.txt' stream='true' chunk_delay_ms='50' />"

    File-based response with tool calls:
    File content can include <tool_calls> tags just like inline responses:
    # performance_tests/stress_tests/fixtures/list_repo_tree_tool_call.txt
    I'll list the repository tree.
    <tool_calls>[{"name": "list_repository_tree", "args": {"project_id": "123", "recursive": true}}]</tool_calls>

    Template variable substitution (Jinja2):
    Define variables using {% set %} statements, then use {{ variable }} placeholders in responses.

    Example goal:
    {% set projectId = 1000001 %}
    {% set namespace = "my-namespace" %}

    Test the project.
    <response file='fixtures/list_repo_tree_tool_call.txt' />

    Example file content (fixtures/list_repo_tree_tool_call.txt):
    <tool_calls>[{"name": "list_repository_tree", "args": {"project_id": {{ projectId }}, "recursive": true}}]</tool_calls>

    The {{ projectId }} will be replaced with 1000001 when the file is loaded.
"""

import asyncio
import json
import re
import structlog
import time
import uuid
import xml.etree.ElementTree as ET

from pathlib import Path
from typing import Any, AsyncIterator, Iterator, NamedTuple, Optional
from jinja2 import Environment
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage
from langchain_core.messages.tool import ToolCall
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

log = structlog.stdlib.get_logger("agentic_mock")

# Workflow-scoped response handlers to ensure agents in the same workflow share responses
# while keeping different concurrent workflows isolated
_workflow_response_handlers: dict[str, 'ResponseHandler'] = {}

class Response(NamedTuple):
    content: str
    tool_calls: list[ToolCall]
    latency_ms: int
    stream: bool
    chunk_delay_ms: int


class ResponseHandler:
    """Handles parsing and state management for scripted responses."""

    # Class-level cache for file contents to ensure each file is only loaded once
    _file_cache: dict[str, str] = {}

    def __init__(self, messages: list[BaseMessage]):
        # Extract mock execution ID from previous AI messages if it exists
        # This allows all agents in the same workflow to share the same ResponseHandler
        self.mock_execution_id = self._extract_mock_execution_id_from_messages(messages)

        self.content = self._get_user_input(messages)
        log.info("Extracted goal content",
                content_length=len(self.content) if self.content else 0,
                has_goal_tags="<goal>" in (self.content or ""),
                goal_preview=self.content[:200] if self.content else None,
                goal_hash=hash(self.content) if self.content else None,
                mock_execution_id=self.mock_execution_id)
        self.template_vars = self._extract_template_variables()
        self.jinja_env = self._create_jinja_environment()
        self.responses: list[Response] = (
            self._parse_all_responses() if self.content else []
        )
        log.info("ResponseHandler initialized", total_responses=len(self.responses), mock_execution_id=self.mock_execution_id)
        self.current_index = 0

    def _extract_mock_execution_id_from_messages(self, messages: list[BaseMessage]) -> str:
        """Extract mock execution ID from previous messages, or generate a new one.

        The mock execution ID is injected in two places:
        1. As an HTML comment in AI/Human message content: <!-- mock_execution_id: <uuid> -->
        2. In handover tool call arguments: {"mock_execution_id": "<uuid>", ...}

        When subsequent agents receive the messages, they can extract this ID to ensure
        all agents in the same workflow share the same ResponseHandler.

        Returns:
            The mock execution ID (either extracted from previous message or newly generated)
        """
        # Search through messages in reverse order to find the most recent message with an ID
        pattern = r'<!-- mock_execution_id: ([a-f0-9\-]+) -->'

        for message in reversed(messages):
            if isinstance(message, AIMessage):
                # First, check tool calls for handover_tool with mock_execution_id
                if hasattr(message, 'tool_calls') and message.tool_calls:
                    for tool_call in message.tool_calls:
                        if tool_call.get("name") == "handover_tool":
                            args = tool_call.get("args", {})
                            if "mock_execution_id" in args:
                                existing_id = args["mock_execution_id"]
                                log.debug("Found existing mock_execution_id in handover tool call", mock_execution_id=existing_id)
                                return existing_id

            # Check content for HTML comment (works for both AIMessage and HumanMessage)
            # HumanMessages may contain the HTML comment after handover summaries are converted
            if isinstance(message, (AIMessage, HumanMessage)):
                content = message.content
                if isinstance(content, str):
                    match = re.search(pattern, content)
                    if match:
                        existing_id = match.group(1)
                        message_type = "AI" if isinstance(message, AIMessage) else "Human"
                        log.debug(f"Found existing mock_execution_id in {message_type} message content", mock_execution_id=existing_id)
                        return existing_id

        # No ID found in any message, generate a new one
        new_id = str(uuid.uuid4())
        log.debug("No existing mock_execution_id found, generated new one", mock_execution_id=new_id)
        return new_id

    def _is_supervisor_prompt(self, messages: list[BaseMessage]) -> bool:
        """Check if the last message is a supervisor prompt that should be ignored."""
        if not messages:
            return False

        last_message = messages[-1]
        if not isinstance(last_message, HumanMessage):
            return False

        content = last_message.content
        if isinstance(content, str):
            # Supervisor prompts contain "What is the next task"
            return "What is the next task" in content

        return False

    def _get_user_input(self, messages: list[BaseMessage]) -> Optional[str]:
        if not messages:
            log.debug("No messages provided")
            return None

        user_message = next(
            (msg for msg in messages if isinstance(msg, HumanMessage)), None
        )

        if not user_message or not user_message.content:
            log.debug("No user message found or empty content")
            return None

        content = user_message.text()

        # Strip everything before and including </additional_context> if found
        # Use rfind to get the LAST occurrence in case there are multiple blocks
        if "</additional_context>" in content:
            context_end = content.rfind("</additional_context>") + len("</additional_context>")
            content = content[context_end:].strip()
            log.debug("Stripped additional_context prefix", remaining_length=len(content))

        log.debug("Found user message", content_preview=content[:200] if len(content) > 200 else content)

        # After handover, the message may contain a summary followed by the original goal.
        # Extract only the portion starting from <goal> or the original content with <response> tags.
        # This prevents parsing errors when the message contains AI responses or formatting.
        if "<goal>" in content and "</goal>" in content:
            # Extract content between <goal> tags
            goal_start = content.find("<goal>") + len("<goal>")
            goal_end = content.find("</goal>")
            extracted = content[goal_start:goal_end].strip()
            log.debug("Extracted content from <goal> tags", extracted_length=len(extracted))
            return extracted

        log.debug("No <goal> tags found, using full content")
        return content

    def _parse_all_responses(self) -> list[Response]:
        """Parse all defined responses from the user input content return as a list."""

        assert self.content is not None

        if "<response" not in self.content:
            return [Response("mock response (no response tag specified)", [], 0, False, 0)]

        log.debug("Parsing responses from user input", content_length=len(self.content))

        parsed_responses = []

        # Wrap content in a root element to ensure valid XML
        wrapped_xml = f"<root>{self.content}</root>"

        try:
            root = ET.fromstring(wrapped_xml)
            response_elements = root.findall(".//response")

            log.debug("Found response elements", count=len(response_elements))

            for idx, response_element in enumerate(response_elements):
                attributes = response_element.attrib

                file_path = attributes.get("file")
                if file_path:
                    response_text = self._load_response_from_file(file_path)
                    clean_content, tool_calls = self._extract_tools_from_response_text(response_text)
                    response_source = "file"
                else:
                    clean_content, tool_calls = self._extract_tools_from_element(response_element)
                    response_source = "inline"

                latency_ms = self._parse_int_attribute(attributes, "latency_ms", 0)
                stream = self._parse_bool_attribute(attributes, "stream", False)
                chunk_delay_ms = self._parse_int_attribute(attributes, "chunk_delay_ms", 0)

                log.debug(
                    "Parsed response",
                    index=idx,
                    response_source=response_source,
                    content_length=len(clean_content),
                    tool_calls_count=len(tool_calls),
                    latency_ms=latency_ms,
                    stream=stream,
                    chunk_delay_ms=chunk_delay_ms,
                )

                parsed_responses.append(Response(clean_content, tool_calls, latency_ms, stream, chunk_delay_ms))

        except ET.ParseError as e:
            log.error("Failed to parse responses as XML", error=str(e))
            log.debug("Content: ", content=self.content)
            return [Response("mock response (invalid xml)", [], 0, False, 0)]

        if not parsed_responses:
            log.debug("No response tags found, using default response")

        return (
            parsed_responses
            if parsed_responses
            else [Response("mock response (no response tag specified)", [], 0, False, 0)]
        )

    def _extract_template_variables(self) -> dict[str, Any]:
        """Extract template variables from {% set %} statements by rendering the template
        and capturing the context.

        Supports Jinja2 set statements like:
        {% set projectId = 1000001 %}
        {% set namespace = "my-namespace" %}

        Returns a dictionary mapping variable names to their values.
        """
        template_vars: dict[str, Any] = {}

        if not self.content:
            return template_vars

        try:
            env = Environment()
            template = env.from_string(self.content)

            # Render the template as a module to capture all variables set via {% set %}
            # The module's __dict__ contains all variables defined in the template
            module = template.make_module()

            # Extract variables from the module's namespace
            # Filter out internal Jinja variables (those starting with '_')
            template_vars = {
                key: value
                for key, value in module.__dict__.items()
                if not key.startswith('_')
            }

            log.debug("Extracted template variables", template_vars=template_vars)

        except Exception as e:
            log.warning("Failed to extract template variables", error=str(e))

        return template_vars

    def _create_jinja_environment(self) -> Environment:
        """Create a Jinja2 environment for template rendering."""
        env = Environment(
            autoescape=False,  # Don't escape content since we're dealing with JSON/code
            trim_blocks=True,
            lstrip_blocks=True,
        )
        return env

    def _parse_tool_calls_json(self, tool_json_text: str, tool_calls: list[ToolCall]) -> None:
        """Parse and validate tool calls JSON, appending valid tool calls to the list.

        Args:
            tool_json_text: JSON string containing tool call definitions
            tool_calls: List to append parsed tool calls to

        Raises:
            ValueError: If JSON is invalid or tool calls don't match expected structure
        """
        try:
            tools_json = json.loads(tool_json_text.strip())
            if not isinstance(tools_json, list):
                raise ValueError(
                    f"Tool calls must be an array, got {type(tools_json).__name__}: {tool_json_text.strip()}"
                )

            for tool in tools_json:
                if not isinstance(tool, dict):
                    raise ValueError(
                        f"Each tool call must be an object, got {type(tool).__name__}: {tool}"
                    )
                if "name" not in tool:
                    raise ValueError(
                        f"Tool call missing required 'name' field: {tool}"
                    )

                tool_call: ToolCall = {
                    "name": tool["name"],
                    "args": tool.get("args", {}),
                    "id": f"call_{len(tool_calls) + 1}",
                    "type": "tool_call",
                }
                tool_calls.append(tool_call)
                log.debug("Parsed tool call", tool_name=tool["name"], tool_id=tool_call["id"])

        except json.JSONDecodeError as e:
            log.error("Invalid JSON in tool_calls", tool_json=tool_json_text.strip(), error=str(e))
            raise ValueError(
                f"Invalid JSON in tool_calls: {tool_json_text.strip()}"
            ) from e

    def _extract_tools_from_response_text(
        self, response_text: str
    ) -> tuple[str, list[ToolCall]]:
        """Extract tool calls from response text.

        For file-based responses, we need to handle the content carefully since it may
        contain XML special characters (< > &) that would break XML parsing.
        """
        if "<tool_calls>" not in response_text:
            return response_text.strip(), []

        tool_calls: list[ToolCall] = []
        clean_parts = []
        remaining_text = response_text

        while "<tool_calls>" in remaining_text:
            start_idx = remaining_text.find("<tool_calls>")
            end_idx = remaining_text.find("</tool_calls>")

            if end_idx == -1:
                log.warning("Found <tool_calls> opening tag without closing tag")
                clean_parts.append(remaining_text)
                break

            # Extract the part before the tool_calls tag
            clean_parts.append(remaining_text[:start_idx])

            # Extract and parse the JSON content between the tags
            tool_json_text = remaining_text[start_idx + len("<tool_calls>"):end_idx]
            self._parse_tool_calls_json(tool_json_text, tool_calls)

            # Continue with the remaining text after the closing tag
            remaining_text = remaining_text[end_idx + len("</tool_calls>"):]

        clean_parts.append(remaining_text)

        clean_response = "".join(clean_parts).strip()

        log.debug("Tool extraction complete", total_tool_calls=len(tool_calls), clean_content_length=len(clean_response))

        return clean_response, tool_calls

    def _extract_tools_from_element(
        self, element: ET.Element
    ) -> tuple[str, list[ToolCall]]:
        """Extract tool calls from an XML element and return clean text content.

        Args:
            element: The XML element to process

        Returns:
            Tuple of (clean_text_content, list_of_tool_calls)
        """
        tool_calls: list[ToolCall] = []
        tool_call_elements = element.findall(".//tool_calls")

        log.debug("Extracting tool calls from response", tool_tags_found=len(tool_call_elements))

        for tool_element in tool_call_elements:
            tool_json_text = tool_element.text or ""
            self._parse_tool_calls_json(tool_json_text, tool_calls)

        # Remove tool_calls elements from the XML tree while preserving tail text
        # The tail text comes after the closing tag and should be preserved in the output
        for tool_element in tool_call_elements:
            for parent in element.iter():
                if tool_element in parent:
                    tail_text = tool_element.tail or ""

                    if tail_text:
                        element_index = list(parent).index(tool_element)

                        if element_index > 0:
                            # If there's a previous sibling, append tail to its tail
                            previous_sibling = list(parent)[element_index - 1]
                            previous_sibling.tail = (previous_sibling.tail or "") + tail_text
                        else:
                            # If it's the first child, append to parent's text
                            parent.text = (parent.text or "") + tail_text

                    parent.remove(tool_element)
                    break

        clean_response = self._extract_text_from_element(element).strip()

        log.debug("Tool extraction complete", total_tool_calls=len(tool_calls), clean_content_length=len(clean_response))

        return clean_response, tool_calls

    def _extract_text_from_element(self, element: ET.Element) -> str:
        """Recursively extract text content from an XML element and its children."""
        text_parts = []

        if element.text:
            text_parts.append(element.text)

        for child in element:
            text_parts.append(self._extract_text_from_element(child))
            if child.tail:
                text_parts.append(child.tail)

        return "".join(text_parts)

    def _parse_int_attribute(self, attributes: dict[str, str], key: str, default: int) -> int:
        """Parse an integer attribute value with a default."""
        value = attributes.get(key)
        if value is None:
            return default

        try:
            return int(value)
        except ValueError:
            log.warning("Invalid integer attribute value", key=key, value=value)
            return default

    def _parse_bool_attribute(self, attributes: dict[str, str], key: str, default: bool) -> bool:
        """Parse a boolean attribute value with a default."""
        value = attributes.get(key)
        if value is None:
            return default

        return value.lower() == "true"

    def _load_response_from_file(self, file_path: str) -> str:
        """Load response content from a file. Files are cached to ensure each is only loaded once."""
        if file_path in self._file_cache:
            log.debug("Loading response from cache", file_path=file_path)
            content = self._file_cache[file_path]
        else:
            path = Path(file_path)
            if not path.exists():
                log.error("Response file not found", file_path=file_path)
                raise FileNotFoundError(f"Response file not found: {file_path}")

            content = path.read_text(encoding='utf-8')
            self._file_cache[file_path] = content
            log.debug("Loaded and cached response file", file_path=file_path, content_length=len(content))

        content = self._render_template(content)
        return content

    def _render_template(self, content: str) -> str:
        """Render content as a Jinja2 template with template_vars as context.

        Supports:
        - {{ projectId }} - replaced with projectId from context
        - {{ namespace }} - replaced with namespace from context
        - Any other variables in template_vars
        """
        if not self.template_vars:
            return content

        try:
            template = self.jinja_env.from_string(content)
            result = template.render(**self.template_vars)
            log.debug("Rendered template", vars_used=list(self.template_vars.keys()))
            return result
        except Exception as e:
            log.error("Failed to render template", error=str(e), content_preview=content[:100])
            return content

    def get_next_response(self) -> Response:
        """Get the next response in sequence, returning empty response when exhausted."""
        if not self.content:
            log.debug("No content available, returning default response")
            return Response(
                "mock response (no response tag specified)",
                [],
                0,
                False,
                0,
            )

        if self.current_index >= len(self.responses):
            log.debug("All scripted responses exhausted", current_index=self.current_index, total_responses=len(self.responses))
            # Return a response without tool calls to signal the workflow should end
            return Response("All scripted tasks completed.", [], 0, False, 0)

        response = self.responses[self.current_index]
        log.debug(
            "Returning next response",
            current_index=self.current_index,
            total_responses=len(self.responses),
            content_length=len(response.content),
            tool_calls_count=len(response.tool_calls),
        )

        self.current_index += 1
        return response


class AgenticFakeModel(BaseChatModel):
    """Mock model for agentic workflows that extracts responses and tool calls from tags in the input.

    Supports:
    - Basic responses: <response>text</response>
    - Tool calls for multi-node execution: <tool_calls>[{"name": "tool", "args": {}}]</tool_calls>
    - Sequential responses: multiple <response> tags in order
    """

    # Disable LangChain caching for this model to ensure fresh responses every time
    cache: bool = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    @property
    def _is_agentic_mock_model(self) -> bool:
        return True

    @property
    def _llm_type(self) -> str:
        return "agentic-fake-provider"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"model": "agentic-fake-model"}

    def _inject_mock_execution_id_into_tool_calls(
        self, tool_calls: list[ToolCall], mock_execution_id: str
    ) -> list[ToolCall]:
        """Inject mock_execution_id into handover tool calls to ensure it persists across agents.

        The mock_execution_id is injected in two ways:
        1. As a separate argument in the tool call args (for direct access)
        2. As an HTML comment in the summary text (so it survives HandoverAgent extraction)

        Args:
            tool_calls: List of tool calls from the response
            mock_execution_id: The mock execution ID to inject

        Returns:
            List of tool calls with mock_execution_id injected into handover_tool calls
        """
        if not tool_calls:
            return []

        tool_calls_with_id = []
        for tool_call in tool_calls:
            if tool_call["name"] == "handover_tool":
                # Inject mock_execution_id into handover tool arguments
                modified_args = dict(tool_call["args"])
                modified_args["mock_execution_id"] = mock_execution_id

                # Also inject into the summary as HTML comment so it survives HandoverAgent extraction
                # HandoverAgent only extracts the summary field, losing other args
                if "summary" in modified_args:
                    summary = modified_args["summary"]
                    # Prepend the HTML comment to the summary
                    modified_args["summary"] = f"<!-- mock_execution_id: {mock_execution_id} -->\n{summary}"
                    log.debug("Injected mock_execution_id into handover summary", mock_execution_id=mock_execution_id)

                modified_tool_call = dict(tool_call)
                modified_tool_call["args"] = modified_args
                tool_calls_with_id.append(modified_tool_call)
                log.debug("Injected mock_execution_id into handover tool call", mock_execution_id=mock_execution_id)
            else:
                tool_calls_with_id.append(tool_call)

        return tool_calls_with_id

    async def _generate_with_latency(self, messages: list[BaseMessage], **kwargs: Any) -> ChatResult:
        global _workflow_response_handlers

        # Extract mock_execution_id from AI messages
        # This ID is injected into handover tool calls to persist across agents
        temp_handler = ResponseHandler(messages)
        workflow_key = temp_handler.mock_execution_id
        log.debug("Using mock_execution_id as workflow_key", workflow_key=workflow_key)

        # Use workflow-scoped handler so all agent instances in the same workflow share responses
        # while keeping different concurrent workflows isolated
        if workflow_key not in _workflow_response_handlers:
            log.info("Creating NEW ResponseHandler", workflow_key=workflow_key, total_handlers=len(_workflow_response_handlers))
            _workflow_response_handlers[workflow_key] = temp_handler
        else:
            log.info("REUSING existing ResponseHandler", workflow_key=workflow_key,
                    current_index=_workflow_response_handlers[workflow_key].current_index,
                    total_responses=len(_workflow_response_handlers[workflow_key].responses))

        handler = _workflow_response_handlers[workflow_key]

        # Supervisor prompts should not consume responses - they're just asking the agent to continue
        # We should never hit the supervisor if all responses have tool calls, but if we do,
        # we need to provide a response that will make progress
        is_supervisor = handler._is_supervisor_prompt(messages)

        if is_supervisor:
            log.warning("Supervisor prompt detected - this indicates a response without tool calls was returned",
                       current_index=handler.current_index,
                       total_responses=len(handler.responses))

        response = handler.get_next_response()

        # Cleanup handler when all responses are exhausted to prevent memory leaks in long-running load tests
        if handler.current_index >= len(handler.responses):
            log.debug("Workflow completed, cleaning up handler", workflow_key=workflow_key)
            del _workflow_response_handlers[workflow_key]

        if response.latency_ms > 0:
            log.debug("Applying latency", latency_ms=response.latency_ms)
            await asyncio.sleep(response.latency_ms / 1000.0)

        # Inject mock_execution_id into handover tool calls to ensure it persists across agents
        tool_calls_with_id = self._inject_mock_execution_id_into_tool_calls(
            response.tool_calls or [], handler.mock_execution_id
        )

        ai_message = AIMessage(
            content=response.content,
            tool_calls=tool_calls_with_id,
        )

        log.debug("Generated response",
                 content_length=len(response.content),
                 tool_calls_count=len(response.tool_calls),
                 mock_execution_id=handler.mock_execution_id)

        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs,
    ) -> ChatResult:
        result = asyncio.run(self._generate_with_latency(messages, run_manager=run_manager, **kwargs))

        # Invoke callbacks for LangSmith tracing
        if run_manager:
            run_manager.on_llm_end(result)

        return result

    def bind_tools(self, *_args: Any, **_kwargs: Any) -> Any:
        return self

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        result = await self._generate_with_latency(messages, run_manager=run_manager, **kwargs)

        # Invoke callbacks for LangSmith tracing
        if run_manager:
            await run_manager.on_llm_end(result)

        return result

    def _generate_text_chunks(self, response: Response) -> Iterator[ChatGenerationChunk]:
        """Generate text content chunks for streaming."""
        words = response.content.split()
        log.debug("Streaming response", word_count=len(words), chunk_delay_ms=response.chunk_delay_ms)

        for i, word in enumerate(words):
            # Add space before word except for the first one
            chunk_text = word if i == 0 else f" {word}"
            chunk = AIMessageChunk(content=chunk_text)
            yield ChatGenerationChunk(message=chunk), chunk_text

    def _generate_tool_call_chunks(self, response: Response) -> Iterator[ChatGenerationChunk]:
        """Generate tool call chunks for streaming.

        Streams tool calls the same way real LLMs do:
        - The args are serialized to JSON and streamed as a string
        - The first chunk includes the name, subsequent chunks have name=None
        - All chunks have the same id and index
        - After merging, LangChain's init_tool_calls() parses the args JSON
        """
        log.debug("Streaming tool calls in chunks", tool_calls_count=len(response.tool_calls))

        for tool_call in response.tool_calls:
            # Serialize args to JSON string (this is what gets streamed)
            args_json = json.dumps(tool_call["args"])

            chunk_size = 100

            for i in range(0, len(args_json), chunk_size):
                args_chunk = args_json[i:i + chunk_size]

                # First chunk: send tool name and first part of args JSON
                # Subsequent chunks: send only args JSON (name=None)
                if i == 0:
                    tool_chunk = AIMessageChunk(
                        content="",
                        tool_call_chunks=[{
                            "name": tool_call["name"],
                            "args": args_chunk,
                            "id": tool_call["id"],
                            "index": 0,
                        }],
                    )
                else:
                    tool_chunk = AIMessageChunk(
                        content="",
                        tool_call_chunks=[{
                            "name": None,  # Name already sent in first chunk
                            "args": args_chunk,
                            "id": tool_call["id"],
                            "index": 0,
                        }],
                    )

                should_delay = response.chunk_delay_ms > 0 and i + chunk_size < len(args_json)
                yield ChatGenerationChunk(message=tool_chunk), should_delay

    def _get_response_for_streaming(self, messages: list[BaseMessage], **kwargs: Any) -> tuple[Response, ResponseHandler]:
        """Get or create the response handler and return the next response along with the handler."""
        global _workflow_response_handlers

        # Extract mock_execution_id from AI messages
        # This ID is injected into handover tool calls to persist across agents
        temp_handler = ResponseHandler(messages)
        workflow_key = temp_handler.mock_execution_id
        log.debug("Using mock_execution_id as workflow_key (streaming)", workflow_key=workflow_key)

        if workflow_key not in _workflow_response_handlers:
            log.info("Creating NEW ResponseHandler (streaming)", workflow_key=workflow_key, total_handlers=len(_workflow_response_handlers))
            _workflow_response_handlers[workflow_key] = temp_handler
        else:
            log.info("REUSING existing ResponseHandler (streaming)", workflow_key=workflow_key,
                    current_index=_workflow_response_handlers[workflow_key].current_index,
                    total_responses=len(_workflow_response_handlers[workflow_key].responses))

        handler = _workflow_response_handlers[workflow_key]
        return handler.get_next_response(), handler

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        """Stream the response synchronously."""
        response, handler = self._get_response_for_streaming(messages, run_manager=run_manager, **kwargs)
        log.debug("Starting stream", stream_enabled=response.stream, latency_ms=response.latency_ms)

        # Apply initial latency
        if response.latency_ms > 0:
            time.sleep(response.latency_ms / 1000.0)

        # Inject mock_execution_id into handover tool calls and response content
        tool_calls_with_id = self._inject_mock_execution_id_into_tool_calls(
            response.tool_calls or [], handler.mock_execution_id
        )

        response_with_id = Response(
            content=f"<!-- mock_execution_id: {handler.mock_execution_id} -->\n{response.content}",
            tool_calls=tool_calls_with_id,
            latency_ms=response.latency_ms,
            stream=response.stream,
            chunk_delay_ms=response.chunk_delay_ms
        )

        if response.stream:
            # Stream text content
            words = response_with_id.content.split()
            for i, (chunk_generation, chunk_text) in enumerate(self._generate_text_chunks(response_with_id)):
                if run_manager:
                    run_manager.on_llm_new_token(chunk_text)
                yield chunk_generation
                if response_with_id.chunk_delay_ms > 0 and i < len(words) - 1:
                    time.sleep(response_with_id.chunk_delay_ms / 1000.0)

            # Stream tool calls
            if response_with_id.tool_calls:
                for chunk_generation, should_delay in self._generate_tool_call_chunks(response_with_id):
                    yield chunk_generation
                    if should_delay:
                        time.sleep(response_with_id.chunk_delay_ms / 1000.0)
        else:
            # Non-streaming: yield complete response
            log.debug("Yielding complete non-streaming response")
            chunk_generation = ChatGenerationChunk(
                message=AIMessageChunk(
                    content=response_with_id.content,
                    tool_calls=response_with_id.tool_calls if response_with_id.tool_calls else [],
                )
            )
            if run_manager:
                run_manager.on_llm_new_token(response_with_id.content)
            yield chunk_generation

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        """Stream the response asynchronously."""
        response, handler = self._get_response_for_streaming(messages, run_manager=run_manager, **kwargs)
        log.debug("Starting async stream", stream_enabled=response.stream, latency_ms=response.latency_ms)

        # Apply initial latency
        if response.latency_ms > 0:
            await asyncio.sleep(response.latency_ms / 1000.0)

        # Inject mock_execution_id into handover tool calls and response content
        tool_calls_with_id = self._inject_mock_execution_id_into_tool_calls(
            response.tool_calls or [], handler.mock_execution_id
        )

        response_with_id = Response(
            content=f"<!-- mock_execution_id: {handler.mock_execution_id} -->\n{response.content}",
            tool_calls=tool_calls_with_id,
            latency_ms=response.latency_ms,
            stream=response.stream,
            chunk_delay_ms=response.chunk_delay_ms
        )

        if response.stream:
            # Stream text content
            words = response_with_id.content.split()
            for i, (chunk_generation, chunk_text) in enumerate(self._generate_text_chunks(response_with_id)):
                if run_manager:
                    await run_manager.on_llm_new_token(chunk_text)
                yield chunk_generation
                if response_with_id.chunk_delay_ms > 0 and i < len(words) - 1:
                    await asyncio.sleep(response_with_id.chunk_delay_ms / 1000.0)

            # Stream tool calls
            if response_with_id.tool_calls:
                for chunk_generation, should_delay in self._generate_tool_call_chunks(response_with_id):
                    yield chunk_generation
                    if should_delay:
                        await asyncio.sleep(response_with_id.chunk_delay_ms / 1000.0)
        else:
            # Non-streaming: yield complete response
            log.debug("Yielding complete non-streaming async response")
            chunk_generation = ChatGenerationChunk(
                message=AIMessageChunk(
                    content=response_with_id.content,
                    tool_calls=response_with_id.tool_calls if response_with_id.tool_calls else [],
                )
            )
            if run_manager:
                await run_manager.on_llm_new_token(response_with_id.content)
            yield chunk_generation
