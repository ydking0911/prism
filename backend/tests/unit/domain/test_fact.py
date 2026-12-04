from datetime import UTC, datetime

import pytest

from prism.domain.fact import (
    Conflict,
    Fact,
    FactSchema,
    FactSource,
    FactTypeSpec,
    FactValue,
    Observation,
    ValueSpec,
    is_grounded,
    minutes_between,
    normalize_value,
    resolve,
)

_SCHEMA = FactSchema(source_types=("log", "alert", "ticket", "voc"), fact_types={})


def _observation(v: object, source_ref: str, key: str = "start") -> Observation:
    source_type = source_ref.split(":")[0]
    return Observation(key, v, source_ref, source_type, f"{source_ref} 의 원문")  # type: ignore[arg-type]


def _fact(**overrides: object) -> Fact:
    fields: dict[str, object] = {
        "fact_id": "F-INC1-01",
        "incident_id": "INC-1",
        "type": "impact_scope",
        "statement": "로그인 요청 일부가 실패함",
        "visibility": "public",
        "values": {},
        "sources": (FactSource("log:gw/1", "원문"),),
    }
    return Fact(**(fields | overrides))  # type: ignore[arg-type]


def test_시각은_분_단위의_한국_시각으로_맞춘다() -> None:
    assert normalize_value("time", "2026-12-01T05:02:31Z") == "2026-12-01T14:02:00+09:00"
    assert normalize_value("time", "2026-12-01T14:02:05+09:00") == "2026-12-01T14:02:00+09:00"


@pytest.mark.parametrize(
    ("kind", "raw"),
    [
        ("time", "14:02"),
        ("time", "2026-12-01T14:02:00"),
        ("time", 1402),
        ("duration", 1.5),
        ("duration", -1),
        ("count", True),
        ("count", "27"),
        ("percent", 18),
        ("percent", "0.18"),
        ("id", ""),
        ("id", True),
        ("id", 3.5),
        ("count", float("inf")),
        ("unknown", "x"),
    ],
)
def test_형식이_틀린_값은_거부한다(kind: str, raw: object) -> None:
    with pytest.raises(ValueError):
        normalize_value(kind, raw)


def test_수와_식별자는_저장_형식으로_맞춘다() -> None:
    assert normalize_value("duration", 39.0) == 39
    assert normalize_value("count", 1240) == 1240
    assert normalize_value("percent", 0.18) == 0.18
    assert normalize_value("id", " v2.3.1 ") == "v2.3.1"
    assert normalize_value("id", 4411) == "4411"


@pytest.mark.parametrize(
    ("kind", "value", "excerpt"),
    [
        ("time", "2026-12-01T14:05:00+09:00", "14:05부터 로그인 오류가 발생하고 있습니다."),
        ("count", 1240, "status=5xx ratio=0.18 count=1240"),
        ("count", 1240, "오류 1,240건"),
        ("percent", 0.18, "status=5xx ratio=0.18 count=1240"),
        ("percent", 0.18, "오류율 18%"),
        ("duration", 43, "허용 중단 시간은 43분이다."),
        ("id", "v2.3.1", "deploy login-svc v2.3.1 commit=a1b9c3e"),
    ],
)
def test_발췌에_적힌_값은_인정한다(kind: str, value: str | int | float, excerpt: str) -> None:
    assert is_grounded(kind, value, excerpt, None)


@pytest.mark.parametrize(
    ("kind", "value", "excerpt"),
    [
        ("time", "2026-12-01T14:05:00+09:00", "로그인 오류가 발생하고 있습니다."),
        ("count", 1240, "오류가 많이 발생함"),
        ("count", 18, "오류율 18%"),
        ("count", 4, "CS 문의 27건, 첫 문의 14:04."),
        ("count", 1, "deploy login-svc v2.3.1"),
        ("time", "2026-12-01T02:11:00+09:00", "14:02:11 ERROR api-gw-03"),
        ("percent", 0.18, "오류 18건"),
        ("duration", 39, "허용 중단 시간은 43분이다."),
        ("id", "v2.3.1", "deploy login-svc v2.3.0"),
    ],
)
def test_발췌에_없는_값은_인정하지_않는다(
    kind: str, value: str | int | float, excerpt: str
) -> None:
    assert not is_grounded(kind, value, excerpt, None)


def test_시각은_원문의_기록_시각과_같아도_인정한다() -> None:
    recorded = datetime(2026, 12, 1, 5, 41, 20, tzinfo=UTC)

    assert is_grounded("time", "2026-12-01T14:41:00+09:00", "[RESOLVED] 정상화", recorded)
    assert not is_grounded("time", "2026-12-01T14:40:00+09:00", "[RESOLVED] 정상화", recorded)


def test_발췌에_시각이_있으면_기록_시각으로_대신하지_않는다() -> None:
    recorded = datetime(2026, 12, 1, 5, 7, tzinfo=UTC)

    assert is_grounded("time", "2026-12-01T14:05:00+09:00", "14:05부터 오류 발생", recorded)
    assert not is_grounded("time", "2026-12-01T14:07:00+09:00", "14:05부터 오류 발생", recorded)


def test_발췌의_시각은_기록한_날이나_그_전날의_것만_인정한다() -> None:
    recorded = datetime(2026, 12, 1, 15, 10, tzinfo=UTC)  # 한국 시각 12월 2일 00:10

    assert is_grounded("time", "2026-12-02T00:05:00+09:00", "00:05에 복구", recorded)
    assert is_grounded("time", "2026-12-01T23:58:00+09:00", "23:58부터 오류", recorded)
    assert not is_grounded("time", "2026-11-30T23:58:00+09:00", "23:58부터 오류", recorded)
    assert not is_grounded("time", "2026-12-03T00:05:00+09:00", "00:05에 복구", recorded)


