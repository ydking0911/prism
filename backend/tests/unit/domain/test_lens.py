import pytest

from prism.domain.fact import (
    Conflict,
    Fact,
    FactSchema,
    FactSource,
    FactTypeSpec,
    FactValue,
    ValueSpec,
)
from prism.domain.lens import Lens, LensInput, Section, check_lens, overlap_rate, select_facts

_LOG = "log:api-gw/1"
_TICKET = "ticket:OPS-1#c1"
_VOC = "voc:V-1"
_SOURCES = {"log": "internal", "ticket": "internal", "voc": "cs"}


def _select(lens: Lens, facts: list[Fact]) -> LensInput:
    return select_facts(lens, facts, _SOURCES)


def _fact(number: int, fact_type: str, visibility: str = "public", **overrides: object) -> Fact:
    fields: dict[str, object] = {
        "fact_id": f"F-TEST-{number:02d}",
        "incident_id": "INC-TEST",
        "type": fact_type,
        "statement": "로그인 요청 일부가 실패함",
        "visibility": visibility,
        "values": {},
        "sources": (FactSource(_LOG, "원문"),),
    }
    return Fact(**(fields | overrides))  # type: ignore[arg-type]


def _lens(
    max_visibility: str = "cs",
    include_types: tuple[str, ...] = ("impact_scope", "status"),
    sections: tuple[Section, ...] = (),
) -> Lens:
    return Lens(
        lens_id="sample",
        name="예시",
        max_visibility=max_visibility,
        include_types=include_types,
        sections=sections,
    )


def _input(*numbers: int) -> LensInput:
    return LensInput("sample", tuple(_fact(number, "status") for number in numbers), {})


def test_받는_유형이고_등급이_상한_이하인_Fact를_받은_순서대로_모두_고른다() -> None:
    facts = [
        _fact(1, "status"),
        _fact(2, "change", "internal"),
        _fact(3, "impact_scope"),
        _fact(4, "symptom"),
    ]

    selected = _select(_lens(), facts)

    assert [fact.fact_id for fact in selected.facts] == ["F-TEST-01", "F-TEST-03"]


def test_유형이_맞아도_등급이_상한보다_높은_Fact는_고르지_않는다() -> None:
    lens = _lens(include_types=("customer_report", "change"))
    facts = [_fact(1, "customer_report", "cs"), _fact(2, "change", "internal")]

    assert [fact.fact_id for fact in _select(lens, facts).facts] == ["F-TEST-01"]
    assert len(_select(_lens("internal", lens.include_types), facts).facts) == 2


def test_등급이_넘는_값은_Fact에서_떼어_내고_그_값의_충돌도_뺀다() -> None:
    fact = _fact(
        1,
        "impact_scope",
        values={
            "start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public"),
            "error_rate": FactValue(0.18, "percent", None, "internal"),
        },
        sources=(FactSource(_LOG, "원문"),),
        conflicts=(
            Conflict("start", "2026-12-01T14:05:00+09:00", _TICKET, "14:05부터", _LOG),
            Conflict("error_rate", 0.2, _TICKET, "20%", _LOG),
        ),
    )

    (trimmed,) = _select(_lens("cs"), [fact]).facts
    (whole,) = _select(_lens("internal"), [fact]).facts

    assert list(trimmed.values) == ["start"]
    assert [conflict.key for conflict in trimmed.conflicts] == ["start"]
    assert whole == fact
    assert list(fact.values) == ["start", "error_rate"], "원래 Fact는 바뀌지 않는다"


