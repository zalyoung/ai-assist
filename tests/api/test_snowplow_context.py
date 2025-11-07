from unittest.mock import Mock

import pytest
from fastapi import Request

from ai_gateway.api.snowplow_context import (
    X_GITLAB_REALM_HEADER,
    get_snowplow_code_suggestion_context,
    get_snowplow_code_suggestion_contexts,
)
from ai_gateway.tracking import AIContext, SnowplowEventContext


@pytest.fixture(name="mock_request")
def mock_request_fixture():
    request = Mock(spec=Request)
    request.user = None
    return request


@pytest.mark.parametrize(
    "headers, expected_realm",
    [
        ({X_GITLAB_REALM_HEADER: "GitLab.com"}, "gitlab.com"),
        ({X_GITLAB_REALM_HEADER: ""}, ""),
        ({}, ""),
    ],
    ids=[
        "has realm header",
        "blank realm header",
        "no realm header",
    ],
)
def test_get_snowplow_code_suggestion_context_realm_header(
    mock_request, headers, expected_realm
):
    mock_request.headers = headers

    context = get_snowplow_code_suggestion_context(
        req=mock_request, prefix="", suffix="", region="us-east-1"
    )

    assert context.gitlab_realm == expected_realm


class TestGetSnowplowCodeSuggestionContexts:
    """Test the new function that returns both contexts."""

    def test_returns_both_contexts(self, mock_request):
        """Test that both Snowplow and AI contexts are returned."""
        mock_request.headers = {X_GITLAB_REALM_HEADER: "GitLab.com"}

        snowplow_context, ai_context = get_snowplow_code_suggestion_contexts(
            req=mock_request,
            region="us-east-1",
            prefix="def hello",
            suffix="world",
            session_id="session123",
            workflow_id="workflow456",
            flow_type="chat",
            agent_name="duo_chat",
            app_id="gitlab",
        )

        assert isinstance(snowplow_context, SnowplowEventContext)
        assert isinstance(ai_context, AIContext)

    def test_ai_context_has_correct_values(self, mock_request):
        """Test that AI context has the correct values."""
        mock_request.headers = {}

        snowplow_context, ai_context = get_snowplow_code_suggestion_contexts(
            req=mock_request,
            region="us-east-1",
            prefix="def hello",
            suffix="world",
            session_id="session123",
            workflow_id="workflow456",
            flow_type="software_development",
            agent_name="code_agent",
            app_id="gitlab_duo_workflow",
        )

        assert ai_context.session_id == "session123"
        assert ai_context.workflow_id == "workflow456"
        assert ai_context.flow_type == "software_development"
        assert ai_context.agent_name == "code_agent"
        assert ai_context.app_id == "gitlab_duo_workflow"

    def test_token_values_are_duplicated(self, mock_request):
        """Test that token values are duplicated from Snowplow to AI context."""
        mock_request.headers = {}

        # The Snowplow context doesn't have token values set in this function,
        # but we can verify the structure is correct
        snowplow_context, ai_context = get_snowplow_code_suggestion_contexts(
            req=mock_request,
            region="us-east-1",
            prefix="def hello",
            suffix="world",
        )

        # Both contexts should have the same token fields (even if None)
        assert ai_context.input_tokens == snowplow_context.input_tokens
        assert ai_context.output_tokens == snowplow_context.output_tokens

    def test_minimal_parameters(self, mock_request):
        """Test with minimal parameters."""
        mock_request.headers = {}

        snowplow_context, ai_context = get_snowplow_code_suggestion_contexts(
            req=mock_request,
            region="us-east-1",
            prefix="",
            suffix="",
        )

        assert isinstance(snowplow_context, SnowplowEventContext)
        assert isinstance(ai_context, AIContext)
        assert ai_context.session_id is None
        assert ai_context.workflow_id is None
        assert ai_context.flow_type is None
        assert ai_context.agent_name is None
        assert ai_context.app_id is None
