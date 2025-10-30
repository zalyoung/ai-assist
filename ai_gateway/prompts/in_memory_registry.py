from typing import Any, Optional

from langchain_core.tools import BaseTool

from ai_gateway.model_metadata import TypeModelMetadata
from ai_gateway.prompts.base import BasePromptRegistry, Prompt
from ai_gateway.prompts.config import ModelClassProvider, ModelConfig, PromptConfig
from ai_gateway.prompts.registry import LocalPromptRegistry


class InMemoryPromptRegistry(BasePromptRegistry):
    """Registry for flow-local prompts defined inline within flow YAML configurations.

    This registry enables flows to define prompts locally within their YAML config
    rather than requiring separate prompt definition files. It provides automatic
    routing between local (in-memory) and remote (repo-based) prompts based on
    whether prompt_version is provided.

    Routing Logic:
        - prompt_version=None: Use local prompts from flow YAML
        - prompt_version="^1.0.0": Delegate to shared file-based registry

    Example Flow YAML:
        prompts:
            - prompt_id: "my_local_prompt"
            model: {...}
            prompt_template:
                system: "You are a helpful assistant"
                user: "Task: {{goal}}"
    """

    _DEFAULT_VERSION = None

    def __init__(self, shared_registry: LocalPromptRegistry):
        # Shared singleton to avoid duplication
        self.shared_registry = shared_registry
        self._raw_prompt_data: dict[str, dict] = {}
        # Abstract attributes from shared registry
        self.internal_event_client = shared_registry.internal_event_client
        self.model_limits = shared_registry.model_limits

    def register_prompt(self, prompt_id: str, prompt_data: dict) -> None:
        """Register a prompt from flow yaml data.

        Args:
            prompt_id: The prompt identifier from flow yaml
            prompt_data: Raw prompt dict from flow yaml (contains model, prompt_template, etc.)
        """
        self._raw_prompt_data[prompt_id] = prompt_data

    def _process_prompt_data(self, prompt_id: str) -> dict:
        """Process raw prompt data and resolve config_file references."""
        raw_data = self._raw_prompt_data.get(prompt_id)
        if not raw_data:
            raise ValueError(f"Local prompt not found: {prompt_id}")

        return raw_data

    def _get_in_memory_prompt(
        self,
        prompt_id: str,
        model_metadata: Optional[TypeModelMetadata] = None,
        tools: Optional[list[BaseTool]] = None,
        tool_choice: Optional[str] = None,
        **kwargs: Any,
    ) -> Prompt:
        """Retrieve and instantiate a local prompt from in-memory storage.

        Converts flow YAML prompt data to PromptConfig format and creates a Prompt instance with the appropriate model
        factory.
        """
        raw_data = self._process_prompt_data(prompt_id)
        prompt_params = raw_data.get("params")

        # When model_metadata is provided, completely ignore Rails model params and use model_metadata params
        if model_metadata:
            llm_params = (
                model_metadata.llm_definition_params
                if model_metadata.llm_definition_params
                else {}
            )

            # Determine model_class_provider from model_metadata
            # Priority:
            # 1. model_class_provider explicitly set in llm_definition_params
            # 2. custom_llm_provider == "vertex_ai" → use LITE_LLM
            # 3. model == "amazon_q" → use AMAZON_Q
            # 4. Otherwise → fallback to LITE_LLM
            model_class_provider = llm_params.get("model_class_provider")

            if not model_class_provider:
                custom_llm_provider = llm_params.get("custom_llm_provider")
                model_name = llm_params.get("model")

                if custom_llm_provider == "vertex_ai":
                    model_class_provider = ModelClassProvider.LITE_LLM
                    prompt_params = {
                        **(prompt_params or {}),
                        "vertex_location": "global",
                    }
                elif model_name == "amazon_q":
                    model_class_provider = ModelClassProvider.AMAZON_Q
                else:
                    model_class_provider = ModelClassProvider.LITE_LLM

            model_params = llm_params.copy()
            model_params["model_class_provider"] = model_class_provider
            model_config = ModelConfig(params=model_params)  # type: ignore[arg-type]
        else:
            # Fall back to Rails params when model_metadata is not provided
            model_class_provider = (
                raw_data["model"].get("params", {}).get("model_class_provider")
            )
            model_config = ModelConfig(**raw_data["model"])

        prompt_config = PromptConfig(
            name=prompt_id,
            model=model_config,
            unit_primitives=raw_data.get("unit_primitives", []),
            prompt_template=raw_data["prompt_template"],
            params=prompt_params,
        )

        model_factory = self.shared_registry.model_factories.get(
            model_class_provider, None
        )

        if not model_factory:
            raise ValueError(
                f"unrecognized model class provider `{model_class_provider}`."
            )

        return Prompt(
            model_factory=model_factory,
            config=prompt_config,
            model_metadata=model_metadata,
            disable_streaming=self.shared_registry.disable_streaming,
            tools=tools,
            tool_choice=tool_choice,
            **kwargs,
        )

    def get(
        self,
        prompt_id: str,
        prompt_version: Optional[str],
        model_metadata: Optional[TypeModelMetadata] = None,
        tools: Optional[list[BaseTool]] = None,
        tool_choice: Optional[str] = None,  # auto, any, <tool name>. By default, auto.
        **kwargs: Any,
    ) -> Prompt:
        if not prompt_version:
            return self._get_in_memory_prompt(
                prompt_id,
                model_metadata,
                tools,
                tool_choice,
                **kwargs,
            )
        return self.shared_registry.get(
            prompt_id,
            prompt_version,
            model_metadata,
            tools,
            tool_choice,
            **kwargs,
        )
