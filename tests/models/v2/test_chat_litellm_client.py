from unittest.mock import AsyncMock, patch

import pytest
from langchain_core.messages import AIMessageChunk, HumanMessage
from langchain_core.messages.ai import InputTokenDetails, UsageMetadata
from langchain_core.outputs import ChatGenerationChunk

from ai_gateway.models.v2.chat_litellm import ChatLiteLLM, _create_usage_metadata


@pytest.mark.asyncio
async def test_astream_finish_reason_persists_after_usage_chunk():
    """Test that finish_reason persists even when a usage chunk comes AFTER the finish_reason chunk.

    This test documents the critical fix based on observed production behavior.
    LiteLLM sends chunks in this order (from actual logs):

    Chunks 1-4: Content chunks
        - finish_reason: null
        - has_delta_content: true
        - has_usage: false

    Chunk 5: Finish reason chunk
        - finish_reason: "stop" ✓
        - has_delta_content: false
        - has_usage: false

    Chunk 6: Usage chunk (comes AFTER finish_reason!)
        - finish_reason: null (back to null!)
        - has_delta_content: false
        - has_usage: true

    Without captured_finish_reason:
        - Chunk 5 gets finish_reason added to response_metadata
        - Chunk 6 does NOT (finish_reason is null)
        - When LangChain aggregates, Chunk 6 might be the final state
        - Result: finish_reason is LOST

    With captured_finish_reason:
        - Chunk 5: captured_finish_reason = "stop"
        - Chunk 6: finish_reason is null, but captured_finish_reason is still "stop", so we add it
        - Result: finish_reason persists in the final AIMessage
    """
    message = HumanMessage(content="Test")

    # Simulate the actual LiteLLM behavior observed in production logs
    mock_chunks = [
        # Content chunks (1-4)
        {
            "choices": [
                {
                    "delta": {"role": "assistant", "content": "Hello"},
                    "finish_reason": None,
                    "index": 0,
                }
            ],
            "usage": {},
        },
        {
            "choices": [
                {
                    "delta": {"content": " world"},
                    "finish_reason": None,
                    "index": 0,
                }
            ],
            "usage": {},
        },
        # Finish reason chunk (5) - no content, no usage
        {
            "choices": [
                {
                    "delta": {},
                    "finish_reason": "stop",  # finish_reason appears here
                    "index": 0,
                }
            ],
            "usage": {},
        },
        # Usage chunk (6) AFTER finish_reason - finish_reason is null again!
        {
            "choices": [
                {
                    "delta": {},
                    "finish_reason": None,  # Back to null!
                    "index": 0,
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
    ]

    async def mock_acompletion(*args, **kwargs):
        for chunk in mock_chunks:
            yield chunk

    with patch(
        "ai_gateway.models.v2.chat_litellm.acompletion_with_retry",
        new=AsyncMock(return_value=mock_acompletion()),
    ):
        chat = ChatLiteLLM(model="gpt-3.5-turbo")

        result = []
        async for item in chat._astream(messages=[message]):
            result.append(item)

        # Verify we got all chunks
        assert len(result) == 4

        # CRITICAL: The last chunk (usage chunk) should STILL have finish_reason
        # even though the raw chunk had finish_reason: null
        last_chunk = result[-1]
        assert isinstance(last_chunk, ChatGenerationChunk)
        assert isinstance(last_chunk.message, AIMessageChunk)
        assert last_chunk.message.response_metadata.get("finish_reason") == "stop"

        # The finish_reason chunk should also have it
        finish_chunk = result[-2]
        assert finish_chunk.message.response_metadata.get("finish_reason") == "stop"


@pytest.mark.asyncio
async def test_astream_finish_reason_length_for_max_tokens():
    """Test that finish_reason 'length' is correctly captured when hitting max_tokens."""
    message = HumanMessage(content="Test")

    mock_chunks = [
        {
            "choices": [
                {
                    "delta": {"role": "assistant", "content": "Truncated"},
                    "finish_reason": None,
                    "index": 0,
                }
            ],
            "usage": {},
        },
        {
            "choices": [
                {
                    "delta": {},
                    "finish_reason": "length",  # Hit max_tokens
                    "index": 0,
                }
            ],
            "usage": {},
        },
        {
            "choices": [
                {
                    "delta": {},
                    "finish_reason": None,
                    "index": 0,
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 100,
                "total_tokens": 110,
            },
        },
    ]

    async def mock_acompletion(*args, **kwargs):
        for chunk in mock_chunks:
            yield chunk

    with patch(
        "ai_gateway.models.v2.chat_litellm.acompletion_with_retry",
        new=AsyncMock(return_value=mock_acompletion()),
    ):
        chat = ChatLiteLLM(model="gpt-3.5-turbo")

        result = []
        async for item in chat._astream(messages=[message]):
            result.append(item)

        # Verify finish_reason 'length' is captured and persists to the last chunk
        last_chunk = result[-1]
        assert last_chunk.message.response_metadata.get("finish_reason") == "length"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token_usage", "expected_usage_metadata"),
    [
        (
            {
                "prompt_tokens": 1,
                "completion_tokens": 2,
            },
            UsageMetadata(input_tokens=1, output_tokens=2, total_tokens=3),
        ),
        (
            {
                "prompt_tokens": 1,
                "completion_tokens": 2,
                "cache_creation_input_tokens": 3,
                "cache_read_input_tokens": 4,
            },
            UsageMetadata(
                input_tokens=1,
                output_tokens=2,
                total_tokens=3,
                input_token_details=InputTokenDetails(cache_creation=3, cache_read=4),
            ),
        ),
    ],
)
async def test_create_usage_metadata(token_usage, expected_usage_metadata):
    assert _create_usage_metadata(token_usage) == expected_usage_metadata
