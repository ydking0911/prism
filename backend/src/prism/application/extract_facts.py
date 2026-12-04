"""chunk에서 목적 중립 Fact를 뽑아 Fact Ledger에 넣는 유스케이스.

LLM은 "어느 출처가 어떤 값을 말했는지"만 뽑는다. 공개 등급, 출처 충돌 판정,
값이 원문에 있는지의 확인, 계산으로 정해지는 값은 모두 코드가 맡는다.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from prism.application.ports import LanguageModel
from prism.domain.chunk import ChunkRepository, SourceRecord
from prism.domain.fact import (
    Conflict,
    Fact,
    FactRepository,
    FactSchema,
    FactSource,
    FactTypeSpec,
    FactValue,
    Observation,
    is_grounded,
    minutes_between,
    normalize_value,
    resolve,
)

# LLM이 돌려줄 객체의 JSON 스키마. 값은 출처별 관측으로 받는다.
OUTPUT_SCHEMA: Mapping[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["facts"],
    "properties": {
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "statement", "confidence", "sources", "values", "related"],
                "properties": {
                    "type": {"type": "string"},
                    "statement": {"type": "string"},
                    "confidence": {"type": "number"},
                    "sources": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["source_ref", "excerpt"],
                            "properties": {
                                "source_ref": {"type": "string"},
                                "excerpt": {"type": "string"},
                            },
                        },
                    },
                    "values": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["key", "v", "source_ref", "excerpt"],
                            "properties": {
                                "key": {"type": "string"},
                                "v": {"anyOf": [{"type": "string"}, {"type": "number"}]},
                                "source_ref": {"type": "string"},
                                "excerpt": {"type": "string"},
                            },
                        },
                    },
                    "related": {"type": "array", "items": {"type": "integer"}},
                },
            },
        }
    },
}

_RULES = """\
너는 장애 대응 기록에서 사실을 뽑는 추출기다.
읽는 사람이 누구인지와 무관하게, 원문이 말하는 사실만 뽑는다.

규칙
- 사실 하나가 facts 의 원소 하나다. 같은 사실을 여러 원문이 말하면 하나로 합친다.
- type 은 아래 유형 표의 이름 중 하나다. 표에 없는 유형은 만들지 않는다.
- statement 는 한국어 한 문장이고 숫자를 쓰지 않는다.
  숫자, 시각, 버전, 식별자는 모두 values 에 둔다.
- sources 는 이 사실의 근거 원문이다.
  excerpt 는 그 원문에서 글자 그대로 복사한다. 고쳐 쓰거나 줄이지 않는다.
- values 의 원소 하나는 "원문 하나가 값 하나를 말한 것"이다. key 는 그 유형의 값 이름 중 하나다.
- 같은 값을 여러 원문이 말하면 원문마다 원소를 따로 넣는다.
  원문끼리 값이 달라도 고르지 말고 모두 넣는다.
- values 의 excerpt 에는 그 값이 적힌 부분이 들어 있어야 한다.
  원문에 없는 값을 계산하거나 추측해서 넣지 않는다.
- 값의 형식
  - time: 시간대가 붙은 ISO 8601 문자열. 날짜는 그 원문의 기록 시각에서 가져온다
  - duration: 분 단위 정수
  - percent: 0과 1 사이의 소수
  - count: 정수
  - id: 원문에 적힌 문자열 그대로
