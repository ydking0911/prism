import json
from itertools import combinations
from pathlib import Path

import pytest

from prism.domain.chunk import SourceRecord
from prism.domain.fact import Conflict, Fact, FactSource, FactValue, visibility_rank
from prism.domain.lens import Lens, overlap_rate, select_facts
from prism.infrastructure.topic_pack import (
    list_incident_ids,
    load_chunk_max_chars,
    load_common_records,
    load_fact_schema,
    load_incident,
    load_lenses,
    load_search_terms,
    load_source_visibility,
)


@pytest.fixture(scope="module")
def pack_dir(repo_root: Path) -> Path:
    return repo_root / "topic_packs" / "incident"


@pytest.fixture(scope="module")
def records(pack_dir: Path) -> dict[str, SourceRecord]:
    loaded = load_common_records(pack_dir)
    for incident_id in list_incident_ids(pack_dir):
        loaded += load_incident(pack_dir, incident_id)[1]
    by_ref = {record.source_ref: record for record in loaded}
    assert len(by_ref) == len(loaded), "source_ref 가 겹친다"
    return by_ref


def _write_pack(tmp_path: Path, schema: str) -> Path:
    pack = tmp_path / "sample"
    pack.mkdir()
    (pack / "fact_schema.yaml").write_text(schema, encoding="utf-8")
    return pack


def test_공개_등급_표는_모든_출처를_다룬다(pack_dir: Path) -> None:
    visibility = load_source_visibility(pack_dir)

    assert visibility["voc"] == "cs"
    assert visibility["log"] == "internal"
    assert load_chunk_max_chars(pack_dir) > 0
    assert "롤백" in load_search_terms(pack_dir)


def test_등급이_빠진_출처가_있으면_거부한다(tmp_path: Path) -> None:
    pack = _write_pack(tmp_path, "source_types: [log, voc]\nsource_visibility:\n  log: internal\n")

    with pytest.raises(ValueError, match="voc"):
        load_source_visibility(pack)


def test_등급_값이_틀리면_거부한다(tmp_path: Path) -> None:
    pack = _write_pack(tmp_path, "source_types: [log]\nsource_visibility:\n  log: secret\n")

    with pytest.raises(ValueError, match="log"):
        load_source_visibility(pack)


def test_장애_데이터를_읽는다(pack_dir: Path) -> None:
    assert "INC-0123" in list_incident_ids(pack_dir)

    incident, loaded = load_incident(pack_dir, "INC-0123")

    assert incident.incident_id == "INC-0123"
    assert incident.topic_pack == "incident"
    assert incident.started_at.tzinfo is not None
    assert loaded


def test_원천_데이터의_출처는_모두_공개_등급이_정해져_있다(
    pack_dir: Path, records: dict[str, SourceRecord]
) -> None:
    assert {record.source_type for record in records.values()} <= set(
        load_source_visibility(pack_dir)
    )


def test_공통_문서는_시각이_없어도_된다(pack_dir: Path) -> None:
    common = load_common_records(pack_dir)

    assert common
    assert all(record.source_type == "runbook" for record in common)


def test_fixture의_근거는_원천_데이터에_그대로_있다(
    pack_dir: Path, records: dict[str, SourceRecord]
) -> None:
    fixtures = pack_dir / "fixtures"
    facts = json.loads((fixtures / "facts_INC-0123.json").read_text(encoding="utf-8"))["items"]
    stream = json.loads((fixtures / "stream_INC-0123.json").read_text(encoding="utf-8"))
    facts += [fact for event in stream["events"] for fact in event["data"].get("new_facts", [])]

    sources = [source for fact in facts for source in fact["sources"]]

    assert sources
    for source in sources:
        record = records[source["source_ref"]]
        assert record.source_type == source["source_type"]
        assert source["excerpt"] in record.content


