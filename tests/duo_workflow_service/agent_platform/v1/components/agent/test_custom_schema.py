"""Test suite for AgentComponent with custom schema support."""

from unittest.mock import Mock, patch

import pytest
from langchain_core.messages import AIMessage

from duo_workflow_service.agent_platform.v1.components.agent.component import (
    AgentComponent,
)
from duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node import (
    AgentFinalOutput,
)
from duo_workflow_service.agent_platform.v1.state import FlowStateKeys


@pytest.fixture(name="custom_schema")
def custom_schema_fixture():
    """Fixture for custom JSON schema."""
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "custom_output_tool",
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "Summary of results"},
            "details": {"type": "string", "description": "Detailed information"},
            "score": {"type": "integer", "description": "Quality score"},
        },
        "required": ["summary", "score"],
    }


@pytest.fixture(name="mock_schema_registry")
def mock_schema_registry_fixture(custom_schema):
    """Fixture for mock schema registry."""
    mock_registry = Mock()
    mock_registry.get.return_value = custom_schema
    return mock_registry


@pytest.fixture(name="agent_component_with_custom_schema")
def agent_component_with_custom_schema_fixture(
    component_name,
    flow_id,
    flow_type,
    mock_toolset,
    mock_prompt_registry,
    mock_schema_registry,
    mock_internal_event_client,
):
    """Fixture for AgentComponent with custom schema."""
    return AgentComponent(
        name=component_name,
        flow_id=flow_id,
        flow_type=flow_type,
        inputs=["context:user_input"],
        prompt_id="test_prompt",
        prompt_version="1.0.0",
        response_schema_id="analysis/custom_output",
        response_schema_version="1.0.0",
        toolset=mock_toolset,
        prompt_registry=mock_prompt_registry,
        schema_registry=mock_schema_registry,
        internal_event_client=mock_internal_event_client,
    )


class TestAgentComponentWithCustomSchema:
    """Test suite for AgentComponent with custom schema."""

    def test_agent_component_with_custom_schema_loads_schema(
        self,
        agent_component_with_custom_schema,
        mock_schema_registry,
    ):
        """Test that custom schema is loaded from registry."""
        # Access the method to trigger schema loading
        final_output_model = agent_component_with_custom_schema._get_final_output_model()

        # Verify schema registry was called
        mock_schema_registry.get.assert_called_once_with(
            "analysis/custom_output",
            "1.0.0",
        )

        # Verify a custom model was created
        assert final_output_model is not AgentFinalOutput
        assert final_output_model.tool_title == "custom_output_tool"

    def test_agent_component_without_custom_schema_uses_default(
        self,
        component_name,
        flow_id,
        flow_type,
        mock_toolset,
        mock_prompt_registry,
        mock_schema_registry,
        mock_internal_event_client,
    ):
        """Test that default AgentFinalOutput is used when no custom schema specified."""
        agent = AgentComponent(
            name=component_name,
            flow_id=flow_id,
            flow_type=flow_type,
            inputs=["context:user_input"],
            prompt_id="test_prompt",
            prompt_version="1.0.0",
            # No response_schema_id specified
            toolset=mock_toolset,
            prompt_registry=mock_prompt_registry,
            schema_registry=mock_schema_registry,
            internal_event_client=mock_internal_event_client,
        )

        final_output_model = agent._get_final_output_model()

        # Verify default model is used
        assert final_output_model is AgentFinalOutput
        # Verify schema registry was not called
        mock_schema_registry.get.assert_not_called()

    def test_attach_uses_custom_schema_in_tools(
        self,
        agent_component_with_custom_schema,
        mock_state_graph,
        mock_router,
        mock_prompt_registry,
        mock_toolset,
    ):
        """Test that custom schema model is included in tools list."""
        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.AgentNode"
            ) as mock_agent_node_cls,
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.ToolNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.FinalResponseNode"
            ),
        ):
            mock_agent_node_cls.return_value = Mock()

            agent_component_with_custom_schema.attach(mock_state_graph, mock_router)

            # Verify prompt registry was called with custom model in tools
            mock_prompt_registry.get.assert_called_once()
            call_kwargs = mock_prompt_registry.get.call_args[1]

            tools = call_kwargs["tools"]
            # Should have toolset.bindable + custom model
            assert len(tools) == len(mock_toolset.bindable) + 1
            # Last tool should be the custom model
            custom_model = tools[-1]
            assert custom_model.tool_title == "custom_output_tool"

    def test_attach_passes_custom_model_to_agent_node(
        self,
        agent_component_with_custom_schema,
        mock_state_graph,
        mock_router,
        component_name,
    ):
        """Test that custom model is passed to AgentNode."""
        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.AgentNode"
            ) as mock_agent_node_cls,
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.ToolNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.FinalResponseNode"
            ),
        ):
            mock_agent_node = Mock()
            mock_agent_node.name = f"{component_name}#agent"
            mock_agent_node_cls.return_value = mock_agent_node

            agent_component_with_custom_schema.attach(mock_state_graph, mock_router)

            # Verify AgentNode was created with custom model
            mock_agent_node_cls.assert_called_once()
            call_kwargs = mock_agent_node_cls.call_args[1]

            assert "final_output_model" in call_kwargs
            final_output_model = call_kwargs["final_output_model"]
            assert final_output_model.tool_title == "custom_output_tool"

    def test_attach_passes_custom_model_to_final_response_node(
        self,
        agent_component_with_custom_schema,
        mock_state_graph,
        mock_router,
        component_name,
    ):
        """Test that custom model is passed to FinalResponseNode."""
        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.AgentNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.ToolNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.FinalResponseNode"
            ) as mock_final_response_node_cls,
        ):
            mock_final_response_node = Mock()
            mock_final_response_node.name = f"{component_name}#final_response"
            mock_final_response_node_cls.return_value = mock_final_response_node

            agent_component_with_custom_schema.attach(mock_state_graph, mock_router)

            # Verify FinalResponseNode was created with custom model
            mock_final_response_node_cls.assert_called_once()
            call_kwargs = mock_final_response_node_cls.call_args[1]

            assert "final_output_model" in call_kwargs
            final_output_model = call_kwargs["final_output_model"]
            assert final_output_model.tool_title == "custom_output_tool"

    def test_routing_uses_custom_model_tool_title(
        self,
        agent_component_with_custom_schema,
        mock_state_graph,
        mock_router,
        base_flow_state,
        component_name,
    ):
        """Test that routing checks for custom model tool title."""
        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.AgentNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.ToolNode"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.component.FinalResponseNode"
            ),
        ):
            # Create state with custom tool call
            mock_message = Mock(spec=AIMessage)
            mock_message.tool_calls = [
                {
                    "name": "custom_output_tool",
                    "id": "call_1",
                    "args": {"summary": "Test", "score": 5},
                }
            ]

            state_with_custom_tool = base_flow_state.copy()
            state_with_custom_tool[FlowStateKeys.CONVERSATION_HISTORY] = {
                component_name: [mock_message]
            }

            agent_component_with_custom_schema.attach(mock_state_graph, mock_router)

            # Get the router function
            router_calls = mock_state_graph.add_conditional_edges.call_args_list
            agent_router_call = next(
                call
                for call in router_calls
                if call[0][0] == f"{component_name}#agent"
            )
            router_function = agent_router_call[0][1]

            # Test routing
            result = router_function(state_with_custom_tool)
            assert result == f"{component_name}#final_response"