def test_등급이_넘는_원문의_발췌는_비우고_위치만_남긴다() -> None:
    fact = _fact(
        1,
        "impact_scope",
        values={"start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public")},
        sources=(
            FactSource(_LOG, "ERROR ratio=0.18"),
            FactSource(_VOC, "로그인이 안 돼요"),
            FactSource("wiki:page", "등급을 모르는 출처"),
        ),
        conflicts=(Conflict("start", "2026-12-01T14:05:00+09:00", _TICKET, "14:05부터", _LOG),),
    )

    (trimmed,) = _select(_lens("cs"), [fact]).facts
    (whole,) = select_facts(_lens("internal"), [fact], _SOURCES | {"wiki": "internal"}).facts

    assert trimmed.sources == (
        FactSource(_LOG, ""),
        FactSource(_VOC, "로그인이 안 돼요"),
        FactSource("wiki:page", ""),
    )
    assert [(conflict.source_ref, conflict.excerpt) for conflict in trimmed.conflicts] == [
        (_TICKET, "")
    ]
    assert trimmed.conflicts[0].v == "2026-12-01T14:05:00+09:00"
    assert whole == fact


def test_고르지_않은_Fact를_가리키는_연결은_뺀다() -> None:
    facts = [
        _fact(1, "status", related_fact_ids=("F-TEST-02", "F-TEST-03")),
        _fact(2, "change", "internal"),
        _fact(3, "impact_scope"),
    ]

    first = _select(_lens(), facts).facts[0]

    assert first.related_fact_ids == ("F-TEST-03",)


def test_채울_Fact가_없는_필수_섹션과_요청할_유형을_알린다() -> None:
    lens = _lens(
        "internal",
        ("impact_scope", "sla", "status", "eta", "workaround"),
        (
            Section("greeting", False, ()),
            Section("impact", True, ("impact_scope",)),
            Section("sla", True, ("sla",)),
            Section("status", True, ("status", "eta")),
            Section("workaround", False, ("workaround",)),
        ),
    )

    selected = _select(lens, [_fact(1, "impact_scope"), _fact(2, "eta")])

    assert selected.unfilled == {"sla": ("sla",)}


def test_Fact가_하나도_없으면_필수_섹션이_모두_빈다() -> None:
    lens = _lens(sections=(Section("status", True, ("status",)),))

    selected = _select(lens, [])

    assert selected.facts == ()
    assert selected.unfilled == {"status": ("status",)}


def test_겹침률은_함께_받은_Fact를_하나라도_받은_Fact로_나눈_값이다() -> None:
    assert overlap_rate(_input(1, 2, 3), _input(2, 3, 4)) == pytest.approx(0.5)
    assert overlap_rate(_input(1, 2), _input(1, 2)) == 1.0
    assert overlap_rate(_input(1), _input(2)) == 0.0
    assert overlap_rate(_input(), _input()) == 0.0


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"max_visibility": "secret"}, "공개 등급"),
        ({"include_types": ()}, "include_types 가 비어"),
        ({"sections": (Section("a", False, ()), Section("a", False, ()))}, "섹션 이름이 겹친다"),
        ({"sections": (Section("a", True, ("sla",)),)}, "include_types 에 없는 유형"),
    ],
)
def test_틀린_렌즈_정의는_만들지_않는다(fields: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _lens(**fields)  # type: ignore[arg-type]


def test_필수_섹션에는_유형이_있어야_한다() -> None:
    with pytest.raises(ValueError, match="fact_types 가 없다"):
        Section("summary", True, ())


def test_스키마에_없거나_등급상_받을_수_없는_유형을_적은_렌즈는_거부한다() -> None:
    schema = FactSchema(
        source_types=("log",),
        fact_types={
            "status": FactTypeSpec("status", "", "public", {}),
            "change": FactTypeSpec(
                "change", "", "internal", {"version": ValueSpec("id", "internal")}
            ),
        },
    )

    check_lens(_lens("internal", ("status", "change")), schema)
    with pytest.raises(ValueError, match="스키마에 없는 유형이다: sla"):
        check_lens(_lens("internal", ("status", "sla")), schema)
    with pytest.raises(ValueError, match="cs 로는 받을 수 없는 유형이다: change"):
        check_lens(_lens("cs", ("status", "change")), schema)
