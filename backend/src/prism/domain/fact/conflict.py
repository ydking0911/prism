"""출처 충돌 판정. 같은 값을 출처가 다르게 말하면 우선순위가 높은 출처의 값을 확정값으로 쓴다."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime

from prism.domain.fact.fact import Conflict
from prism.domain.fact.value import FactScalar


@dataclass(frozen=True, slots=True)
class Observation:
    """출처 하나가 값 하나를 말한 기록. v 는 저장 형식으로 맞춘 값이다."""

    key: str
    v: FactScalar
    source_ref: str
    source_type: str
    excerpt: str
    occurred_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Resolution:
    """adopted 가 확정값이다. agreeing 은 같은 값을 말한 다른 출처다."""

    adopted: Observation
    agreeing: tuple[Observation, ...]
    conflicts: tuple[Conflict, ...]


def resolve(observations: Sequence[Observation], source_rank: Callable[[str], int]) -> Resolution:
    """같은 값 이름의 관측들에서 확정값을 정한다.

    우선순위가 가장 높은 출처의 값을 쓴다. 우선순위가 같으면 먼저 온 관측을 쓴다.
    확정값의 출처가 다른 값도 말했으면 그것도 충돌로 남긴다.
    """
    if not observations:
        raise ValueError("관측이 없다")
    if len({observation.key for observation in observations}) > 1:
        raise ValueError("값 이름이 다른 관측이 섞여 있다")

    adopted = min(observations, key=lambda observation: source_rank(observation.source_type))
    agreeing: dict[str, Observation] = {}
    conflicts: dict[tuple[FactScalar, str], Conflict] = {}
    for observation in observations:
        if observation.v == adopted.v:
            if observation.source_ref != adopted.source_ref:
                agreeing.setdefault(observation.source_ref, observation)
        else:
            conflicts.setdefault(
                (observation.v, observation.source_ref),
                Conflict(
                    key=observation.key,
                    v=observation.v,
                    source_ref=observation.source_ref,
                    excerpt=observation.excerpt,
                    adopted_source_ref=adopted.source_ref,
                ),
            )
    return Resolution(adopted, tuple(agreeing.values()), tuple(conflicts.values()))