class TestAgentNodeWithCustomSchema:
    """Test suite for AgentNode with custom schema validation."""

    @pytest.mark.asyncio
    async def test_agent_node_validates_with_custom_schema(
        self,
        flow_id,
        flow_type,
        component_name,
        inputs,
        mock_internal_event_client,
        base_flow_state,
        custom_schema,
    ):
        """Test that AgentNode validates responses against custom schema."""
        from duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node import (
            AgentNode,
        )
        from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model

        custom_model = json_schema_to_pydantic_model(custom_schema)

        # Create mock prompt
        mock_prompt = Mock()
        mock_prompt.model = Mock()
        mock_prompt.model.model_name = "test-model"
        mock_prompt.model_provider = "test-provider"

        # Create AI message with valid custom schema response
        mock_ai_message = Mock(spec=AIMessage)
        mock_ai_message.tool_calls = [
            {
                "name": "custom_output_tool",
                "id": "call_1",
                "args": {"summary": "Test summary", "score": 8},
            }
        ]
        mock_ai_message.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }
        mock_ai_message.response_metadata = {"stop_reason": "end_turn"}

        mock_prompt.ainvoke = Mock(return_value=mock_ai_message)

        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node.duo_workflow_metrics"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node.get_vars_from_state"
            ) as mock_get_vars,
        ):
            mock_get_vars.return_value = {}

            agent_node = AgentNode(
                flow_id=flow_id,
                flow_type=flow_type,
                name="test_agent",
                prompt=mock_prompt,
                inputs=inputs,
                component_name=component_name,
                internal_event_client=mock_internal_event_client,
                final_output_model=custom_model,
            )

            result = await agent_node.run(base_flow_state)

            # Verify successful validation
            assert FlowStateKeys.CONVERSATION_HISTORY in result
            assert component_name in result[FlowStateKeys.CONVERSATION_HISTORY]

    @pytest.mark.asyncio
    async def test_agent_node_rejects_invalid_custom_schema_response(
        self,
        flow_id,
        flow_type,
        component_name,
        inputs,
        mock_internal_event_client,
        base_flow_state,
        custom_schema,
    ):
        """Test that AgentNode rejects invalid custom schema responses."""
        from duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node import (
            AgentNode,
        )
        from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model

        custom_model = json_schema_to_pydantic_model(custom_schema)

        # Create mock prompt
        mock_prompt = Mock()
        mock_prompt.model = Mock()
        mock_prompt.model.model_name = "test-model"
        mock_prompt.model_provider = "test-provider"

        # Create AI message with INVALID custom schema response (missing required field)
        mock_ai_message_invalid = Mock(spec=AIMessage)
        mock_ai_message_invalid.tool_calls = [
            {
                "name": "custom_output_tool",
                "id": "call_1",
                "args": {"summary": "Test summary"},  # Missing required 'score'
            }
        ]
        mock_ai_message_invalid.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }
        mock_ai_message_invalid.response_metadata = {"stop_reason": "end_turn"}

        # Create valid message for retry
        mock_ai_message_valid = Mock(spec=AIMessage)
        mock_ai_message_valid.tool_calls = [
            {
                "name": "custom_output_tool",
                "id": "call_2",
                "args": {"summary": "Test summary", "score": 7},
            }
        ]
        mock_ai_message_valid.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }
        mock_ai_message_valid.response_metadata = {"stop_reason": "end_turn"}

        mock_prompt.ainvoke = Mock(
            side_effect=[mock_ai_message_invalid, mock_ai_message_valid]
        )

        with (
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node.duo_workflow_metrics"
            ),
            patch(
                "duo_workflow_service.agent_platform.v1.components.agent.nodes.agent_node.get_vars_from_state"
            ) as mock_get_vars,
        ):
            mock_get_vars.return_value = {}

            agent_node = AgentNode(
                flow_id=flow_id,
                flow_type=flow_type,
                name="test_agent",
                prompt=mock_prompt,
                inputs=inputs,
                component_name=component_name,
                internal_event_client=mock_internal_event_client,
                final_output_model=custom_model,
            )

            result = await agent_node.run(base_flow_state)

            # Verify retry happened
            assert mock_prompt.ainvoke.call_count == 2
            # Verify final result is valid
            assert FlowStateKeys.CONVERSATION_HISTORY in result