- confidence 는 이 사실이 원문에서 얼마나 분명한지를 0과 1 사이로 적는다.
- related 는 관련된 다른 사실의 facts 안 위치(0부터)다. 없으면 빈 배열이다.
"""


@dataclass(frozen=True, slots=True)
class Rejection:
    """저장하지 않은 것과 사유. key 가 없으면 Fact 전체를, 있으면 그 값만 버렸다."""

    index: int
    key: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    saved: int
    removed: int
    conflicts: int
    rejections: tuple[Rejection, ...]


async def extract_facts(
    *,
    incident_id: str,
    schema: FactSchema,
    model: LanguageModel,
    chunks: ChunkRepository,
    facts: FactRepository,
) -> ExtractionResult:
    """한 장애의 chunk와 공통 문서에서 Fact를 뽑아 그 장애의 Fact를 통째로 바꾼다."""
    records = await chunks.list_for_incident(incident_id)
    if not records:
        raise ValueError(f"{incident_id}: 수집된 chunk가 없다. 먼저 수집한다")

    raw = await model.generate_json(
        system=build_system_prompt(schema), prompt=build_prompt(records), schema=OUTPUT_SCHEMA
    )
    built, rejections = build_facts(incident_id, raw, schema, records)
    if not built:
        # 응답이 비었거나 전부 버려졌으면 LLM 호출이 잘못된 것으로 본다. 기존 Fact를 지우지 않는다.
        reasons = (
            "; ".join(sorted({rejection.reason for rejection in rejections})) or "응답이 비었다"
        )
        raise ValueError(f"{incident_id}: 저장할 Fact가 없어 기존 Fact를 그대로 둔다 ({reasons})")
    removed = await facts.replace_incident(incident_id, built)
    return ExtractionResult(
        saved=len(built),
        removed=removed,
        conflicts=sum(len(fact.conflicts) for fact in built),
        rejections=tuple(rejections),
    )


def build_system_prompt(schema: FactSchema) -> str:
    """추출 규칙과 주제 팩의 유형 표. 계산으로 정하는 값은 표에서 뺀다."""
    lines = [_RULES, "유형 표"]
    for spec in schema.fact_types.values():
        values = ", ".join(
            f"{key}({value.kind})"
            for key, value in spec.values.items()
            if value.minutes_between is None
        )
        lines.append(f"- {spec.name}: {spec.description}. 값: {values or '없음'}")
    return "\n".join(lines)


def build_prompt(records: Sequence[SourceRecord]) -> str:
    """원문 목록. 원문마다 source_ref 와 기록 시각을 붙인다."""
    blocks = []
    for record in records:
        recorded = record.occurred_at.isoformat() if record.occurred_at else "없음"
        blocks.append(f"[source_ref] {record.source_ref}\n[기록 시각] {recorded}\n{record.content}")
    return "\n\n".join(blocks)


def build_facts(
    incident_id: str,
    raw: Mapping[str, Any],
    schema: FactSchema,
    records: Sequence[SourceRecord],
) -> tuple[list[Fact], list[Rejection]]:
    """LLM이 돌려준 객체를 검증해 Fact로 만든다. 규칙에 어긋난 것은 버리고 사유를 남긴다."""
    candidates = raw.get("facts")
    if not isinstance(candidates, list):
        raise ValueError("LLM 응답에 facts 배열이 없다")

    by_ref = {record.source_ref: record for record in records}
    rejections: list[Rejection] = []
    drafts: list[tuple[int, _Draft]] = []
    for index, candidate in enumerate(candidates):
        draft = _draft(index, candidate, schema, by_ref, rejections)
        if draft is not None:
            drafts.append((index, draft))

    prefix = f"F-{incident_id.replace('-', '')}"
    fact_ids = {index: f"{prefix}-{number:02d}" for number, (index, _) in enumerate(drafts, 1)}
    built = [
        Fact(
            fact_id=fact_ids[index],
            incident_id=incident_id,
            type=draft.spec.name,
            statement=draft.statement,
            visibility=draft.spec.visibility,
            values=draft.values,
            sources=draft.sources,
            conflicts=draft.conflicts,
            confidence=draft.confidence,
            related_fact_ids=tuple(
                fact_ids[other]
                for other in dict.fromkeys(draft.related)
                if other in fact_ids and other != index
            ),
        )
        for index, draft in drafts
    ]
    return built, rejections


@dataclass(frozen=True, slots=True)
class _Draft:
    spec: FactTypeSpec
    statement: str
    confidence: float
    values: dict[str, FactValue]
    sources: tuple[FactSource, ...]
    conflicts: tuple[Conflict, ...]
    related: tuple[int, ...]


def _draft(
    index: int,
    candidate: object,
    schema: FactSchema,
    by_ref: Mapping[str, SourceRecord],
    rejections: list[Rejection],
) -> _Draft | None:
    def reject(reason: str, key: str | None = None) -> None:
        rejections.append(Rejection(index, key, reason))

    if not isinstance(candidate, dict):
        return reject("객체가 아니다")
    spec = schema.fact_types.get(str(candidate.get("type")))
    if spec is None:
        return reject(f"모르는 유형이다: {candidate.get('type')}")
    statement = candidate.get("statement")
    if not isinstance(statement, str) or not statement.strip():
        return reject("statement 가 비어 있다")
    if any(character.isdigit() for character in statement):
        return reject("statement 에 숫자가 있다")
    confidence = candidate.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, int | float):
        return reject("confidence 가 수가 아니다")
    if not 0 <= confidence <= 1:
        return reject("confidence 가 0과 1 사이가 아니다")

    # 근거는 원문에 그대로 있는 발췌만 인정한다. source_ref 하나에 발췌 하나를 남긴다.
    sources: dict[str, FactSource] = {}
    for item in _items(candidate.get("sources")):
        source = _source(item, by_ref)
        if source is not None:
            sources.setdefault(source.source_ref, source)

    observed: dict[str, list[Observation]] = {}
    for item in _items(candidate.get("values")):
        key = str(item.get("key"))
        value_spec = spec.values.get(key)
        if value_spec is None:
            reject("이 유형에 없는 값 이름이다", key)
            continue
        if value_spec.minutes_between is not None:
            reject("계산으로 정하는 값이다. 원문에서 뽑지 않는다", key)
            continue
        source = _source(item, by_ref)
        if source is None:
            reject("발췌가 원문에 없다", key)
            continue
        try:
            value = normalize_value(value_spec.kind, item.get("v"))
        except ValueError as error:
            reject(str(error), key)
            continue
        record = by_ref[source.source_ref]
        if not is_grounded(value_spec.kind, value, source.excerpt, record.occurred_at):
            reject(f"발췌에 없는 값이다: {value}", key)
            continue
        observed.setdefault(key, []).append(
            Observation(
                key=key,
                v=value,
                source_ref=source.source_ref,
                source_type=record.source_type,
                excerpt=source.excerpt,
                occurred_at=record.occurred_at,
            )
        )

    values: dict[str, FactValue] = {}
    conflicts: list[Conflict] = []
    supporting: set[str] = set()
    for key, observations in observed.items():
        value_spec = spec.values[key]
        resolution = resolve(observations, schema.source_rank)
        values[key] = FactValue(
            resolution.adopted.v, value_spec.kind, value_spec.unit, value_spec.visibility
        )
        conflicts.extend(resolution.conflicts)
        for observation in (resolution.adopted, *resolution.agreeing):
            supporting.add(observation.source_ref)
            sources.setdefault(
                observation.source_ref, FactSource(observation.source_ref, observation.excerpt)
            )

    for key, value_spec in spec.values.items():
        operands = value_spec.minutes_between
        if operands is None or any(operand not in values for operand in operands):
            continue
        try:
            minutes = minutes_between(values[operands[0]].v, values[operands[1]].v)
        except ValueError as error:
            reject(str(error), key)
            continue
        values[key] = FactValue(minutes, value_spec.kind, value_spec.unit, value_spec.visibility)

    # 확정값과 다르게 말하기만 한 출처는 LLM이 근거로 적었어도 근거에서 뺀다.
    for conflict in conflicts:
        if conflict.source_ref not in supporting:
            sources.pop(conflict.source_ref, None)

    if not sources:
        return reject("원문에 있는 근거가 없다")
    related = candidate.get("related")
    return _Draft(
        spec=spec,
        statement=statement.strip(),
        confidence=float(confidence),
        values=values,
        sources=tuple(sources.values()),
        conflicts=tuple(conflicts),
        related=tuple(
            other
            for other in (related if isinstance(related, list) else [])
            if isinstance(other, int) and not isinstance(other, bool)
        ),
    )


def _items(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _source(item: Mapping[str, Any], by_ref: Mapping[str, SourceRecord]) -> FactSource | None:
    """source_ref 가 주어진 원문에 있고 발췌가 그 원문에 그대로 있을 때만 돌려준다."""
    record = by_ref.get(str(item.get("source_ref")))
    excerpt = item.get("excerpt")
    if record is None or not isinstance(excerpt, str) or not excerpt.strip():
        return None
    excerpt = excerpt.strip()
    if excerpt not in record.content:
        return None
    return FactSource(record.source_ref, excerpt)
