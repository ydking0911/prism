"""Claude Messages API 어댑터. https://platform.claude.com/docs/en/api/messages"""

import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import anthropic

# 응답 한 번의 출력 상한. 넘치면 잘린 JSON이 오므로 오류로 처리한다.
_MAX_TOKENS = 16000
# 모델이 정책상 거절하면 API가 권장 모델로 같은 요청을 다시 돌린다.
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LanguageModelError(Exception):
    """LLM 호출 실패. 메시지에 API 키를 넣지 않는다."""


class ClaudeLanguageModel:
    def __init__(self, *, client: anthropic.AsyncAnthropic, model: str) -> None:
        self._client = client
        self._model = model

    async def generate_json(
        self, *, system: str, prompt: str, schema: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        try:
            response = await self._client.beta.messages.create(
                model=self._model,
                max_tokens=_MAX_TOKENS,
                betas=[_FALLBACK_BETA],
                fallbacks="default",
                thinking={"type": "adaptive"},
                output_config={
                    "effort": "high",
                    "format": {"type": "json_schema", "schema": dict(schema)},
                },
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APIStatusError as error:
            raise LanguageModelError(
                f"Claude가 {error.status_code}로 응답했다: {error.message}"
            ) from None
        except anthropic.APIConnectionError as error:
            raise LanguageModelError(f"Claude에 연결하지 못했다: {type(error).__name__}") from None

        if response.stop_reason == "refusal":
            category = response.stop_details.category if response.stop_details else None
            raise LanguageModelError(f"Claude가 요청을 거절했다 (분류: {category or '없음'})")
        if response.stop_reason == "max_tokens":
            raise LanguageModelError(f"응답이 출력 상한 {_MAX_TOKENS} 토큰에서 잘렸다")

        text = next((block.text for block in response.content if block.type == "text"), None)
        if text is None:
            raise LanguageModelError("Claude 응답에 본문이 없다")
        try:
            parsed = json.loads(text)
        except ValueError:
            raise LanguageModelError("Claude 응답이 JSON이 아니다") from None
        if not isinstance(parsed, dict):
            raise LanguageModelError("Claude 응답이 JSON 객체가 아니다")
        return parsed


@asynccontextmanager
async def open_claude_model(
    *, api_key: str, model: str, timeout_seconds: float
) -> AsyncIterator[ClaudeLanguageModel]:
    """연결을 열어 모델을 내주고, 블록을 벗어나면 닫는다."""
    async with anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout_seconds) as client:
        yield ClaudeLanguageModel(client=client, model=model)
