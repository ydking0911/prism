import json
from collections.abc import Callable

import anthropic
import httpx2
import pytest

from prism.infrastructure.llm import ClaudeLanguageModel, LanguageModelError

_KEY = "test-key-not-real"
_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["facts"],
    "properties": {"facts": {"type": "array", "items": {"type": "string"}}},
}

Handler = Callable[[httpx2.Request], httpx2.Response]


def _model(handler: Handler) -> ClaudeLanguageModel:
    client = anthropic.AsyncAnthropic(
        api_key=_KEY,
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return ClaudeLanguageModel(client=client, model="claude-test")


def _message(
    *, content: list[dict[str, object]], stop_reason: str = "end_turn", **extra: object
) -> httpx2.Response:
    body = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-test",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    } | extra
    return httpx2.Response(200, json=body)


def _text(text: str) -> dict[str, object]:
    return {"type": "text", "text": text}


async def _generate(handler: Handler) -> object:
    return await _model(handler).generate_json(system="규칙", prompt="원문", schema=_SCHEMA)


async def test_스키마와_거절_대비_설정을_담아_요청하고_JSON_객체를_돌려준다() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        thinking = {"type": "thinking", "thinking": "", "signature": "s"}
        return _message(content=[thinking, _text('{"facts": ["가"]}')])

    assert await _generate(handler) == {"facts": ["가"]}

    request = seen[0]
    assert request.url.path == "/v1/messages"
    assert request.headers["Authorization"] == f"Bearer {_KEY}"
    assert "server-side-fallback-2026-07-01" in request.headers["anthropic-beta"]
    assert json.loads(request.content) == {
        "model": "claude-test",
        "max_tokens": 16000,
        "fallbacks": "default",
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": "high", "format": {"type": "json_schema", "schema": _SCHEMA}},
        "system": "규칙",
        "messages": [{"role": "user", "content": "원문"}],
    }


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (
            _message(
                content=[],
                stop_reason="refusal",
                stop_details={"type": "refusal", "category": "cyber", "explanation": None},
            ),
            "거절",
        ),
        (_message(content=[_text('{"facts": [')], stop_reason="max_tokens"), "잘렸다"),
        (_message(content=[]), "본문이 없다"),
        (_message(content=[_text("사실 목록입니다")]), "JSON이 아니다"),
        (_message(content=[_text("[]")]), "객체가 아니다"),
        (
            httpx2.Response(
                401,
                json={
                    "type": "error",
                    "error": {"type": "authentication_error", "message": "invalid x-api-key"},
                },
            ),
            "401",
        ),
    ],
)
async def test_쓸_수_없는_응답은_오류로_알리고_키를_드러내지_않는다(
    response: httpx2.Response, expected: str
) -> None:
    with pytest.raises(LanguageModelError) as error_info:
        await _generate(lambda request: response)

    assert expected in str(error_info.value)
    assert _KEY not in str(error_info.value)


async def test_연결하지_못하면_오류로_알린다() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("연결 실패", request=request)

    with pytest.raises(LanguageModelError, match="연결하지 못했다"):
        await _generate(handler)
