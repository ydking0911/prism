import json
from pathlib import Path

import pytest

from prism.domain.chunk import SourceRecord
from prism.infrastructure.topic_pack import (
    list_incident_ids,
    load_chunk_max_chars,
    load_common_records,
    load_fact_schema,
    load_incident,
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
