"""Provider-neutral LLM access through LiteLLM."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Literal

import litellm
from json_repair import repair_json
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatMessage(BaseModel):
    """Minimal provider-neutral chat message."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str | list[dict[str, object]]


class LLMSettings(BaseSettings):
    """LLM configuration loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_prefix="MEDCURIO_LLM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    model: str = "huggingface/Qwen/Qwen3.5-9B"
    api_base: str | None = None
    api_key: SecretStr | None = None
    temperature: float = 0.7
    timeout_seconds: float = 180.0
    max_tokens: int = 16384


class LLMResponse(BaseModel):
    """Small stable response object independent of any provider SDK."""

    model_config = ConfigDict(extra="forbid")

    content: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    json_repaired: bool = False
    raw_content: str | None = None


class LiteLLMClient:
    """Application boundary around LiteLLM's multi-provider completion API."""

    def __init__(self, settings: LLMSettings | None = None) -> None:
        self.settings = settings or LLMSettings()

    def complete(
        self,
        messages: Sequence[ChatMessage],
        response_model: type[BaseModel] | None = None,
        *,
        validate_response: bool = True,
    ) -> LLMResponse:
        """Return one non-streaming completion using the configured provider."""

        request_messages = [message.model_dump(mode="json") for message in messages]
        is_anthropic = self.settings.model.startswith(("anthropic/", "claude-"))
        kwargs = self._request_kwargs(request_messages)
        if response_model is not None:
            self._add_response_schema(kwargs, request_messages, response_model, is_anthropic)

        response = litellm.completion(**kwargs)
        content = response.choices[0].message.content
        if not isinstance(content, str) or not content.strip():
            raise ValueError("LLM returned an empty or non-text response")
        raw_content = content
        json_repaired = False
        if response_model is not None and is_anthropic:
            content, json_repaired = _prepare_anthropic_json(
                content, response_model, validate_response
            )

        usage = response.usage
        return LLMResponse(
            content=content,
            model=str(response.model or self.settings.model),
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            json_repaired=json_repaired,
            raw_content=raw_content,
        )

    def _request_kwargs(self, request_messages: list[dict[str, object]]) -> dict[str, object]:
        kwargs: dict[str, object] = {
            "model": self.settings.model,
            "messages": request_messages,
            "temperature": self.settings.temperature,
            "timeout": self.settings.timeout_seconds,
            "max_tokens": self.settings.max_tokens,
        }
        if self.settings.model.startswith("huggingface/Qwen/"):
            kwargs.update(
                {
                    "top_p": 0.8,
                    "presence_penalty": 1.5,
                    "extra_body": {
                        "top_k": 20,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                }
            )
        if self.settings.api_base:
            kwargs["api_base"] = self.settings.api_base
        if self.settings.api_key:
            kwargs["api_key"] = self.settings.api_key.get_secret_value()
        return kwargs

    @staticmethod
    def _add_response_schema(
        kwargs: dict[str, object],
        request_messages: list[dict[str, object]],
        response_model: type[BaseModel],
        is_anthropic: bool,
    ) -> None:
        schema = response_model.model_json_schema()
        if not is_anthropic:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": response_model.__name__, "strict": True, "schema": schema},
            }
            return
        system_content = request_messages[0]["content"]
        if not isinstance(system_content, str):
            raise TypeError("The system message must contain text")
        request_messages[0]["content"] = (
            system_content + "\n\nReturn one JSON object conforming exactly to this JSON Schema. "
            "Do not use Markdown fences or add commentary:\n"
            + json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
        )


def _prepare_anthropic_json(
    content: str, response_model: type[BaseModel], validate_response: bool
) -> tuple[str, bool]:
    try:
        content = _extract_json(content)
    except ValueError:
        if validate_response:
            raise
    if validate_response:
        return _validate_or_repair(content, response_model)
    return _repair_invalid_json(content)


def _validate_or_repair(content: str, response_model: type[BaseModel]) -> tuple[str, bool]:
    try:
        parsed = response_model.model_validate_json(content)
        return parsed.model_dump_json(), False
    except ValidationError as error:
        if not any(item["type"] == "json_invalid" for item in error.errors()):
            raise
        repaired = repair_json(content, ensure_ascii=False)
        if not isinstance(repaired, str):
            raise TypeError("JSON repair did not return text") from error
        return response_model.model_validate_json(repaired).model_dump_json(), True


def _repair_invalid_json(content: str) -> tuple[str, bool]:
    try:
        json.loads(content)
        return content, False
    except json.JSONDecodeError:
        repaired = repair_json(content, ensure_ascii=False)
    if not isinstance(repaired, str):
        return content, False
    try:
        json.loads(repaired)
    except json.JSONDecodeError:
        return content, False
    return repaired, True


def _extract_json(content: str) -> str:
    """Extract a JSON object from an otherwise well-formed model response."""

    stripped = content.strip()
    if stripped.startswith("```"):
        first_newline = stripped.find("\n")
        if first_newline != -1:
            stripped = stripped[first_newline + 1 :]
        if stripped.endswith("```"):
            stripped = stripped[:-3].rstrip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end < start:
        raise ValueError("LLM response did not contain a JSON object")
    return stripped[start : end + 1]
