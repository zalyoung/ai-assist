"""Tests for AI context utilities."""

import pytest

from ai_gateway.tracking import (
    AIContext,
    SnowplowEventContext,
    create_ai_context_from_snowplow,
    create_ai_context_from_standard,
)
from lib.internal_events.context import EventContext


class TestCreateAIContextFromStandard:
    """Test creating AI context from standard context."""

    def test_creates_ai_context_with_duplicated_token_values(self):
        """Test that token values are duplicated from standard context."""
        standard_context = EventContext(
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            model_engine="gpt-4",
            global_user_id="user123",
        )

        ai_context = create_ai_context_from_standard(
            standard_context=standard_context,
            session_id="session123",
            workflow_id="workflow456",
            flow_type="chat",
            agent_name="duo_chat",
            app_id="gitlab",
        )

        assert ai_context.session_id == "session123"
        assert ai_context.workflow_id == "workflow456"
        assert ai_context.flow_type == "chat"
        assert ai_context.agent_name == "duo_chat"
        assert ai_context.app_id == "gitlab"
        # Duplicated values
        assert ai_context.input_tokens == 100
        assert ai_context.output_tokens == 50
        assert ai_context.total_tokens == 150

    def test_handles_none_token_values(self):
        """Test that None token values are handled correctly."""
        standard_context = EventContext(
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
        )

        ai_context = create_ai_context_from_standard(
            standard_context=standard_context,
            session_id="session123",
        )

        assert ai_context.input_tokens is None
        assert ai_context.output_tokens is None
        assert ai_context.total_tokens is None

    def test_includes_ai_specific_fields(self):
        """Test that AI-specific fields are included."""
        standard_context = EventContext()

        ai_context = create_ai_context_from_standard(
            standard_context=standard_context,
            ephemeral_5m_input_tokens=25,
            ephemeral_1h_input_tokens=75,
            cache_read=5,
        )

        assert ai_context.ephemeral_5m_input_tokens == 25
        assert ai_context.ephemeral_1h_input_tokens == 75
        assert ai_context.cache_read == 5

    def test_minimal_context_creation(self):
        """Test creating AI context with minimal parameters."""
        standard_context = EventContext()

        ai_context = create_ai_context_from_standard(standard_context)

        assert isinstance(ai_context, AIContext)
        assert ai_context.session_id is None
        assert ai_context.workflow_id is None
        assert ai_context.flow_type is None
        assert ai_context.agent_name is None
        assert ai_context.app_id is None


