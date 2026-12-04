from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from prism.application.extract_facts import (
    OUTPUT_SCHEMA,
    build_facts,
    build_prompt,
    build_system_prompt,
    extract_facts,
)
from prism.domain.chunk import SourceRecord
from prism.domain.fact import Fact, FactSchema
from prism.infrastructure.topic_pack import load_common_records, load_fact_schema, load_incident

_INCIDENT_ID = "INC-0123"
_LOG = "log:api-gw/2026-12-01T14:02"
_LOG_LINE = (
    "14:02:11 ERROR api-gw-03 SessionValidationError: missing kid header "
    "upstream=login-svc status=5xx ratio=0.18 count=1240"
)
_TICKET_START = "ticket:OPS-4411#c1"
_RECOVERED = "alert:login-recovered/2026-12-01T14:41"
_RECOVERED_LINE = "[RESOLVED] login-api 5xx ratio back to normal"


@pytest.fixture(scope="module")
def schema(repo_root: Path) -> FactSchema:
    return load_fact_schema(repo_root / "topic_packs" / "incident")


@pytest.fixture(scope="module")
def records(repo_root: Path) -> list[SourceRecord]:
    pack_dir = repo_root / "topic_packs" / "incident"
    return load_incident(pack_dir, _INCIDENT_ID)[1] + load_common_records(pack_dir)


def _value(key: str, v: object, source_ref: str, excerpt: str) -> dict[str, object]:
    return {"key": key, "v": v, "source_ref": source_ref, "excerpt": excerpt}


def _candidate(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "type": "follow_up",
        "statement": "세션 검증 변경에 하위 호환 테스트를 추가해야 함",
        "confidence": 0.8,
        "sources": [
            {
                "source_ref": "ticket:OPS-4411#c8",
                "excerpt": "세션 검증 변경에 하위 호환 테스트 추가 필요.",
            }
        ],
        "values": [],
        "related": [],
    }
    return fields | overrides


def _impact_scope() -> dict[str, object]:
    """장애 시작 시각을 로그는 14:02, 티켓은 14:05로 적었다."""
    return _candidate(
        type="impact_scope",
        statement="로그인 API 요청 일부가 서버 오류로 실패함",
        confidence=0.91,
        sources=[{"source_ref": _LOG, "excerpt": _LOG_LINE}],
        values=[
            _value(
                "start",
                "2026-12-01T14:05:00+09:00",
                _TICKET_START,
                "14:05부터 로그인 오류가 발생하고 있습니다.",
            ),
            _value("start", "2026-12-01T14:02:00+09:00", _LOG, _LOG_LINE),
            _value("end", "2026-12-01T14:41:00+09:00", _RECOVERED, _RECOVERED_LINE),
            _value("error_rate", 0.18, _LOG, _LOG_LINE),
            _value("error_class", "5xx", _LOG, _LOG_LINE),
        ],
    )


def _build(
    schema: FactSchema, records: list[SourceRecord], *candidates: object
) -> tuple[list[Fact], list[tuple[int, str | None]]]:
    facts, rejections = build_facts(_INCIDENT_ID, {"facts": list(candidates)}, schema, records)
    return facts, [(rejection.index, rejection.key) for rejection in rejections]


def test_출처가_다르게_말한_값은_우선순위로_확정하고_충돌로_남긴다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    facts, rejected = _build(schema, records, _impact_scope())

    assert rejected == []
    fact = facts[0]
    assert fact.values["start"].v == "2026-12-01T14:02:00+09:00"
    assert [
        (conflict.key, conflict.v, conflict.source_ref, conflict.adopted_source_ref)
        for conflict in fact.conflicts
    ] == [("start", "2026-12-01T14:05:00+09:00", _TICKET_START, _LOG)]
    assert fact.conflicts[0].excerpt == "14:05부터 로그인 오류가 발생하고 있습니다."
    # 채택되지 않은 출처는 근거에 넣지 않는다.
    assert [source.source_ref for source in fact.sources] == [_LOG, _RECOVERED]