def test_형식이_틀린_줄은_파일과_줄_번호를_알린다(tmp_path: Path) -> None:
    pack = _write_pack(tmp_path, "source_types: []\nsource_visibility: {}\n")
    common = pack / "data" / "common"
    common.mkdir(parents=True)
    good = '{"source_type": "log", "source_ref": "log:a/1", "occurred_at": null, "content": "원문"}'
    (common / "records.jsonl").write_text(
        good + '\n{"source_type": "log", "source_ref": "voc:1"}\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match="2번째 줄"):
        load_common_records(pack)


def test_Fact_스키마는_유형과_출처_우선순위를_담는다(pack_dir: Path) -> None:
    schema = load_fact_schema(pack_dir)

    assert schema.source_rank("log") < schema.source_rank("ticket") < schema.source_rank("voc")
    impact = schema.fact_types["impact_scope"]
    assert impact.visibility == "public"
    assert (impact.values["error_rate"].kind, impact.values["error_rate"].visibility) == (
        "percent",
        "internal",
    )
    assert impact.values["duration"].minutes_between == ("start", "end")
    assert schema.fact_types["customer_report"].values["count"].unit == "건"
    assert schema.fact_types["workaround"].values == {}


def test_fixture의_Fact는_스키마의_유형과_등급을_따른다(pack_dir: Path) -> None:
    schema = load_fact_schema(pack_dir)
    path = pack_dir / "fixtures" / "facts_INC-0123.json"
    facts = json.loads(path.read_text(encoding="utf-8"))["items"]

    for fact in facts:
        spec = schema.fact_types[fact["type"]]
        assert fact["visibility"] == spec.visibility, fact["fact_id"]
        for key, value in fact["values"].items():
            expected = spec.values[key]
            assert (value["kind"], value["unit"], value["visibility"]) == (
                expected.kind,
                expected.unit,
                expected.visibility,
            ), f"{fact['fact_id']}.{key}"


@pytest.mark.parametrize(
    ("fact_types", "message"),
    [
        ("{}", "fact_types"),
        ("{a: {visibility: secret, values: {}}}", "fact_types.a"),
        ("{a: {values: {}}}", "fact_types.a"),
        ("{a: {visibility: public, values: {n: {kind: count, visibility: public}}}}", "n"),
        ("{a: {visibility: internal, values: {n: {kind: id, visibility: public}}}}", "n"),
        ("{a: {visibility: public, values: {n: {kind: id}}}}", "n"),
        (
            "{a: {visibility: public, values: "
            "{n: {kind: duration, visibility: public, minutes_between: [x]}}}}",
            "n",
        ),
    ],
)
def test_Fact_스키마의_형식이_틀리면_위치를_알린다(
    tmp_path: Path, fact_types: str, message: str
) -> None:
    pack = _write_pack(tmp_path, f"source_types: [log]\nfact_types: {fact_types}\n")

    with pytest.raises(ValueError, match=message):
        load_fact_schema(pack)


@pytest.fixture(scope="module")
def lenses(pack_dir: Path) -> list[Lens]:
    return load_lenses(pack_dir, load_fact_schema(pack_dir))


@pytest.fixture(scope="module")
def source_visibility(pack_dir: Path) -> dict[str, str]:
    return load_source_visibility(pack_dir)


@pytest.fixture(scope="module")
def ledger(pack_dir: Path) -> list[Fact]:
    """Mock fixture의 Fact. 추출 결과가 이 모양으로 나온다고 보고 선택 규칙을 확인한다."""
    path = pack_dir / "fixtures" / "facts_INC-0123.json"
    return [
        Fact(
            fact_id=item["fact_id"],
            incident_id=item["incident_id"],
            type=item["type"],
            statement=item["statement"],
            visibility=item["visibility"],
            values={
                key: FactValue(value["v"], value["kind"], value["unit"], value["visibility"])
                for key, value in item["values"].items()
            },
            sources=tuple(
                FactSource(source["source_ref"], source["excerpt"]) for source in item["sources"]
            ),
            conflicts=tuple(
                Conflict(
                    conflict["key"],
                    conflict["v"],
                    conflict["source_ref"],
                    conflict["excerpt"],
                    conflict["adopted_source_ref"],
                )
                for conflict in item["conflicts"]
            ),
            confidence=item["confidence"],
            related_fact_ids=tuple(item["related_fact_ids"]),
        )
        for item in json.loads(path.read_text(encoding="utf-8"))["items"]
    ]


_LENS = """
lens_id: sample
name: 예시
sort_order: 1
retrieval:
  hard_filters:
    max_visibility: cs
facts:
  include_types: [symptom, status]
output_schema:
  - section: greeting
    kind: template
    text: "안녕하세요."
  - section: body
    kind: generated
    required: true
    fact_types: [symptom, status]
"""


def _write_lenses(tmp_path: Path, **files: str) -> Path:
    pack = tmp_path / "sample"
    (pack / "lenses").mkdir(parents=True)
    for name, content in files.items():
        (pack / "lenses" / f"{name}.yaml").write_text(content, encoding="utf-8")
    return pack


def test_렌즈를_sort_order_순서로_읽는다(lenses: list[Lens]) -> None:
    assert [lens.lens_id for lens in lenses] == [
        "dev_rca",
        "ops_action",
        "cs_customer_reply",
        "exec_brief",
    ]
    cs = lenses[2]
    assert cs.max_visibility == "cs"
    assert cs.include_types == ("symptom", "impact_scope", "status", "eta", "workaround")
    assert [(section.section, section.required) for section in cs.sections] == [
        ("greeting", False),
        ("symptom_explanation", True),
        ("workaround", False),
        ("apology", False),
    ]
    assert cs.sections[0].fact_types == ()


def test_렌즈가_받은_Fact와_값에_공개_등급_위반이_없다(
    lenses: list[Lens], ledger: list[Fact], source_visibility: dict[str, str]
) -> None:
    for lens in lenses:
        limit = visibility_rank(lens.max_visibility)
        for fact in select_facts(lens, ledger, source_visibility).facts:
            assert fact.type in lens.include_types, (lens.lens_id, fact.fact_id)
            assert visibility_rank(fact.visibility) <= limit, (lens.lens_id, fact.fact_id)
            for key, value in fact.values.items():
                assert visibility_rank(value.visibility) <= limit, (lens.lens_id, fact.fact_id, key)


def test_CS_렌즈는_내부용_값과_내부_원문을_받지_않는다(
    lenses: list[Lens], ledger: list[Fact], source_visibility: dict[str, str]
) -> None:
    selected = {
        fact.fact_id: fact for fact in select_facts(lenses[2], ledger, source_visibility).facts
    }

    assert sorted(selected) == ["F-INC0123-01", "F-INC0123-07", "F-INC0123-09", "F-INC0123-10"]
    assert sorted(selected["F-INC0123-07"].values) == ["duration", "end", "start"]
    shown = [source.excerpt for fact in selected.values() for source in fact.sources]
    assert "로그인하려고 하면 오류 화면만 나와요." in shown
    for fact in selected.values():
        for source in fact.sources:
            if source_visibility[source.source_ref.partition(":")[0]] != "cs":
                assert source.excerpt == "", (fact.fact_id, source.source_ref)
        assert [conflict.excerpt for conflict in fact.conflicts if conflict.excerpt] == []


def test_렌즈가_받을_수_있는_Fact는_빠짐없이_들어간다(
    lenses: list[Lens], ledger: list[Fact], source_visibility: dict[str, str]
) -> None:
    for lens in lenses:
        limit = visibility_rank(lens.max_visibility)
        expected = [
            fact.fact_id
            for fact in ledger
            if fact.type in lens.include_types and visibility_rank(fact.visibility) <= limit
        ]

        assert [
            fact.fact_id for fact in select_facts(lens, ledger, source_visibility).facts
        ] == expected
        assert expected, lens.lens_id


def test_fixture의_Fact로는_경영진_렌즈의_SLA_섹션만_빈다(
    lenses: list[Lens], ledger: list[Fact], source_visibility: dict[str, str]
) -> None:
    unfilled = {
        lens.lens_id: dict(select_facts(lens, ledger, source_visibility).unfilled)
        for lens in lenses
    }

    assert unfilled == {
        "dev_rca": {},
        "ops_action": {},
        "cs_customer_reply": {},
        "exec_brief": {"sla": ("sla",)},
    }


def test_렌즈_사이의_입력_겹침률은_재검토_기준보다_낮다(
    lenses: list[Lens], ledger: list[Fact], source_visibility: dict[str, str]
) -> None:
    inputs = [select_facts(lens, ledger, source_visibility) for lens in lenses]
    rates = {
        (first.lens_id, second.lens_id): overlap_rate(first, second)
        for first, second in combinations(inputs, 2)
    }

    assert max(rates.values()) < 0.8
    assert rates[("dev_rca", "ops_action")] == pytest.approx(5 / 9)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("max_visibility: cs", "max_visibility: secret", "공개 등급"),
        ("  hard_filters:\n    max_visibility: cs\n", "  top_k: 8\n", "hard_filters 가 없다"),
        (
            "[symptom, status]\noutput",
            "[symptom, status, sla]\noutput",
            "받을 수 없는 유형이다: sla",
        ),
        ("[symptom, status]\noutput", "[symptom, status, nothing]\noutput", "스키마에 없는 유형"),
        ("[symptom, status]\noutput", "symptom\noutput", "문자열 목록"),
        ("    fact_types: [symptom, status]\n", "", "필수 섹션에 fact_types 가 없다"),
        ("    fact_types: [symptom, status]", "    fact_types: [eta]", "include_types 에 없는"),
        ("    required: true", "    required: 예", "required 는"),
    ],
)
def test_틀린_렌즈는_파일_이름과_함께_거부한다(
    tmp_path: Path, pack_dir: Path, old: str, new: str, message: str
) -> None:
    assert old in _LENS
    pack = _write_lenses(tmp_path, broken=_LENS.replace(old, new))

    with pytest.raises(ValueError, match=f"broken.yaml: .*{message}"):
        load_lenses(pack, load_fact_schema(pack_dir))


def test_lens_id가_겹치거나_렌즈가_없으면_거부한다(tmp_path: Path, pack_dir: Path) -> None:
    schema = load_fact_schema(pack_dir)
    pack = _write_lenses(tmp_path, first=_LENS, second=_LENS)

    with pytest.raises(ValueError, match="lens_id 가 겹친다: sample"):
        load_lenses(pack, schema)
    with pytest.raises(ValueError, match="렌즈가 없다"):
        load_lenses(tmp_path, schema)
