from collections.abc import Mapping
from dataclasses import dataclass

# 낮은 등급에서 높은 등급 순서. 렌즈는 자기 등급 이하만 받는다.
VISIBILITY_LEVELS = ("public", "cs", "internal")
VALUE_KINDS = ("time", "duration", "percent", "count", "id")


def visibility_rank(visibility: str) -> int:
    if visibility not in VISIBILITY_LEVELS:
        raise ValueError(f"공개 등급이 틀렸다: {visibility}")
    return VISIBILITY_LEVELS.index(visibility)


@dataclass(frozen=True, slots=True)
class ValueSpec:
    """값 이름 하나의 정의. minutes_between 이 있으면 두 시각의 차이로 계산하는 값이다."""

    kind: str
    visibility: str
    unit: str | None = None
    minutes_between: tuple[str, str] | None = None

    def __post_init__(self) -> None:
        if self.kind not in VALUE_KINDS:
            raise ValueError(f"값 종류가 틀렸다: {self.kind}")
        visibility_rank(self.visibility)
        if (self.kind == "count") != (self.unit is not None):
            raise ValueError("unit 은 count 에만 있고 count 에는 반드시 있어야 한다")
        if self.minutes_between is not None and self.kind != "duration":
            raise ValueError("minutes_between 은 duration 에만 쓴다")


@dataclass(frozen=True, slots=True)
class FactTypeSpec:
    """Fact 유형 하나의 정의. 공개 등급은 여기 적힌 기본값을 그대로 쓴다."""

    name: str
    description: str
    visibility: str
    values: Mapping[str, ValueSpec]

    def __post_init__(self) -> None:
        fact_rank = visibility_rank(self.visibility)
        for key, spec in self.values.items():
            if visibility_rank(spec.visibility) < fact_rank:
                raise ValueError(f"{self.name}.{key}: 값의 등급이 Fact의 등급보다 낮다")
            for operand in spec.minutes_between or ():
                other = self.values.get(operand)
                if other is None or other.kind != "time":
                    raise ValueError(f"{self.name}.{key}: {operand} 는 time 값이어야 한다")


@dataclass(frozen=True, slots=True)
class FactSchema:
    """주제 팩이 정한 Fact 유형과 출처 우선순위. source_types 는 앞에 있을수록 우선한다."""

    source_types: tuple[str, ...]
    fact_types: Mapping[str, FactTypeSpec]

    def source_rank(self, source_type: str) -> int:
        if source_type not in self.source_types:
            raise ValueError(f"우선순위가 정해지지 않은 출처다: {source_type}")
        return self.source_types.index(source_type)
