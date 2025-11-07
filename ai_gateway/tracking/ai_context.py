"""AI Context utilities for creating AI-specific Snowplow context."""

from typing import Optional

from ai_gateway.tracking.snowplow import AIContext, SnowplowEventContext
from lib.internal_events.context import EventContext

__all__ = ["create_ai_context_from_standard", "create_ai_context_from_snowplow"]


def create_ai_context_from_standard(
    standard_context: EventContext,
    session_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
    flow_type: Optional[str] = None,
    agent_name: Optional[str] = None,
    app_id: Optional[str] = None,
    ephemeral_5m_input_tokens: Optional[int] = None,
    ephemeral_1h_input_tokens: Optional[int] = None,
    cache_read: Optional[int] = None,
) -> AIContext:
    """Create an AI context with values duplicated from the standard context.
    
    Args:
        standard_context: The standard GitLab context
        session_id: Session identifier from instance (not globally unique)
        workflow_id: Globally unique session identifier: CONCAT(session_id, instance_id)
        flow_type: Type of DAP flow (chat, software_development, etc.)
        agent_name: Which agent within the flow is executing
        app_id: Application identifier
        ephemeral_5m_input_tokens: 5-minute cached input tokens
        ephemeral_1h_input_tokens: 1-hour cached input tokens
        cache_read: Cache read operations
        
    Returns:
        AIContext with duplicated token values from standard context
    """
    return AIContext(
        session_id=session_id,
        workflow_id=workflow_id,
        flow_type=flow_type,
        agent_name=agent_name,
        app_id=app_id,
        # Duplicate token values from standard context
        input_tokens=standard_context.input_tokens,
        output_tokens=standard_context.output_tokens,
        total_tokens=standard_context.total_tokens,
        # AI-specific token fields
        ephemeral_5m_input_tokens=ephemeral_5m_input_tokens,
        ephemeral_1h_input_tokens=ephemeral_1h_input_tokens,
        cache_read=cache_read,
    )


def create_ai_context_from_snowplow(
    snowplow_context: SnowplowEventContext,
    session_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
    flow_type: Optional[str] = None,
    agent_name: Optional[str] = None,
    app_id: Optional[str] = None,
    ephemeral_5m_input_tokens: Optional[int] = None,
    ephemeral_1h_input_tokens: Optional[int] = None,
    cache_read: Optional[int] = None,
) -> AIContext:
    """Create an AI context with values duplicated from the Snowplow context.
    
    Args:
        snowplow_context: The Snowplow event context
        session_id: Session identifier from instance (not globally unique)
        workflow_id: Globally unique session identifier: CONCAT(session_id, instance_id)
        flow_type: Type of DAP flow (chat, software_development, etc.)
        agent_name: Which agent within the flow is executing
        app_id: Application identifier
        ephemeral_5m_input_tokens: 5-minute cached input tokens
        ephemeral_1h_input_tokens: 1-hour cached input tokens
        cache_read: Cache read operations
        
    Returns:
        AIContext with duplicated token values from Snowplow context
    """
    return AIContext(
        session_id=session_id,
        workflow_id=workflow_id,
        flow_type=flow_type,
        agent_name=agent_name,
        app_id=app_id,
        # Duplicate token values from Snowplow context
        input_tokens=snowplow_context.input_tokens,
        output_tokens=snowplow_context.output_tokens,
        total_tokens=(
            snowplow_context.input_tokens + snowplow_context.output_tokens
            if snowplow_context.input_tokens is not None and snowplow_context.output_tokens is not None
            else None
        ),
        # AI-specific token fields
        ephemeral_5m_input_tokens=ephemeral_5m_input_tokens,
        ephemeral_1h_input_tokens=ephemeral_1h_input_tokens,
        cache_read=cache_read,
    )