def test_다르게_말하기만_한_출처는_LLM이_근거로_적어도_근거에서_뺀다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    candidate = _impact_scope()
    candidate["sources"] = [
        {"source_ref": _LOG, "excerpt": _LOG_LINE},
        {"source_ref": _TICKET_START, "excerpt": "14:05부터 로그인 오류가 발생하고 있습니다."},
    ]

    fact = _build(schema, records, candidate)[0][0]

    assert [source.source_ref for source in fact.sources] == [_LOG, _RECOVERED]
    assert [conflict.source_ref for conflict in fact.conflicts] == [_TICKET_START]


def test_공개_등급은_스키마_표를_그대로_쓴다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    candidate = _impact_scope() | {"visibility": "internal"}

    fact = _build(schema, records, candidate)[0][0]

    spec = schema.fact_types["impact_scope"]
    assert fact.visibility == spec.visibility == "public"
    assert {key: value.visibility for key, value in fact.values.items()} == {
        key: spec.values[key].visibility for key in fact.values
    }
    assert fact.values["error_rate"].visibility == "internal"
    assert fact.values["start"].visibility == "public"


def test_지속_시간은_확정된_두_시각으로_계산한다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    fact = _build(schema, records, _impact_scope())[0][0]

    assert fact.values["duration"].v == 39
    assert fact.values["duration"].kind == "duration"


def test_LLM이_계산한_지속_시간은_받지_않는다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    candidate = _impact_scope()
    candidate["values"] = [_value("duration", 36, _LOG, _LOG_LINE)]

    facts, rejected = _build(schema, records, candidate)

    assert rejected == [(0, "duration")]
    assert "duration" not in facts[0].values


def test_count의_단위는_스키마에서_가져온다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    candidate = _candidate(
        type="evidence",
        statement="세션 검증 실패 예외가 게이트웨이 로그에 반복 기록됨",
        sources=[],
        values=[
            _value("count", 1240, _LOG, _LOG_LINE),
            _value("host", "api-gw-03", _LOG, _LOG_LINE),
        ],
    )

    fact = _build(schema, records, candidate)[0][0]

    assert (fact.values["count"].v, fact.values["count"].unit) == (1240, "건")
    assert fact.values["host"].unit is None
    # 값의 출처는 statement 의 근거가 없어도 Fact의 근거가 된다.
    assert [source.source_ref for source in fact.sources] == [_LOG]


@pytest.mark.parametrize(
    "value",
    [
        _value("error_rate", 0.25, _LOG, _LOG_LINE),
        _value("error_rate", 18, _LOG, _LOG_LINE),
        _value("error_rate", 0.18, _LOG, "원문에 없는 문장"),
        _value("error_rate", 0.18, "log:없는-원문", _LOG_LINE),
        _value("severity", "high", _LOG, _LOG_LINE),
        _value("start", "14:02", _LOG, _LOG_LINE),
    ],
)
def test_근거가_없거나_형식이_틀린_값은_그_값만_버린다(
    schema: FactSchema, records: list[SourceRecord], value: dict[str, object]
) -> None:
    candidate = _impact_scope()
    candidate["values"] = [value]

    facts, rejected = _build(schema, records, candidate)

    assert rejected == [(0, value["key"])]
    assert facts[0].values == {}


@pytest.mark.parametrize(
    "overrides",
    [
        {"type": "rumor"},
        {"statement": "오류가 1240건 발생함"},
        {"statement": ""},
        {"confidence": 1.5},
        {"confidence": "high"},
        {"sources": [{"source_ref": "ticket:OPS-4411#c8", "excerpt": "지어낸 발췌"}]},
        {"sources": [{"source_ref": "ticket:없음", "excerpt": "세션 검증"}]},
        {"sources": []},
    ],
)
def test_규칙에_어긋난_Fact는_저장하지_않는다(
    schema: FactSchema, records: list[SourceRecord], overrides: dict[str, object]
) -> None:
    facts, rejected = _build(schema, records, _candidate(**overrides), "객체가 아님")

    assert facts == []
    assert rejected == [(0, None), (1, None)]


