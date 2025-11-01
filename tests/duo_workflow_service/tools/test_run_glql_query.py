import json
from unittest.mock import AsyncMock, patch

import pytest

from duo_workflow_service.gitlab.http_client import GitLabHttpResponse
from duo_workflow_service.tools.run_glql_query import GLQLQueryInput, RunGLQLQuery


@pytest.mark.asyncio
async def test_run_glql_query_success():
    mock_response_data = {
        "data": {
            "count": 2,
            "nodes": [
                {
                    "id": "gid://gitlab/Issue/123",
                    "title": "Test Issue 1",
                    "state": "opened",
                },
                {
                    "id": "gid://gitlab/Issue/124",
                    "title": "Test Issue 2",
                    "state": "closed",
                },
            ],
            "pageInfo": {"hasNextPage": False, "hasPreviousPage": False},
        },
        "success": True,
    }

    mock_response = GitLabHttpResponse(status_code=200, body=mock_response_data)
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    glql_query = """```glql
display: table
fields: id, title, state
limit: 10
query: type = Issue and state = opened
```"""

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        response = await tool.arun({"glql_query": glql_query})
        parsed_response = json.loads(response)

        assert parsed_response["data"]["count"] == 2
        assert len(parsed_response["data"]["nodes"]) == 2

        body = json.loads(gitlab_client_mock.apost.call_args.kwargs["body"])
        assert body["query"] == "type = Issue and state = opened"
        assert body["fields"] == "id, title, state"
        assert body["display"] == "table"
        assert body["limit"] == 10


@pytest.mark.asyncio
async def test_run_glql_query_with_indentation_and_all_params():
    mock_response = GitLabHttpResponse(
        status_code=200, body={"data": {"count": 5, "nodes": []}}
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    glql_query = """```glql
        display: orderedList
        fields: title, state, author, created
        title: "My Custom Title"
        sort: updated desc
        limit: 50
        query: type = MergeRequest and author = currentUser()
        ```"""

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        response = await tool.arun({"glql_query": glql_query})

        body = json.loads(gitlab_client_mock.apost.call_args.kwargs["body"])
        assert body["query"] == "type = MergeRequest and author = currentUser()"
        assert body["display"] == "orderedList"
        assert body["title"] == "My Custom Title"
        assert body["sort"] == "updated desc"
        assert body["limit"] == 50
        assert body["fields"] == "title, state, author, created"


@pytest.mark.asyncio
async def test_run_glql_query_ignores_content_outside_markers():
    mock_response = GitLabHttpResponse(
        status_code=200, body={"data": {"count": 0, "nodes": []}}
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    glql_query = """Here is some text before

```glql
display: table
query: type = Issue
```

And some text after"""

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        response = await tool.arun({"glql_query": glql_query})

        body = json.loads(gitlab_client_mock.apost.call_args.kwargs["body"])
        assert body["query"] == "type = Issue"
        assert body["display"] == "table"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "glql_query,expected_error",
    [
        ("display: list\nquery: type = MergeRequest", "No GLQL block found"),
        ("```glql\ndisplay: table\nlimit: 10\n```", "query"),
        ("```glql\nquery: [type = Issue]\n```", "must be a string"),
        ("```glql\nfields: [unclosed\nquery: type = Issue\n```", "Invalid GLQL syntax"),
    ],
)
async def test_run_glql_query_validation_errors(glql_query, expected_error):
    tool = RunGLQLQuery(metadata={"gitlab_client": AsyncMock()})

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        response = await tool.arun({"glql_query": glql_query})
        parsed_response = json.loads(response)

        assert "error" in parsed_response
        assert expected_error.lower() in parsed_response["error"].lower()


@pytest.mark.asyncio
async def test_run_glql_query_api_error():
    mock_response = GitLabHttpResponse(
        status_code=500, body={"message": "Internal server error"}
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        response = await tool.arun({"glql_query": "```glql\nquery: type = Issue\n```"})
        parsed_response = json.loads(response)

        assert "error" in parsed_response
        assert "500" in parsed_response["error"]


@pytest.mark.asyncio
async def test_run_glql_query_connection_exception():
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost.side_effect = Exception("Connection timeout")

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = "18.6.0"

        with pytest.raises(Exception, match="Connection timeout"):
            await tool.arun({"glql_query": "```glql\nquery: type = Issue\n```"})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "gitlab_version,should_work",
    [
        ("18.5.0", False),
        ("18.6.0", True),
        ("18.7.0", True),
        ("19.0.0", True),
        (None, False),
        ("invalid", False),
    ],
)
async def test_run_glql_query_version_check(gitlab_version, should_work):
    """Test that GLQL query only works with GitLab 18.6 and later."""
    mock_response = GitLabHttpResponse(
        status_code=200, body={"data": {"count": 0, "nodes": []}}
    )
    gitlab_client_mock = AsyncMock()
    gitlab_client_mock.apost = AsyncMock(return_value=mock_response)

    tool = RunGLQLQuery(metadata={"gitlab_client": gitlab_client_mock})

    glql_query = "```glql\nquery: type = Issue\n```"

    with patch(
        "duo_workflow_service.tools.run_glql_query.gitlab_version"
    ) as mock_version:
        mock_version.get.return_value = gitlab_version

        response = await tool.arun({"glql_query": glql_query})
        parsed_response = json.loads(response)

        if should_work:
            assert (
                "error" not in parsed_response
                or "GLQL API is only available" not in parsed_response.get("error", "")
            )
            gitlab_client_mock.apost.assert_called_once()
        else:
            assert "error" in parsed_response
            assert (
                "GLQL API is only available in GitLab 18.6 and later"
                in parsed_response["error"]
            )
            gitlab_client_mock.apost.assert_not_called()


def test_run_glql_query_format_display_message():
    tool = RunGLQLQuery(metadata={})

    query = GLQLQueryInput(glql_query="```glql\nquery: type = Issue\n```")
    assert tool.format_display_message(query) == "Execute GLQL query"


def test_run_glql_query_tool_properties():
    tool = RunGLQLQuery(metadata={})

    assert tool.name == "run_glql_query"
    assert "GLQL" in tool.description
    assert "GitLab Query Language" in tool.description
    assert tool.args_schema == GLQLQueryInput