def test_두_시각의_차이를_분으로_계산한다() -> None:
    assert minutes_between("2026-12-01T14:02:00+09:00", "2026-12-01T14:41:00+09:00") == 39
    with pytest.raises(ValueError):
        minutes_between("2026-12-01T14:41:00+09:00", "2026-12-01T14:02:00+09:00")


def test_우선순위가_높은_출처의_값을_확정하고_나머지를_충돌로_남긴다() -> None:
    resolution = resolve(
        [
            _observation("14:05", "ticket:OPS-1#c1"),
            _observation("14:02", "log:gw/1"),
            _observation("14:04", "voc:V-1"),
        ],
        _SCHEMA.source_rank,
    )

    assert resolution.adopted.source_ref == "log:gw/1"
    assert [(conflict.v, conflict.source_ref) for conflict in resolution.conflicts] == [
        ("14:05", "ticket:OPS-1#c1"),
        ("14:04", "voc:V-1"),
    ]
    assert all(conflict.adopted_source_ref == "log:gw/1" for conflict in resolution.conflicts)
    assert all(conflict.resolved_by == "source_priority" for conflict in resolution.conflicts)


def test_같은_값을_말한_출처는_충돌이_아니다() -> None:
    resolution = resolve(
        [_observation("14:02", "alert:a/1"), _observation("14:02", "log:gw/1")],
        _SCHEMA.source_rank,
    )

    assert resolution.adopted.source_ref == "log:gw/1"
    assert [observation.source_ref for observation in resolution.agreeing] == ["alert:a/1"]
    assert resolution.conflicts == ()


def test_우선순위가_같으면_먼저_온_관측을_쓴다() -> None:
    resolution = resolve(
        [_observation("14:02", "log:gw/1"), _observation("14:03", "log:gw/2")],
        _SCHEMA.source_rank,
    )

    assert resolution.adopted.v == "14:02"
    assert [conflict.v for conflict in resolution.conflicts] == ["14:03"]


def test_확정값의_출처가_다른_값도_말했으면_충돌로_남긴다() -> None:
    resolution = resolve(
        [_observation("14:02", "log:gw/1"), _observation("14:03", "log:gw/1")],
        _SCHEMA.source_rank,
    )

    assert resolution.adopted.v == "14:02"
    assert resolution.agreeing == ()
    assert [(conflict.v, conflict.source_ref) for conflict in resolution.conflicts] == [
        ("14:03", "log:gw/1")
    ]


def test_같은_출처가_같은_값을_두_번_말해도_충돌은_하나다() -> None:
    resolution = resolve(
        [
            _observation("14:02", "log:gw/1"),
            _observation("14:05", "ticket:OPS-1#c1"),
            _observation("14:05", "ticket:OPS-1#c1"),
        ],
        _SCHEMA.source_rank,
    )

    assert len(resolution.conflicts) == 1


def test_우선순위가_없는_출처와_섞인_값_이름은_거부한다() -> None:
    with pytest.raises(ValueError):
        resolve([_observation("14:02", "wiki:page")], _SCHEMA.source_rank)
    with pytest.raises(ValueError):
        resolve(
            [_observation("14:02", "log:gw/1"), _observation("14:41", "log:gw/2", key="end")],
            _SCHEMA.source_rank,
        )
    with pytest.raises(ValueError):
        resolve([], _SCHEMA.source_rank)


def test_값의_등급은_Fact의_등급보다_낮을_수_없다() -> None:
    with pytest.raises(ValueError):
        FactTypeSpec("change", "변경", "internal", {"version": ValueSpec("id", "public")})
    with pytest.raises(ValueError):
        _fact(visibility="internal", values={"version": FactValue("v1", "id", None, "cs")})


def test_값_정의의_형식을_검사한다() -> None:
    with pytest.raises(ValueError):
        ValueSpec("money", "public")
    with pytest.raises(ValueError):
        ValueSpec("count", "public")
    with pytest.raises(ValueError):
        ValueSpec("id", "public", unit="건")
    with pytest.raises(ValueError):
        ValueSpec("count", "public", unit="건", minutes_between=("start", "end"))
    with pytest.raises(ValueError):
        FactTypeSpec(
            "impact_scope",
            "영향",
            "public",
            {
                "start": ValueSpec("time", "public"),
                "duration": ValueSpec("duration", "public", minutes_between=("start", "end")),
            },
        )


def test_Fact는_근거가_있어야_하고_statement에_숫자를_쓰지_않는다() -> None:
    assert _fact().sources
    with pytest.raises(ValueError):
        _fact(sources=())
    with pytest.raises(ValueError):
        _fact(statement="오류가 1240건 발생함")
    with pytest.raises(ValueError):
        _fact(statement=" ")
    with pytest.raises(ValueError):
        _fact(confidence=1.2)


def test_충돌의_확정값_출처는_근거에_있어야_한다() -> None:
    values = {"start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public")}
    conflict = Conflict("start", "2026-12-01T14:05:00+09:00", "ticket:OPS-1#c1", "원문", "log:gw/9")

    with pytest.raises(ValueError):
        _fact(values=values, conflicts=(conflict,))
    with pytest.raises(ValueError):
        _fact(conflicts=(conflict,))