def test_ID는_남은_Fact에_순서대로_붙이고_관련_Fact를_ID로_바꾼다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    facts, _ = _build(
        schema,
        records,
        _candidate(related=[1, 2, 2, 0, 9]),
        _candidate(type="rumor"),
        _impact_scope() | {"related": [0, 1]},
    )

    assert [fact.fact_id for fact in facts] == ["F-INC0123-01", "F-INC0123-02"]
    assert facts[0].related_fact_ids == ("F-INC0123-02",)
    assert facts[1].related_fact_ids == ("F-INC0123-01",)


def test_facts_배열이_없는_응답은_거부한다(schema: FactSchema, records: list[SourceRecord]) -> None:
    with pytest.raises(ValueError):
        build_facts(_INCIDENT_ID, {"result": []}, schema, records)


def test_프롬프트에는_유형_표와_원문이_들어가고_계산하는_값은_빠진다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    system = build_system_prompt(schema)
    prompt = build_prompt(records)

    assert all(f"- {name}:" in system for name in schema.fact_types)
    assert "error_rate(percent)" in system
    assert "duration(duration)" not in system
    assert all(record.source_ref in prompt and record.content in prompt for record in records)
    assert "[기록 시각] 없음" in prompt


class _Model:
    def __init__(self, response: Mapping[str, Any]) -> None:
        self._response = response
        self.calls: list[tuple[str, str, Mapping[str, Any]]] = []

    async def generate_json(
        self, *, system: str, prompt: str, schema: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        self.calls.append((system, prompt, schema))
        return self._response


class _Chunks:
    def __init__(self, records: list[SourceRecord]) -> None:
        self._records = records

    async def replace_scope(self, incident_id: str | None, chunks: list[Any]) -> int:
        raise AssertionError("추출은 chunk를 바꾸지 않는다")

    async def list_for_incident(self, incident_id: str) -> list[SourceRecord]:
        return self._records


class _Facts:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[Fact]]] = []

    async def replace_incident(self, incident_id: str, facts: list[Fact]) -> int:
        self.calls.append((incident_id, facts))
        return 3


async def test_추출한_Fact로_그_장애의_Fact를_바꾸고_결과를_알린다(
    schema: FactSchema, records: list[SourceRecord]
) -> None:
    model = _Model({"facts": [_impact_scope(), _candidate(type="rumor"), _candidate()]})
    facts = _Facts()

    result = await extract_facts(
        incident_id=_INCIDENT_ID,
        schema=schema,
        model=model,
        chunks=_Chunks(records),
        facts=facts,
    )

    assert (result.saved, result.removed, result.conflicts) == (2, 3, 1)
    assert [(rejection.index, rejection.key) for rejection in result.rejections] == [(1, None)]
    assert facts.calls[0][0] == _INCIDENT_ID
    assert [fact.type for fact in facts.calls[0][1]] == ["impact_scope", "follow_up"]
    assert model.calls[0][2] is OUTPUT_SCHEMA


@pytest.mark.parametrize("candidates", [[], [_candidate(type="rumor")]])
async def test_저장할_Fact가_없으면_기존_Fact를_지우지_않는다(
    schema: FactSchema, records: list[SourceRecord], candidates: list[object]
) -> None:
    facts = _Facts()

    with pytest.raises(ValueError, match="기존 Fact를 그대로 둔다"):
        await extract_facts(
            incident_id=_INCIDENT_ID,
            schema=schema,
            model=_Model({"facts": candidates}),
            chunks=_Chunks(records),
            facts=facts,
        )

    assert facts.calls == []


async def test_수집된_chunk가_없으면_LLM을_부르지_않는다(schema: FactSchema) -> None:
    model = _Model({"facts": []})
    facts = _Facts()

    with pytest.raises(ValueError, match="INC-0123"):
        await extract_facts(
            incident_id=_INCIDENT_ID, schema=schema, model=model, chunks=_Chunks([]), facts=facts
        )

    assert model.calls == []
    assert facts.calls == []