class TestCreateAIContextFromSnowplow:
    """Test creating AI context from Snowplow context."""

    def test_creates_ai_context_with_duplicated_token_values(self):
        """Test that token values are duplicated from Snowplow context."""
        snowplow_context = SnowplowEventContext(
            gitlab_realm="gitlab.com",
            input_tokens=200,
            output_tokens=100,
            model_engine="claude-3",
            gitlab_global_user_id="user456",
        )

        ai_context = create_ai_context_from_snowplow(
            snowplow_context=snowplow_context,
            session_id="session789",
            workflow_id="workflow012",
            flow_type="software_development",
            agent_name="code_agent",
            app_id="gitlab_duo_workflow",
        )

        assert ai_context.session_id == "session789"
        assert ai_context.workflow_id == "workflow012"
        assert ai_context.flow_type == "software_development"
        assert ai_context.agent_name == "code_agent"
        assert ai_context.app_id == "gitlab_duo_workflow"
        # Duplicated values
        assert ai_context.input_tokens == 200
        assert ai_context.output_tokens == 100
        assert ai_context.total_tokens == 300  # Calculated from input + output

    def test_calculates_total_tokens_when_input_and_output_present(self):
        """Test that total_tokens is calculated when input and output are present."""
        snowplow_context = SnowplowEventContext(
            gitlab_realm="gitlab.com",
            input_tokens=150,
            output_tokens=75,
        )

        ai_context = create_ai_context_from_snowplow(snowplow_context)

        assert ai_context.total_tokens == 225

    def test_handles_none_token_values(self):
        """Test that None token values are handled correctly."""
        snowplow_context = SnowplowEventContext(
            gitlab_realm="gitlab.com",
            input_tokens=None,
            output_tokens=None,
        )

        ai_context = create_ai_context_from_snowplow(snowplow_context)

        assert ai_context.input_tokens is None
        assert ai_context.output_tokens is None
        assert ai_context.total_tokens is None

    def test_handles_partial_token_values(self):
        """Test that partial token values are handled correctly."""
        snowplow_context = SnowplowEventContext(
            gitlab_realm="gitlab.com",
            input_tokens=100,
            output_tokens=None,
        )

        ai_context = create_ai_context_from_snowplow(snowplow_context)

        assert ai_context.input_tokens == 100
        assert ai_context.output_tokens is None
        assert ai_context.total_tokens is None  # Cannot calculate without both values

    def test_includes_ai_specific_fields(self):
        """Test that AI-specific fields are included."""
        snowplow_context = SnowplowEventContext(gitlab_realm="gitlab.com")

        ai_context = create_ai_context_from_snowplow(
            snowplow_context=snowplow_context,
            ephemeral_5m_input_tokens=30,
            ephemeral_1h_input_tokens=90,
            cache_read=10,
        )

        assert ai_context.ephemeral_5m_input_tokens == 30
        assert ai_context.ephemeral_1h_input_tokens == 90
        assert ai_context.cache_read == 10

    def test_minimal_context_creation(self):
        """Test creating AI context with minimal parameters."""
        snowplow_context = SnowplowEventContext(gitlab_realm="gitlab.com")

        ai_context = create_ai_context_from_snowplow(snowplow_context)

        assert isinstance(ai_context, AIContext)
        assert ai_context.session_id is None
        assert ai_context.workflow_id is None
        assert ai_context.flow_type is None
        assert ai_context.agent_name is None
        assert ai_context.app_id is None


class TestAIContextSchema:
    """Test AI context schema compliance."""

    def test_ai_context_fields_match_schema(self):
        """Test that AIContext fields match the schema specification."""
        ai_context = AIContext(
            session_id="test_session",
            workflow_id="test_workflow",
            flow_type="chat",
            agent_name="duo_chat",
            app_id="gitlab",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            ephemeral_5m_input_tokens=25,
            ephemeral_1h_input_tokens=75,
            cache_read=5,
        )

        # Verify all schema fields are present
        assert hasattr(ai_context, "session_id")
        assert hasattr(ai_context, "workflow_id")
        assert hasattr(ai_context, "flow_type")
        assert hasattr(ai_context, "agent_name")
        assert hasattr(ai_context, "app_id")
        assert hasattr(ai_context, "input_tokens")
        assert hasattr(ai_context, "output_tokens")
        assert hasattr(ai_context, "total_tokens")
        assert hasattr(ai_context, "ephemeral_5m_input_tokens")
        assert hasattr(ai_context, "ephemeral_1h_input_tokens")
        assert hasattr(ai_context, "cache_read")

    def test_flow_type_enum_values(self):
        """Test that flow_type accepts valid enum values."""
        valid_flow_types = [
            "chat",
            "software_development",
            "issue_to_merge_request",
            "convert_to_gitlab_ci",
            None,
        ]

        for flow_type in valid_flow_types:
            ai_context = AIContext(flow_type=flow_type)
            assert ai_context.flow_type == flow_type

    def test_agent_name_enum_values(self):
        """Test that agent_name accepts valid enum values."""
        valid_agent_names = ["duo_chat", "code_agent", "planning_agent", None]

        for agent_name in valid_agent_names:
            ai_context = AIContext(agent_name=agent_name)
            assert ai_context.agent_name == agent_name

    def test_app_id_enum_values(self):
        """Test that app_id accepts valid enum values."""
        valid_app_ids = ["gitlab_duo_workflow", "gitlab", None]

        for app_id in valid_app_ids:
            ai_context = AIContext(app_id=app_id)
            assert ai_context.app_id == app_id
