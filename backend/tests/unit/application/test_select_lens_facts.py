from prism.application.select_lens_facts import select_lens_facts
from prism.domain.fact import Fact, FactSource
from prism.domain.lens import Lens, Section


class _Ledger:
    def __init__(self, facts: list[Fact]) -> None:
        self._facts = facts
        self.asked: list[str] = []

    async def replace_incident(self, incident_id: str, facts: list[Fact]) -> int:
        raise AssertionError("선택은 Ledger를 바꾸지 않는다")

    async def list_for_incident(self, incident_id: str) -> list[Fact]:
        self.asked.append(incident_id)
        return [fact for fact in self._facts if fact.incident_id == incident_id]


def _fact(number: int, fact_type: str, visibility: str, incident_id: str = "INC-TEST") -> Fact:
    return Fact(
        fact_id=f"F-TEST-{number:02d}",
        incident_id=incident_id,
        type=fact_type,
        statement="로그인 요청 일부가 실패함",
        visibility=visibility,
        values={},
        sources=(FactSource("log:api-gw/1", "원문"),),
    )


def _lens(lens_id: str, max_visibility: str, *include_types: str) -> Lens:
    return Lens(
        lens_id=lens_id,
        name=lens_id,
        max_visibility=max_visibility,
        include_types=include_types,
        sections=(Section("body", True, include_types),),
    )


async def test_Ledger를_한_번_읽어_렌즈_순서대로_입력을_만든다() -> None:
    ledger = _Ledger(
        [
            _fact(1, "status", "public"),
            _fact(2, "change", "internal"),
            _fact(3, "status", "public", incident_id="INC-OTHER"),
        ]
    )
    lenses = [_lens("dev", "internal", "status", "change"), _lens("cs", "cs", "status")]

    inputs = await select_lens_facts(
        incident_id="INC-TEST", lenses=lenses, source_visibility={"log": "internal"}, facts=ledger
    )

    assert ledger.asked == ["INC-TEST"]
    assert [selected.lens_id for selected in inputs] == ["dev", "cs"]
    assert [[fact.fact_id for fact in selected.facts] for selected in inputs] == [
        ["F-TEST-01", "F-TEST-02"],
        ["F-TEST-01"],
    ]
    assert [source.excerpt for source in inputs[0].facts[0].sources] == ["원문"]
    assert [source.excerpt for source in inputs[1].facts[0].sources] == [""]


async def test_Fact가_없는_장애는_모든_렌즈의_필수_섹션이_빈다() -> None:
    inputs = await select_lens_facts(
        incident_id="INC-EMPTY",
        lenses=[_lens("cs", "cs", "status")],
        source_visibility={"log": "internal"},
        facts=_Ledger([]),
    )

    assert inputs[0].facts == ()
    assert inputs[0].unfilled == {"body": ("status",)}
