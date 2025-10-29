import json
from textwrap import dedent
from typing import Any

import structlog
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from duo_workflow_service.token_counter.approximate_token_counter import (
    ApproximateTokenCounter,
)

logger = structlog.get_logger("tools_executor")


TOOL_RESPONSE_MAX_BYTES = 100 * 1024  # 100 KiB
TOOL_RESPONSE_TRUNCATED_SIZE = 50 * 1024  # 50 KiB

# LLM Context Limits (2025): 1 token ≈ 4 bytes
# Claude 4 (200K-1M) [Default], GPT-4o (128K), GPT-4.1 (1M), GPT-5 (400K),
# Gemini 2.5 Pro/Flash (1M), Gemini 1.5 Pro (2M), Llama 3.2 (128K),
# Llama 4 (1M), Mistral Large 2 (128K), DeepSeek V3/R1 (128K)

TOOL_SPECIFIC_LIMITS = {
    "build_review_merge_request_context": {
        # Increased limits for comprehensive MR reviews - this tool needs full context
        # (diffs, file contents, metadata) for quality code review. Legacy Duo code review
        # successfully processed similar data sizes. No other tools available in code
        # review flow for LLM to gather additional context if truncated.
        "max_bytes": 1 * 1024 * 1024,  # 1 MiB (~262K tokens)
        "truncated_size": 800 * 1024,  # 800 KiB (~200K tokens)
    }
}


token_counter = ApproximateTokenCounter("planner")


def _get_limits_for_tool(tool_name: str) -> tuple[int, int]:
    """Get the max bytes and truncated size limits for a specific tool."""
    if tool_name in TOOL_SPECIFIC_LIMITS:
        limits = TOOL_SPECIFIC_LIMITS[tool_name]
        return limits["max_bytes"], limits["truncated_size"]
    return TOOL_RESPONSE_MAX_BYTES, TOOL_RESPONSE_TRUNCATED_SIZE


def _add_truncation_instruction(
    truncated_text: str, original_token_size: int, truncated_token_size: int
) -> str:
    """Create a formatted truncation notice message."""
    percentage = (truncated_token_size / original_token_size) * 100
    return dedent(
        f"""
        <truncation_notice>
        IMPORTANT: This tool output has been truncated due to size limits.

        <truncation_details>
        - Original size: {original_token_size} tokens
        - Displayed size: {truncated_token_size} tokens
        - Percentage shown: {percentage:.1f}%
        </truncation_details>

        <truncated_tool_output>
        {truncated_text}
        </truncated_tool_output>

        <instructions>
        When generating a response based on truncated tool output, explicitly inform the user by including a note such as: "Note: This response is based on truncated tool output and may be incomplete."

        If you need information that might be in the missing portion, please try one of these actions:
        1. Refine your tool call to request a specific subset or filter the data
        2. Use alternative approaches to gather the necessary information
        </instructions>
        </truncation_notice>
        """
    )


def truncate_string(text: str, tool_name: str) -> str:
    """Truncate string if it exceeds tool-specific byte limits.

    Args:
        text: The text to potentially truncate
        tool_name: Name of the tool (used for tool-specific limits and logging)

    Returns:
        Original text if within limits, or truncated text with instructions
    """
    max_bytes, truncated_size = _get_limits_for_tool(tool_name)

    encoded = text.encode("utf-8")

    if len(encoded) <= max_bytes:
        return text

    truncated_text = encoded[:truncated_size].decode("utf-8", errors="ignore")

    # Log token size to be consistent
    original_token_size = token_counter.count_string_content(text)
    truncated_token_size = token_counter.count_string_content(truncated_text)

    logger.info(
        "Tool response exceeds max size and will be truncated",
        tool_name=tool_name,
        original_token_size=original_token_size,
        truncated_token_size=truncated_token_size,
        max_bytes=max_bytes,
        truncated_size=truncated_size,
    )

    truncated_output = _add_truncation_instruction(
        truncated_text=truncated_text,
        original_token_size=original_token_size,
        truncated_token_size=truncated_token_size,
    )

    return truncated_output


def truncate_tool_response(tool_response: Any, tool_name: str) -> Any:
    """Truncate tool response if it exceeds token limit.

    Supports multiple response types:
    - ToolMessage objects: Truncates the content field
    - String responses: Directly truncated
    - Other objects: Converted to JSON string then truncated
    - Command objects: Skipped (not truncated)

    Args:
        tool_response: The response from a tool execution
        tool_name: Name of the tool that generated the response

    Returns:
        Original or truncated response, depending on size
    """

    def convert_to_str(obj: Any) -> str:
        return obj if isinstance(obj, str) else json.dumps(obj)

    try:
        # Skip the Command objects
        if isinstance(tool_response, Command):
            logger.info("Skip truncation for Command tool response")
            return tool_response

        # Handle ToolMessage objects
        if isinstance(tool_response, ToolMessage):
            content_str = convert_to_str(tool_response.content)
            truncated_content = truncate_string(content_str, tool_name=tool_name)

            if truncated_content != content_str:
                new_response = tool_response.model_copy()
                new_response.content = truncated_content
                return new_response

            return tool_response

        # Handle string and other types
        response_str = convert_to_str(tool_response)
        truncated_str = truncate_string(response_str, tool_name=tool_name)

        return truncated_str if truncated_str != response_str else tool_response

    except Exception as e:
        logger.error(f"Abort tool response truncation due to unexpected error: {e}")
        return tool_response