class TestFinalResponseNodeWithCustomSchema:
    """Test suite for FinalResponseNode with custom schema."""

    @pytest.mark.asyncio
    async def test_final_response_node_parses_custom_schema(
        self,
        component_name,
        ui_history,
        custom_schema,
    ):
        """Test that FinalResponseNode correctly parses custom schema responses."""
        from duo_workflow_service.agent_platform.v1.components.agent.nodes.final_response_node import (
            FinalResponseNode,
        )
        from duo_workflow_service.agent_platform.v1.state import IOKey
        from ai_gateway.schemas.schema_to_pydantic import json_schema_to_pydantic_model

        custom_model = json_schema_to_pydantic_model(custom_schema)

        # Create node with custom model
        node = FinalResponseNode(
            component_name=component_name,
            name=f"{component_name}#final_response",
            output=IOKey(target="context", subkeys=[component_name, "final_answer"]),
            ui_history=ui_history,
            final_output_model=custom_model,
        )

        # Create state with custom schema response
        mock_message = Mock(spec=AIMessage)
        mock_message.tool_calls = [
            {
                "name": "custom_output_tool",
                "id": "call_1",
                "args": {
                    "summary": "Code review complete",
                    "details": "Found 3 issues",
                    "score": 7,
                },
            }
        ]

        state = {
            FlowStateKeys.CONVERSATION_HISTORY: {component_name: [mock_message]},
            FlowStateKeys.CONTEXT: {},
        }

        result = await node.run(state)

        # Verify output contains parsed custom schema
        assert "context" in result
        output_data = result["context"][component_name]["final_answer"]
        assert output_data["summary"] == "Code review complete"
        assert output_data["details"] == "Found 3 issues"
        assert output_data["score"] == 7


class TestSchemaNotFoundError:
    """Test suite for schema not found error handling."""

    def test_schema_not_found_raises_error(
        self,
        component_name,
        flow_id,
        flow_type,
        mock_toolset,
        mock_prompt_registry,
        mock_internal_event_client,
    ):
        """Test that missing schema raises appropriate error."""
        mock_schema_registry = Mock()
        mock_schema_registry.get.side_effect = ValueError("Schema not found")

        agent = AgentComponent(
            name=component_name,
            flow_id=flow_id,
            flow_type=flow_type,
            inputs=["context:user_input"],
            prompt_id="test_prompt",
            response_schema_id="nonexistent/schema",
            response_schema_version="1.0.0",
            toolset=mock_toolset,
            prompt_registry=mock_prompt_registry,
            schema_registry=mock_schema_registry,
            internal_event_client=mock_internal_event_client,
        )

        # Attempting to get the model should raise an error
        with pytest.raises(ValueError, match="Schema not found"):
            agent._get_final_output_model()
