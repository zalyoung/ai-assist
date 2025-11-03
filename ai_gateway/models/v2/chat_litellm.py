from __future__ import annotations

from typing import (
    Any,
    AsyncIterator,
    Callable,
    Iterator,
    List,
    Literal,
    Optional,
    Sequence,
    Type,
    Union,
)

from langchain_community.chat_models.litellm import ChatLiteLLM as _LChatLiteLLM
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGenerationChunk
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import BaseModel

__all__ = ["ChatLiteLLM"]


class ChatLiteLLM(_LChatLiteLLM):
    """A wrapper around `langchain_community.chat_models.litellm.ChatLiteLLM` that adds custom stream_options
    and normalises tool_choice semantics."""

    def _resolve_provider(self, kwargs: dict[str, Any]) -> Optional[str]:
        return (
            kwargs.get("custom_llm_provider")
            or getattr(self, "model_kwargs", {}).get("custom_llm_provider")
            or getattr(self, "custom_llm_provider", None)
        )

    def _normalize_tool_choice(
        self, tool_choice: Optional[Union[dict, str, bool]], kwargs: dict[str, Any]
    ) -> Optional[Union[dict, str, bool]]:
        if tool_choice != "any":
            return tool_choice

        provider = self._resolve_provider(kwargs) or ""
        provider = provider.lower()

        if provider in {"bedrock", "azure"}:
            return "required"

        return "any"

    def _normalized_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        """Ensure provider-appropriate behaviour for tool_choice."""
        normalized_choice = self._normalize_tool_choice(
            kwargs.get("tool_choice"), kwargs
        )
        if normalized_choice != kwargs.get("tool_choice"):
            kwargs = {**kwargs, "tool_choice": normalized_choice}
        return kwargs

    def bind_tools(
        self,
        tools: Sequence[
            Union[dict[str, Any], Type[BaseModel], Callable[..., Any], BaseTool]
        ],
        tool_choice: Optional[
            Union[dict, str, Literal["auto", "none", "required", "any"], bool]
        ] = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, BaseMessage]:
        normalized_choice = self._normalize_tool_choice(tool_choice, kwargs)
        return super().bind_tools(tools, tool_choice=normalized_choice, **kwargs)

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        kwargs = self._normalized_kwargs(kwargs)
        return super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        kwargs = self._normalized_kwargs(kwargs)

        # Always include usage metrics when streaming. See https://docs.litellm.ai/docs/completion/usage#streaming-usage
        # Respect other possible values that may have been passed.
        kwargs["stream_options"] = {
            **kwargs.get("stream_options", {}),
            "include_usage": True,
        }

        async for chunk in super()._astream(
            messages=messages, stop=stop, run_manager=run_manager, **kwargs
        ):
            yield chunk
