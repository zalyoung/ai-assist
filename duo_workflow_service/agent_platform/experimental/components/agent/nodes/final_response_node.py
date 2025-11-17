from typing import Optional, Type

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import BaseModel

from duo_workflow_service.agent_platform.experimental.components.agent.nodes.agent_node import (
    AgentFinalOutput,
)
from duo_workflow_service.agent_platform.experimental.components.agent.ui_log import (
    UILogEventsAgent,
)
from duo_workflow_service.agent_platform.experimental.state import (
    FlowState,
    FlowStateKeys,
    IOKey,
    create_nested_dict,
)
from duo_workflow_service.agent_platform.experimental.ui_log import (
    DefaultUILogWriter,
    UIHistory,
)

__all__ = ["FinalResponseNode"]


class FinalResponseNode:
    def __init__(
        self,
        *,
        component_name: str,
        name: str,
        output: Optional[IOKey],
        ui_history: UIHistory[DefaultUILogWriter, UILogEventsAgent],
        response_model: Type[BaseModel] = AgentFinalOutput,
    ):
        self._component_name = component_name
        self.name = name
        self._output = output
        self._ui_history = ui_history
        self._response_model = response_model

    async def run(self, state: FlowState) -> dict:
        history = state[FlowStateKeys.CONVERSATION_HISTORY].get(
            self._component_name, []
        )

        if not history:
            raise ValueError(f"No messages found for {self._component_name}")

        last_message = history[-1]

        if not isinstance(last_message, AIMessage):
            raise ValueError(
                f"The last message of {self._component_name} is not of type AIMessage"
            )

        if not last_message.tool_calls:
            raise ValueError(
                f"No tool calls found in the last message of {self._component_name}"
            )

        if len(last_message.tool_calls) > 1:
            raise ValueError(
                f"Too many tool calls found in the last message of {self._component_name}"
            )

        final_response_call = last_message.tool_calls[0]

        # Get the tool title from the response model
        tool_title = getattr(
            self._response_model,
            "tool_title",
            getattr(self._response_model.model_config, "title", "final_response_tool")
        )
        
        # Check if no final response tool call found
        if final_response_call["name"] != tool_title:
            raise ValueError(
                f"Final response tool call not found in the conversation history of {self._component_name}"
            )

        parsed_response = self._response_model(**final_response_call["args"])
        
        # Extract the final response - try 'final_response' field first, then any string field
        final_response_text = getattr(parsed_response, "final_response", None)
        if final_response_text is None:
            # Find the first string field in the model
            for field_name, field_value in parsed_response:
                if isinstance(field_value, str):
                    final_response_text = field_value
                    break
        
        self._ui_history.log.success(
            final_response_text or str(parsed_response),
            event=UILogEventsAgent.ON_AGENT_FINAL_ANSWER,
        )

        updates: dict = {
            **self._ui_history.pop_state_updates(),
            FlowStateKeys.CONVERSATION_HISTORY: {
                self._component_name: [
                    ToolMessage(content="", tool_call_id=final_response_call["id"])
                ]
            },
        }

        if self._output:
            # For output, use final_response field if available, otherwise use the whole model
            output_value = getattr(parsed_response, "final_response", None)
            if output_value is None:
                # If no final_response field, serialize the whole response
                output_value = parsed_response.model_dump_json()
            
            if self._output.subkeys is not None:
                updates[self._output.target] = create_nested_dict(
                    self._output.subkeys, output_value
                )
            else:
                updates[self._output.target] = output_value

        return updates
