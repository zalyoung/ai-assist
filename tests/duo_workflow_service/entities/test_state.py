from typing import Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from duo_workflow_service.entities.state import (
    MessageTypeEnum,
    UiChatLog,
    _conversation_history_reducer,
    _ui_chat_log_reducer,
)


def test_conversation_history_reducer():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
            AIMessage(content="second message"),
        ],
        "agent_b": [],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="third message"),
        ],
        "agent_c": [
            SystemMessage(content="system message"),
            HumanMessage(content="fourth message"),
        ],
    }

    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
            AIMessage(content="second message"),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="third message"),
        ],
        "agent_c": [
            SystemMessage(content="system message"),
            HumanMessage(content="fourth message"),
        ],
    }


def test_conversation_history_reducer_idempotency():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
            AIMessage(content="second message"),
        ],
        "agent_b": [],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="fourth message"),
        ],
    }

    _conversation_history_reducer(current, new)
    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
            AIMessage(content="second message"),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="fourth message"),
        ],
    }


def test_conversation_history_reducer_with_none():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = None

    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
        ],
    }


def test_ui_chat_log_reducer():
    current: List[UiChatLog] = [
        {
            "message_type": MessageTypeEnum.AGENT,
            "message_sub_type": None,
            "content": "first message",
            "timestamp": "2024-01-01T10:00:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        },
        {
            "message_type": MessageTypeEnum.TOOL,
            "message_sub_type": None,
            "content": "second message",
            "timestamp": "2024-01-01T10:01:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": {"name": "read_file", "args": {"file_path": "a/b/c.py"}},
            "additional_context": None,
        },
    ]

    new: Optional[List[UiChatLog]] = [
        {
            "message_type": MessageTypeEnum.USER,
            "message_sub_type": None,
            "content": "third message",
            "timestamp": "2024-01-01T10:02:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        }
    ]

    result = _ui_chat_log_reducer(current, new)

    assert result == [
        {
            "message_type": MessageTypeEnum.AGENT,
            "message_sub_type": None,
            "content": "first message",
            "timestamp": "2024-01-01T10:00:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        },
        {
            "message_type": MessageTypeEnum.TOOL,
            "message_sub_type": None,
            "content": "second message",
            "timestamp": "2024-01-01T10:01:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": {"name": "read_file", "args": {"file_path": "a/b/c.py"}},
            "additional_context": None,
        },
        {
            "message_type": MessageTypeEnum.USER,
            "message_sub_type": None,
            "content": "third message",
            "timestamp": "2024-01-01T10:02:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        },
    ]


def test_ui_chat_log_reducer_idempotency():
    current: List[UiChatLog] = [
        {
            "message_type": MessageTypeEnum.AGENT,
            "message_sub_type": None,
            "content": "first message",
            "timestamp": "2024-01-01T10:00:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        }
    ]

    new: Optional[List[UiChatLog]] = [
        {
            "message_type": MessageTypeEnum.USER,
            "message_sub_type": None,
            "content": "second message",
            "timestamp": "2024-01-01T10:01:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        }
    ]

    _ui_chat_log_reducer(current, new)
    result = _ui_chat_log_reducer(current, new)

    assert result == [
        {
            "message_type": MessageTypeEnum.AGENT,
            "message_sub_type": None,
            "content": "first message",
            "timestamp": "2024-01-01T10:00:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        },
        {
            "message_type": MessageTypeEnum.USER,
            "message_sub_type": None,
            "content": "second message",
            "timestamp": "2024-01-01T10:01:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        },
    ]


def test_ui_chat_log_reducer_with_none():
    current: List[UiChatLog] = [
        {
            "message_type": MessageTypeEnum.AGENT,
            "message_sub_type": None,
            "content": "first message",
            "timestamp": "2024-01-01T10:00:00Z",
            "status": None,
            "correlation_id": None,
            "tool_info": None,
            "additional_context": None,
        }
    ]

    new: Optional[List[UiChatLog]] = None

    result = _ui_chat_log_reducer(current, new)

    assert result == current
    assert result is not current


def test_ui_chat_log_reducer_with_empty_lists():
    current: List[UiChatLog] = []
    new: Optional[List[UiChatLog]] = []

    result = _ui_chat_log_reducer(current, new)

    assert result == []
    assert result is not current


def test_conversation_history_reducer_preserves_all_messages():
    """Verify that the reducer preserves ALL messages without trimming.

    This test ensures that trimming no longer happens in the reducer, even with very large messages that would have been
    trimmed before.
    """
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="message " * 1000),  # Very large message
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [
            HumanMessage(
                content="another large message " * 1000
            ),  # Another large message
        ]
    }

    result = _conversation_history_reducer(current, new)

    # ALL messages should be preserved (no trimming)
    assert len(result["agent_a"]) == 3
    assert isinstance(result["agent_a"][0], SystemMessage)
    assert isinstance(result["agent_a"][1], HumanMessage)
    assert isinstance(result["agent_a"][2], HumanMessage)
    # Verify the large messages are still intact (not replaced with placeholders)
    assert "message " * 1000 in result["agent_a"][1].content
    assert "another large message " * 1000 in result["agent_a"][2].content
