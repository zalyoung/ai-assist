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
    _ui_chat_log_reducer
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


@patch("duo_workflow_service.entities.state.MAX_CONTEXT_TOKENS", 22)
def test_conversation_history_reducer_exceeding_context_limit():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first a message"),
            HumanMessage(content="second a message"),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="first b message"),
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="third a message")],
        "agent_b": [HumanMessage(content="second b message")],
    }

    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="second a message"),
            HumanMessage(content="third a message"),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="first b message"),
            HumanMessage(content="second b message"),
        ],
    }


@patch("duo_workflow_service.entities.state.MAX_CONTEXT_TOKENS", 20)
def test_conversation_history_reducer_exceeding_context_limit_for_existing_message():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first a message"),
            AIMessage(content="first ai message"),
            ToolMessage(content="first tool message", tool_call_id="tool-call-1"),
            AIMessage(content="second ai message"),
        ]
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [
            ToolMessage(content="second tool message", tool_call_id="tool-call-2")
        ]
    }

    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first tool message"),
            AIMessage(content="second ai message"),
            HumanMessage(content="second tool message"),
        ]
    }


@patch("duo_workflow_service.entities.state.MAX_SINGLE_MESSAGE_TOKENS", 100)
def test_conversation_history_reducer_single_message_too_large():
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first a message"),
            HumanMessage(content="second a message"),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="first b message"),
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="This is a very large message" * 50)],
        "agent_b": [HumanMessage(content="second b message")],
    }

    result = _conversation_history_reducer(current, new)

    assert result == {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first a message"),
            HumanMessage(content="second a message"),
            HumanMessage(
                content="Previous message was too large for context window and was omitted. Please respond based on the visible context."
            ),
        ],
        "agent_b": [
            SystemMessage(content="system message"),
            HumanMessage(content="first b message"),
            HumanMessage(content="second b message"),
        ],
    }


@patch("langchain_core.messages.trim_messages")
def test_conversation_history_reducer_error_handling(mock_trim_messages):
    # Setup mock to raise an exception
    mock_trim_messages.side_effect = ValueError("Simulated error in trim_messages")

    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="new message")],
    }

    result = _conversation_history_reducer(current, new)

    # Verify the fallback mechanism worked and check that at least the system message is retained
    assert "agent_a" in result
    assert isinstance(result["agent_a"], list)
    assert len(result["agent_a"]) > 0

    system_messages = [
        msg for msg in result["agent_a"] if isinstance(msg, SystemMessage)
    ]
    assert len(system_messages) > 0


@patch("duo_workflow_service.entities.state.trim_messages")
def test_conversation_history_reducer_empty_result_handling(mock_trim_messages):
    # Setup mock to return an empty list to simulate all messages being trimmed
    mock_trim_messages.return_value = []

    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first message"),
        ],
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="new message")],
    }

    result = _conversation_history_reducer(current, new)

    # Verify the fallback mechanism worked
    # At minimum we should have the system message and the last message
    assert "agent_a" in result
    assert isinstance(result["agent_a"], list)
    assert len(result["agent_a"]) > 0
    assert any(isinstance(msg, SystemMessage) for msg in result["agent_a"])
    assert any(msg.content == "new message" for msg in result["agent_a"])


@patch("duo_workflow_service.entities.state.MAX_CONTEXT_TOKENS", 22)
@patch("duo_workflow_service.entities.state.logger")
@patch("duo_workflow_service.entities.state.trim_messages")
def test_conversation_history_reducer_without_any_warning(
    mock_trim_messages, mock_logger
):
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
        ],
    }

    new: Dict[str, List[BaseMessage]] = {
        "agent_a": [HumanMessage(content="new message")],
    }

    # Configure the mock to return the combined messages (no trimming effect)
    mock_trim_messages.return_value = current["agent_a"] + new["agent_a"]

    _conversation_history_reducer(current, new)

    mock_logger.warning.assert_not_called()


@patch("duo_workflow_service.entities.state.MAX_CONTEXT_TOKENS", 22)
@patch("duo_workflow_service.entities.state.logger")
@patch("duo_workflow_service.entities.state.trim_messages")
def test_conversation_history_reducer_with_loop_warning(
    mock_trim_messages, mock_logger
):
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
            HumanMessage(content="first human message"),
        ],
    }

    new: Dict[str, List[BaseMessage]] = {
        "agent_a": [HumanMessage(content="new human message")],
    }

    # Configure the mock to return only existing messages, indicating possible loop
    mock_trim_messages.return_value = current["agent_a"]

    _conversation_history_reducer(current, new)

    mock_logger.warning.assert_called_with(
        "Trimming resulted in identical message state - possible conversation loop",
        agent_name="agent_a",
    )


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


@patch("duo_workflow_service.entities.state.trim_messages")
@patch("duo_workflow_service.entities.state.ApproximateTokenCounter")
@patch("duo_workflow_service.entities.state._restore_message_consistency")
def test_conversation_history_reducer_with_tool_messages(
    mock_restore_message_consistency,
    mock_token_counter,
    mock_trim_messages,
    trim_result,
    expected_result,
):
    mock_trim_messages.return_value = trim_result
    mock_restore_message_consistency.return_value = expected_result

    # Cast the dictionary to satisfy mypy
    current: Dict[str, List[BaseMessage]] = {
        "agent_a": [
            SystemMessage(content="system message"),
        ]
    }

    new: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [
            AIMessage(
                content="ai message with tool call",
                tool_calls=[
                    {
                        "id": "tool-call-1",
                        "name": "test_tool",
                        "args": {"arg1": "value1"},
                    }
                ],
            ),
            ToolMessage(content="tool response", tool_call_id="tool-call-1"),
        ]
    }

    mock_token_counter_instance = MagicMock()
    mock_token_counter.return_value = mock_token_counter_instance
    mock_token_counter_instance.count_tokens.return_value = 10  # Below threshold

    result = _conversation_history_reducer(current, new)
    assert result["agent_a"] == expected_result


@patch("duo_workflow_service.entities.state.logger")
def test_single_human_message_causes_unnecessary_fallback_and_leads_to_double_messages(
    mock_logger,
):
    """Reproduces production bug: single human message triggers fallback, leading to ['human', 'human'] pattern."""

    current_1: Dict[str, List[BaseMessage]] = {"agent_a": []}
    new_1: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="first message")]
    }
    result_1 = _conversation_history_reducer(current_1, new_1)
    assert len(result_1["agent_a"]) == 1

    warning_calls = [
        call
        for call in mock_logger.warning.call_args_list
        if "Trim resulted in empty messages/invalid messages" in str(call)
    ]
    fallback_triggered = len(warning_calls) > 0

    current_2: Dict[str, List[BaseMessage]] = result_1
    new_2: Optional[Dict[str, List[BaseMessage]]] = {
        "agent_a": [HumanMessage(content="second message")]
    }
    result_2 = _conversation_history_reducer(current_2, new_2)

    assert len(result_2["agent_a"]) == 2
    assert [msg.type for msg in result_2["agent_a"]] == ["human", "human"]
    assert result_2["agent_a"][0].content == "first message"
    assert result_2["agent_a"][1].content == "second message"
    assert (
        not fallback_triggered
    ), "Fallback should not trigger for valid single human message"
