from dataclasses import dataclass

from prism.domain.fact import FactSchema, visibility_rank


@dataclass(frozen=True, slots=True)
class Section:
    """출력 스키마의 섹션 하나. fact_types 는 이 섹션을 채우는 Fact 유형이다."""

    section: str
    required: bool
    fact_types: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.required and not self.fact_types:
            raise ValueError(f"{self.section}: 필수 섹션에 fact_types 가 없다")


@dataclass(frozen=True, slots=True)
class Lens:
    """렌즈 정의 중 사실 선택에 쓰는 부분. 받는 Fact 유형과 공개 등급의 상한을 정한다."""

    lens_id: str
    name: str
    max_visibility: str
    include_types: tuple[str, ...]
    sections: tuple[Section, ...]

    def __post_init__(self) -> None:
        visibility_rank(self.max_visibility)
        if not self.include_types:
            raise ValueError(f"{self.lens_id}: include_types 가 비어 있다")
        names = [section.section for section in self.sections]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.lens_id}: 섹션 이름이 겹친다")
        for section in self.sections:
            outside = sorted(set(section.fact_types) - set(self.include_types))
            if outside:
                raise ValueError(
                    f"{self.lens_id}.{section.section}: "
                    f"include_types 에 없는 유형이다: {', '.join(outside)}"
                )


def check_lens(lens: Lens, schema: FactSchema) -> None:
    """렌즈가 Fact 스키마와 맞는지 본다. 받을 수 없는 유형을 적은 렌즈는 섹션이 늘 비게 된다."""
    unknown = sorted(set(lens.include_types) - schema.fact_types.keys())
    if unknown:
        raise ValueError(f"{lens.lens_id}: Fact 스키마에 없는 유형이다: {', '.join(unknown)}")
    limit = visibility_rank(lens.max_visibility)
    hidden = sorted(
        name
        for name in lens.include_types
        if visibility_rank(schema.fact_types[name].visibility) > limit
    )
    if hidden:
        raise ValueError(
            f"{lens.lens_id}: 공개 등급 {lens.max_visibility} 로는 받을 수 없는 유형이다: "
            f"{', '.join(hidden)}"
        )
