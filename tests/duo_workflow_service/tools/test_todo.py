import json
from unittest.mock import AsyncMock

import pytest

from duo_workflow_service.gitlab.http_client import GitLabHttpResponse
from duo_workflow_service.tools.todo import (
    ListTodos,
    ListTodosInput,
    MarkAllTodosAsDone,
    MarkAllTodosAsDoneInput,
    MarkTodoAsDone,
    MarkTodoAsDoneInput,
)


@pytest.mark.asyncio
async def test_list_todos_success():
    # Mock response from GitLab API
    mock_response_data = [
        {
            "id": 102,
            "project": {
                "id": 2,
                "name": "Gitlab Ce",
                "name_with_namespace": "Gitlab Org / Gitlab Ce",
                "path": "gitlab-ce",
                "path_with_namespace": "gitlab-org/gitlab-ce",
            },
            "author": {
                "name": "Administrator",
                "username": "root",
                "id": 1,
            },
            "action_name": "marked",
            "target_type": "MergeRequest",
            "target": {
                "id": 34,
                "iid": 7,
                "project_id": 2,
                "title": "Dolores in voluptatem tenetur praesentium omnis repellendus voluptatem quaerat.",
                "description": "Et ea et omnis illum cupiditate.",
                "state": "opened",
            },
            "target_url": "https://example.com/gitlab-org/gitlab-ce/merge_requests/7",
            "body": "Dolores in voluptatem tenetur praesentium omnis repellendus voluptatem quaerat.",
            "state": "pending",
            "created_at": "2016-06-17T07:52:35.225Z",
        }
    ]

    mock_response = GitLabHttpResponse(
        status_code=200,
        body=json.dumps(mock_response_data),
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.aget = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = ListTodos(metadata=metadata)

    response = await tool.arun({})

    parsed_response = json.loads(response)
    assert "todos" in parsed_response

    todos_data = json.loads(parsed_response["todos"])
    assert len(todos_data) == 1
    assert todos_data[0]["id"] == 102
    assert todos_data[0]["state"] == "pending"

    gitlab_client_mock.aget.assert_called_once_with(
        path="/api/v4/todos",
        params={},
        parse_json=False,
        use_http_response=True,
    )


@pytest.mark.asyncio
async def test_list_todos_with_filters():
    mock_response = GitLabHttpResponse(
        status_code=200,
        body=json.dumps([]),
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.aget = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = ListTodos(metadata=metadata)

    response = await tool.arun(
        {
            "state": "pending",
            "action": "mentioned",
            "project_id": 13,
            "type": "MergeRequest",
        }
    )

    parsed_response = json.loads(response)
    assert "todos" in parsed_response

    gitlab_client_mock.aget.assert_called_once_with(
        path="/api/v4/todos",
        params={
            "state": "pending",
            "action": "mentioned",
            "project_id": 13,
            "type": "MergeRequest",
        },
        parse_json=False,
        use_http_response=True,
    )


@pytest.mark.asyncio
async def test_list_todos_with_pagination():
    mock_response = GitLabHttpResponse(
        status_code=200,
        body=json.dumps([]),
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.aget = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = ListTodos(metadata=metadata)

    response = await tool.arun({"page": 2, "per_page": 50})

    parsed_response = json.loads(response)
    assert "todos" in parsed_response

    gitlab_client_mock.aget.assert_called_once_with(
        path="/api/v4/todos",
        params={"page": 2, "per_page": 50},
        parse_json=False,
        use_http_response=True,
    )


@pytest.mark.asyncio
async def test_list_todos_api_error():
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.aget.side_effect = Exception("API connection failed")

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = ListTodos(metadata=metadata)

    response = await tool.arun({})

    parsed_response = json.loads(response)
    assert "error" in parsed_response
    assert parsed_response["error"] == "API connection failed"
    assert "todos" not in parsed_response


def test_list_todos_format_display_message():
    tool = ListTodos(metadata={})

    # Test with no filters
    input_data = ListTodosInput()
    message = tool.format_display_message(input_data)
    assert message == "List to-do items"

    # Test with filters
    input_data = ListTodosInput(
        state="pending", action="mentioned", project_id=13, type="MergeRequest"
    )
    message = tool.format_display_message(input_data)
    assert "state: pending" in message
    assert "action: mentioned" in message
    assert "project ID: 13" in message
    assert "type: MergeRequest" in message


def test_list_todos_tool_properties():
    tool = ListTodos(metadata={})

    assert tool.name == "list_todos"
    assert "Get a list of to-do items" in tool.description
    assert tool.args_schema == ListTodosInput


@pytest.mark.asyncio
async def test_mark_todo_as_done_success():
    mock_response_data = {
        "id": 102,
        "project": {
            "id": 2,
            "name": "Gitlab Ce",
        },
        "state": "done",
    }

    mock_response = GitLabHttpResponse(
        status_code=200,
        body=mock_response_data,
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkTodoAsDone(metadata=metadata)

    response = await tool.arun({"id": 102})

    parsed_response = json.loads(response)
    assert "status" in parsed_response
    assert parsed_response["status"] == "success"
    assert "todo" in parsed_response
    assert parsed_response["todo"]["id"] == 102
    assert parsed_response["todo"]["state"] == "done"

    gitlab_client_mock.apost.assert_called_once_with(
        path="/api/v4/todos/102/mark_as_done",
        body=json.dumps({}),
        use_http_response=True,
    )


@pytest.mark.asyncio
async def test_mark_todo_as_done_api_error():
    mock_response = GitLabHttpResponse(
        status_code=404,
        body={"message": "404 Not Found"},
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkTodoAsDone(metadata=metadata)

    response = await tool.arun({"id": 999})

    parsed_response = json.loads(response)
    assert "error" in parsed_response
    assert "404" in parsed_response["error"]


@pytest.mark.asyncio
async def test_mark_todo_as_done_exception():
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost.side_effect = Exception("Network error")

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkTodoAsDone(metadata=metadata)

    response = await tool.arun({"id": 102})

    parsed_response = json.loads(response)
    assert "error" in parsed_response
    assert parsed_response["error"] == "Network error"


def test_mark_todo_as_done_format_display_message():
    tool = MarkTodoAsDone(metadata={})

    input_data = MarkTodoAsDoneInput(id=102)
    message = tool.format_display_message(input_data)
    assert message == "Mark to-do item #102 as done"


def test_mark_todo_as_done_tool_properties():
    tool = MarkTodoAsDone(metadata={})

    assert tool.name == "mark_todo_as_done"
    assert "Mark a single to-do item as done" in tool.description
    assert tool.args_schema == MarkTodoAsDoneInput


@pytest.mark.asyncio
async def test_mark_all_todos_as_done_success():
    mock_response = GitLabHttpResponse(
        status_code=204,
        body=None,
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkAllTodosAsDone(metadata=metadata)

    response = await tool.arun({})

    parsed_response = json.loads(response)
    assert "status" in parsed_response
    assert parsed_response["status"] == "success"
    assert "message" in parsed_response
    assert "All to-do items marked as done" in parsed_response["message"]

    gitlab_client_mock.apost.assert_called_once_with(
        path="/api/v4/todos/mark_as_done",
        body=json.dumps({}),
        use_http_response=True,
    )


@pytest.mark.asyncio
async def test_mark_all_todos_as_done_api_error():
    mock_response = GitLabHttpResponse(
        status_code=500,
        body={"message": "Internal Server Error"},
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkAllTodosAsDone(metadata=metadata)

    response = await tool.arun({})

    parsed_response = json.loads(response)
    assert "error" in parsed_response
    assert "500" in parsed_response["error"]


@pytest.mark.asyncio
async def test_mark_all_todos_as_done_exception():
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost.side_effect = Exception("Connection timeout")

    metadata = {
        "gitlab_client": gitlab_client_mock,
    }

    tool = MarkAllTodosAsDone(metadata=metadata)

    response = await tool.arun({})

    parsed_response = json.loads(response)
    assert "error" in parsed_response
    assert parsed_response["error"] == "Connection timeout"


def test_mark_all_todos_as_done_format_display_message():
    tool = MarkAllTodosAsDone(metadata={})

    input_data = MarkAllTodosAsDoneInput()
    message = tool.format_display_message(input_data)
    assert message == "Mark all to-do items as done"


def test_mark_all_todos_as_done_tool_properties():
    tool = MarkAllTodosAsDone(metadata={})

    assert tool.name == "mark_all_todos_as_done"
    assert "Mark all pending to-do items" in tool.description
    assert tool.args_schema == MarkAllTodosAsDoneInput
