from collections.abc import Mapping
from dataclasses import dataclass

from prism.domain.fact.schema import VALUE_KINDS, visibility_rank
from prism.domain.fact.value import FactScalar


@dataclass(frozen=True, slots=True)
class FactValue:
    """확정값 하나. 공개 등급은 Fact와 따로 붙는다."""

    v: FactScalar
    kind: str
    unit: str | None
    visibility: str

    def __post_init__(self) -> None:
        if self.kind not in VALUE_KINDS:
            raise ValueError(f"값 종류가 틀렸다: {self.kind}")
        visibility_rank(self.visibility)


@dataclass(frozen=True, slots=True)
class FactSource:
    """근거 원문 하나. excerpt 는 원문에 그대로 있는 부분이다."""

    source_ref: str
    excerpt: str


@dataclass(frozen=True, slots=True)
class Conflict:
    """출처끼리 값이 달랐던 기록. 채택되지 않은 값과 그 출처를 남긴다."""

    key: str
    v: FactScalar
    source_ref: str
    excerpt: str
    adopted_source_ref: str
    resolved_by: str = "source_priority"


@dataclass(frozen=True, slots=True)
class Fact:
    """Fact Ledger의 사실 하나. 목적과 무관하게 한 번만 뽑고 모든 렌즈가 같이 쓴다."""

    fact_id: str
    incident_id: str
    type: str
    statement: str
    visibility: str
    values: Mapping[str, FactValue]
    sources: tuple[FactSource, ...]
    conflicts: tuple[Conflict, ...] = ()
    confidence: float = 1.0
    related_fact_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.statement.strip():
            raise ValueError(f"{self.fact_id}: statement 가 비어 있다")
        if any(character.isdigit() for character in self.statement):
            raise ValueError(f"{self.fact_id}: statement 에 숫자가 있다. 숫자는 values 에 둔다")
        if not self.sources:
            raise ValueError(f"{self.fact_id}: 근거 원문이 없다")
        if not 0 <= self.confidence <= 1:
            raise ValueError(f"{self.fact_id}: confidence 는 0과 1 사이여야 한다")

        fact_rank = visibility_rank(self.visibility)
        for key, value in self.values.items():
            if visibility_rank(value.visibility) < fact_rank:
                raise ValueError(f"{self.fact_id}.{key}: 값의 등급이 Fact의 등급보다 낮다")

        source_refs = {source.source_ref for source in self.sources}
        for conflict in self.conflicts:
            if conflict.key not in self.values:
                raise ValueError(f"{self.fact_id}: 충돌이 가리키는 값이 없다: {conflict.key}")
            if conflict.adopted_source_ref not in source_refs:
                raise ValueError(f"{self.fact_id}: 확정값의 출처가 sources 에 없다")
