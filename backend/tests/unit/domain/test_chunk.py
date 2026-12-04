from datetime import UTC, datetime

import pytest

from prism.domain.chunk import EMBEDDING_DIMENSIONS, Chunk, SourceRecord, split_record


def _record(content: str, source_ref: str = "ticket:OPS-1#c1") -> SourceRecord:
    return SourceRecord(
        source_type="ticket",
        source_ref=source_ref,
        occurred_at=datetime(2026, 12, 1, 14, 5, tzinfo=UTC),
        content=content,
    )


def test_짧은_원문은_나누지_않는다() -> None:
    record = _record("롤백 완료")

    assert split_record(record, max_chars=100) == [record]


def test_긴_원문은_줄_경계에서_나누고_번호를_붙인다() -> None:
    record = _record("첫째 줄이다\n둘째 줄이다\n\n셋째 줄이다")

    pieces = split_record(record, max_chars=14)

    assert [piece.content for piece in pieces] == ["첫째 줄이다\n둘째 줄이다", "셋째 줄이다"]
    assert [piece.source_ref for piece in pieces] == ["ticket:OPS-1#c1~1", "ticket:OPS-1#c1~2"]
    assert all(piece.occurred_at == record.occurred_at for piece in pieces)


def test_한_줄이_한도를_넘으면_그_줄을_길이로_자른다() -> None:
    pieces = split_record(_record("가나다라마바사"), max_chars=3)

    assert [piece.content for piece in pieces] == ["가나다", "라마바", "사"]


def test_나눈_조각은_한도를_넘지_않고_글자를_잃지_않는다() -> None:
    lines = [f"{number}번째 줄 " + "가" * (number % 7) for number in range(40)]

    pieces = split_record(_record("\n".join(lines)), max_chars=50)

    assert all(len(piece.content) <= 50 for piece in pieces)
    assert "\n".join(piece.content for piece in pieces).splitlines() == [
        line.strip() for line in lines
    ]


def test_들여쓰기는_남긴다() -> None:
    pieces = split_record(_record("Traceback:\n  File a.py\n    raise Error"), max_chars=22)

    assert [piece.content for piece in pieces] == ["Traceback:\n  File a.py", "    raise Error"]


def test_빈_줄을_빼면_한도_안인_원문은_이름을_바꾸지_않는다() -> None:
    pieces = split_record(_record("가나다\n\n\n\n라마바"), max_chars=8)

    assert [(piece.source_ref, piece.content) for piece in pieces] == [
        ("ticket:OPS-1#c1", "가나다\n라마바")
    ]


def test_한도가_0_이하이면_거부한다() -> None:
    with pytest.raises(ValueError):
        split_record(_record("원문"), max_chars=0)


def test_source_ref가_출처_종류로_시작하지_않으면_거부한다() -> None:
    with pytest.raises(ValueError, match="ticket:"):
        _record("원문", source_ref="log:api-gw/1")


def test_빈_원문은_거부한다() -> None:
    with pytest.raises(ValueError, match="비어"):
        _record("  \n ")


def test_시간대가_없는_시각은_거부한다() -> None:
    with pytest.raises(ValueError, match="시간대"):
        SourceRecord(
            source_type="log",
            source_ref="log:a/1",
            occurred_at=datetime(2026, 12, 1, 14, 5),
            content="원문",
        )


def _chunk(*, visibility: str = "internal", embedding: tuple[float, ...] | None = None) -> Chunk:
    return Chunk(
        incident_id=None,
        source_type="runbook",
        source_ref="runbook:RB-1#1",
        content="원문",
        search_tokens=("원문",),
        occurred_at=None,
        visibility=visibility,  # type: ignore[arg-type]
        embedding=embedding,
    )


def test_chunk는_정해진_공개_등급만_받는다() -> None:
    with pytest.raises(ValueError, match="공개 등급"):
        _chunk(visibility="secret")


def test_chunk는_차원이_다른_임베딩을_거부한다() -> None:
    assert _chunk(embedding=(0.0,) * EMBEDDING_DIMENSIONS).embedding is not None
    with pytest.raises(ValueError, match="차원"):
        _chunk(embedding=(0.0,) * 3)
