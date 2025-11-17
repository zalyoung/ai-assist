# Copyright (c) 2024 GitLab Inc.
# SPDX-License-Identifier: MIT

from unittest.mock import Mock, patch

import pytest
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field

from duo_workflow_service.agent_platform.v1.components.agent.component import (
    AgentComponent,
)
from duo_workflow_service.agent_platform.v1.state import FlowState, FlowStateKeys


class CustomResponseModel(BaseModel):
    """Custom response model for testing."""
    
    class Config:
        title = "custom_response_tool"
    
    summary: str = Field(description="Summary of the analysis")
    score: int = Field(description="Quality score from 1-10")


@pytest.fixture
def mock_schema_registry():
    """Mock schema registry that returns a custom model."""
    registry = Mock()
    registry.get.return_value = CustomResponseModel
    return registry


@pytest.fixture
def mock_prompt_registry():
    """Mock prompt registry."""
    registry = Mock()
    mock_prompt = Mock()
    mock_prompt.model = Mock()
    mock_prompt.model.model_name = "test-model"
    mock_prompt.model_provider = "test-provider"
    registry.get.return_value = mock_prompt
    return registry


@pytest.fixture
def agent_component_with_custom_schema(mock_schema_registry, mock_prompt_registry):
    """Create an AgentComponent with custom schema."""
    component = AgentComponent(
        name="test_agent",
        prompt_id="test/prompt",
        prompt_version="1.0.0",
        response_schema_id="custom/response",
        response_schema_version="1.0.0",
        toolset=Mock(bindable=[]),
        flow_id="test-flow",
        flow_type="test",
        inputs=[],
    )
    component.schema_registry = mock_schema_registry
    component.prompt_registry = mock_prompt_registry
    component.internal_event_client = Mock()
    return component


@pytest.fixture
def agent_component_without_schema(mock_prompt_registry):
    """Create an AgentComponent without custom schema (default behavior)."""
    component = AgentComponent(
        name="test_agent",
        prompt_id="test/prompt",
        prompt_version="1.0.0",
        toolset=Mock(bindable=[]),
        flow_id="test-flow",
        flow_type="test",
        inputs=[],
    )
    component.prompt_registry = mock_prompt_registry
    component.internal_event_client = Mock()
    return component


class TestAgentComponentWithCustomSchema:
    def test_agent_component_with_custom_schema(
        self, agent_component_with_custom_schema, mock_schema_registry
    ):
        """Test that AgentComponent loads custom schema when response_schema_id is provided."""
        with patch("langgraph.graph.StateGraph") as mock_graph:
            mock_router = Mock()
            
            agent_component_with_custom_schema.attach(mock_graph(), mock_router)
            
            # Verify schema registry was called
            mock_schema_registry.get.assert_called_once_with(
                "custom/response", "1.0.0"
            )
            
            # Verify the component stored the custom model
            assert hasattr(agent_component_with_custom_schema, "_final_output_model")
            assert agent_component_with_custom_schema._final_output_model == CustomResponseModel

    def test_agent_component_without_schema_uses_default(
        self, agent_component_without_schema
    ):
        """Test that AgentComponent uses default AgentFinalOutput when no schema is provided."""
        from duo_workflow_service.agent_platform.v1.components.agent.nodes import (
            AgentFinalOutput,
        )
        
        with patch("langgraph.graph.StateGraph") as mock_graph:
            mock_router = Mock()
            
            agent_component_without_schema.attach(mock_graph(), mock_router)
            
            # Verify no custom model is stored
            assert not hasattr(agent_component_without_schema, "_final_output_model")

    def test_custom_schema_validation(self):
        """Test that custom schema validation works correctly."""
        # Valid data
        instance = CustomResponseModel(summary="Good code", score=8)
        assert instance.summary == "Good code"
        assert instance.score == 8
        
        # Invalid data (missing required field)
        with pytest.raises(Exception):  # Pydantic ValidationError
            CustomResponseModel(score=8)

    def test_custom_schema_in_router(self, agent_component_with_custom_schema):
        """Test that router uses custom schema tool title."""
        with patch("langgraph.graph.StateGraph") as mock_graph:
            mock_router = Mock()
            
            agent_component_with_custom_schema.attach(mock_graph(), mock_router)
            
            # Create a state with custom tool call
            state: FlowState = {
                FlowStateKeys.CONVERSATION_HISTORY: {
                    "test_agent": [
                        AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "name": "custom_response_tool",
                                    "id": "call_123",
                                    "args": {"summary": "Done", "score": 9}
                                }
                            ]
                        )
                    ]
                }
            }
            
            # Router should recognize custom tool
            result = agent_component_with_custom_schema._agent_node_router(state)
            assert result == "test_agent#final_response"

    def test_routing_with_default_schema(self, agent_component_without_schema):
        """Test that routing works with default schema."""
        with patch("langgraph.graph.StateGraph") as mock_graph:
            mock_router = Mock()
            
            agent_component_without_schema.attach(mock_graph(), mock_router)
            
            # Create a state with default tool call
            state: FlowState = {
                FlowStateKeys.CONVERSATION_HISTORY: {
                    "test_agent": [
                        AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "name": "final_response_tool",
                                    "id": "call_123",
                                    "args": {"final_response": "Done"}
                                }
                            ]
                        )
                    ]
                }
            }
            
            result = agent_component_without_schema._agent_node_router(state)
            assert result == "test_agent#final_response"

    def test_schema_registry_not_provided_raises_error(self):
        """Test that error is raised when schema_registry is not provided but schema_id is."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            response_schema_id="custom/response",
            toolset=Mock(bindable=[]),
            flow_id="test-flow",
            flow_type="test",
            inputs=[],
        )
        component.prompt_registry = Mock()
        component.internal_event_client = Mock()
        # Don't set schema_registry
        
        with patch("langgraph.graph.StateGraph") as mock_graph:
            mock_router = Mock()
            
            with pytest.raises(ValueError, match="schema_registry must be provided"):
                component.attach(mock_graph(), mock_router)
