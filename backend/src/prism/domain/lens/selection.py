from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from prism.domain.fact import Fact, visibility_rank
from prism.domain.lens.lens import Lens


@dataclass(frozen=True, slots=True)
class LensInput:
    """렌즈 하나의 렌더러 입력. facts 의 값은 이 렌즈에 허용된 것만 남아 있다.

    unfilled 는 채울 Fact가 하나도 없는 필수 섹션과 그 섹션이 요청하는 유형이다.
    """

    lens_id: str
    facts: tuple[Fact, ...]
    unfilled: Mapping[str, tuple[str, ...]]


def select_facts(
    lens: Lens, facts: Sequence[Fact], source_visibility: Mapping[str, str]
) -> LensInput:
    """Ledger의 Fact 중 렌즈가 받는 유형이고 등급이 상한 이하인 것을 모두 고른다.

    순서는 받은 그대로다. 등급이 넘는 값은 Fact에서 떼어 내고, 그 값의 충돌 기록과
    고르지 않은 Fact를 가리키는 연결도 함께 뺀다. source_visibility 는 출처 종류별 원문의
    등급이다. 등급이 넘는 원문의 발췌는 비우고 원문 위치만 남긴다.
    """
    limit = visibility_rank(lens.max_visibility)
    allowed = [
        fact
        for fact in facts
        if fact.type in lens.include_types and visibility_rank(fact.visibility) <= limit
    ]
    selected_ids = {fact.fact_id for fact in allowed}
    selected = tuple(_trim(fact, limit, selected_ids, source_visibility) for fact in allowed)

    present = {fact.type for fact in selected}
    unfilled = {
        section.section: section.fact_types
        for section in lens.sections
        if section.required and present.isdisjoint(section.fact_types)
    }
    return LensInput(lens_id=lens.lens_id, facts=selected, unfilled=unfilled)


def _trim(
    fact: Fact, limit: int, selected_ids: set[str], source_visibility: Mapping[str, str]
) -> Fact:
    values = {
        key: value
        for key, value in fact.values.items()
        if visibility_rank(value.visibility) <= limit
    }

    def shown(source_ref: str, excerpt: str) -> str:
        """등급이 넘거나 등급을 모르는 원문의 발췌는 비운다."""
        visibility = source_visibility.get(source_ref.partition(":")[0])
        if visibility is None or visibility_rank(visibility) > limit:
            return ""
        return excerpt

    return replace(
        fact,
        values=values,
        sources=tuple(
            replace(source, excerpt=shown(source.source_ref, source.excerpt))
            for source in fact.sources
        ),
        conflicts=tuple(
            replace(conflict, excerpt=shown(conflict.source_ref, conflict.excerpt))
            for conflict in fact.conflicts
            if conflict.key in values
        ),
        related_fact_ids=tuple(
            fact_id for fact_id in fact.related_fact_ids if fact_id in selected_ids
        ),
    )


def overlap_rate(first: LensInput, second: LensInput) -> float:
    """두 렌즈의 입력이 겹치는 정도. 함께 받은 Fact 수 / 둘 중 하나라도 받은 Fact 수."""
    first_ids = {fact.fact_id for fact in first.facts}
    second_ids = {fact.fact_id for fact in second.facts}
    union = first_ids | second_ids
    if not union:
        return 0.0
    return len(first_ids & second_ids) / len(union)
