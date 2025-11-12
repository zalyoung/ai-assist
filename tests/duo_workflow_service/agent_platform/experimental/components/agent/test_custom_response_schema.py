import pytest
from unittest.mock import Mock, AsyncMock, MagicMock
from langchain_core.messages import AIMessage

from ai_gateway.schemas.registry import LocalSchemaRegistry
from ai_gateway.schemas.utils import json_schema_to_pydantic_model
from duo_workflow_service.agent_platform.experimental.components.agent.component import (
    AgentComponent,
)
from duo_workflow_service.agent_platform.experimental.components.agent.nodes import (
    AgentFinalOutput,
)
from duo_workflow_service.tools.toolset import Toolset


@pytest.fixture
def schema_registry():
    """Create a schema registry for testing."""
    return LocalSchemaRegistry()


@pytest.fixture
def mock_prompt_registry():
    """Create a mock prompt registry."""
    mock_registry = Mock()
    mock_prompt = Mock()
    mock_prompt.model = Mock()
    mock_prompt.model.model_name = "test-model"
    mock_prompt.model_provider = "test-provider"
    mock_prompt.ainvoke = AsyncMock()
    mock_registry.get.return_value = mock_prompt
    return mock_registry


@pytest.fixture
def mock_internal_event_client():
    """Create a mock internal event client."""
    return Mock()


@pytest.fixture
def basic_toolset():
    """Create a basic toolset for testing."""
    toolset = Mock(spec=Toolset)
    toolset.bindable = []
    return toolset


class TestAgentComponentCustomResponseSchema:
    def test_component_with_custom_schema_id(
        self, schema_registry, mock_prompt_registry, mock_internal_event_client, basic_toolset
    ):
        """Test AgentComponent with custom response_schema_id."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            prompt_version="1.0.0",
            response_schema_id="general/structured_response",
            response_schema_version="^1.0.0",
            toolset=basic_toolset,
            flow_id="test-flow",
            flow_type="test",
        )
        
        component.prompt_registry = mock_prompt_registry
        component.schema_registry = schema_registry
        component.internal_event_client = mock_internal_event_client
        
        # Verify component has schema parameters
        assert component.response_schema_id == "general/structured_response"
        assert component.response_schema_version == "^1.0.0"
    
    def test_component_without_custom_schema(
        self, mock_prompt_registry, mock_internal_event_client, basic_toolset
    ):
        """Test AgentComponent without custom schema (backward compatibility)."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            prompt_version="1.0.0",
            toolset=basic_toolset,
            flow_id="test-flow",
            flow_type="test",
        )
        
        component.prompt_registry = mock_prompt_registry
        component.internal_event_client = mock_internal_event_client
        
        # Verify component works without schema parameters
        assert component.response_schema_id is None
        assert component.response_schema_version is None
    
    def test_attach_with_custom_schema(
        self, schema_registry, mock_prompt_registry, mock_internal_event_client, basic_toolset
    ):
        """Test attach method with custom schema."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            prompt_version="1.0.0",
            response_schema_id="general/structured_response",
            response_schema_version="^1.0.0",
            toolset=basic_toolset,
            flow_id="test-flow",
            flow_type="test",
        )
        
        component.prompt_registry = mock_prompt_registry
        component.schema_registry = schema_registry
        component.internal_event_client = mock_internal_event_client
        
        # Create mock graph and router
        mock_graph = Mock()
        mock_router = Mock()
        mock_router.route = Mock()
        
        # Call attach
        component.attach(mock_graph, mock_router)
        
        # Verify prompt registry was called with custom response model
        assert mock_prompt_registry.get.called
        call_args = mock_prompt_registry.get.call_args
        tools = call_args[1]["tools"]
        
        # The last tool should be the custom response model, not AgentFinalOutput
        assert len(tools) > 0
        # The custom model should have the title from the schema
        custom_model = tools[-1]
        assert custom_model != AgentFinalOutput
    
    def test_attach_without_custom_schema(
        self, mock_prompt_registry, mock_internal_event_client, basic_toolset
    ):
        """Test attach method without custom schema (backward compatibility)."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            prompt_version="1.0.0",
            toolset=basic_toolset,
            flow_id="test-flow",
            flow_type="test",
        )
        
        component.prompt_registry = mock_prompt_registry
        component.internal_event_client = mock_internal_event_client
        
        # Create mock graph and router
        mock_graph = Mock()
        mock_router = Mock()
        mock_router.route = Mock()
        
        # Call attach
        component.attach(mock_graph, mock_router)
        
        # Verify prompt registry was called with default AgentFinalOutput
        assert mock_prompt_registry.get.called
        call_args = mock_prompt_registry.get.call_args
        tools = call_args[1]["tools"]
        
        # The last tool should be AgentFinalOutput
        assert len(tools) > 0
        assert tools[-1] == AgentFinalOutput
    
    def test_custom_schema_validation(self, schema_registry):
        """Test that custom schema is properly validated."""
        # Get the schema
        schema = schema_registry.get(
            "general/structured_response",
            "^1.0.0"
        )
        
        # Convert to Pydantic model
        Model = json_schema_to_pydantic_model(schema)
        
        # Test valid instance
        instance = Model(final_response="Test response")
        assert instance.final_response == "Test response"
        
        # Test invalid instance (missing required field)
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            Model()
    
    def test_error_handling_invalid_schema_id(
        self, schema_registry, mock_prompt_registry, mock_internal_event_client, basic_toolset
    ):
        """Test error handling for invalid schema ID."""
        component = AgentComponent(
            name="test_agent",
            prompt_id="test/prompt",
            prompt_version="1.0.0",
            response_schema_id="nonexistent/schema",
            response_schema_version="^1.0.0",
            toolset=basic_toolset,
            flow_id="test-flow",
            flow_type="test",
        )
        
        component.prompt_registry = mock_prompt_registry
        component.schema_registry = schema_registry
        component.internal_event_client = mock_internal_event_client
        
        # Create mock graph and router
        mock_graph = Mock()
        mock_router = Mock()
        
        # Should raise error when trying to attach with invalid schema
        with pytest.raises(ValueError, match="Failed to load schema definition"):
            component.attach(mock_graph, mock_router)
    
    def test_code_review_schema_integration(self, schema_registry):
        """Test integration with code review schema."""
        # Get the code review schema
        schema = schema_registry.get(
            "analysis/code_review_output",
            "^1.0.0"
        )
        
        # Convert to Pydantic model
        Model = json_schema_to_pydantic_model(schema)
        
        # Test creating an instance
        instance = Model(
            summary="Code review complete",
            issues_found=[
                {
                    "severity": "high",
                    "description": "Security vulnerability",
                    "file_path": "src/auth.py",
                    "line_number": 123
                }
            ],
            recommendations=["Fix security issue", "Add tests"],
            overall_score=6
        )
        
        assert instance.summary == "Code review complete"
        assert len(instance.issues_found) == 1
        assert instance.issues_found[0].severity == "high"
        assert instance.overall_score == 6
