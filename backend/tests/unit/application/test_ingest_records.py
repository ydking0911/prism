from datetime import UTC, datetime

import pytest

from prism.application.ingest_records import IngestResult, ingest_records
from prism.domain.chunk import EMBEDDING_DIMENSIONS, Chunk, SourceRecord
from prism.domain.incident import Incident

_VISIBILITY = {"log": "internal", "voc": "cs"}
_AT = datetime(2026, 12, 1, 14, 2, tzinfo=UTC)


class _Tokenizer:
    def tokenize(self, text: str) -> list[str]:
        return text.split()


class _Embedder:
    def __init__(self, missing: int = 0) -> None:
        self.texts: list[str] = []
        self._missing = missing

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.texts = texts
        count = len(texts) - self._missing
        return [[float(index)] * EMBEDDING_DIMENSIONS for index in range(count)]


class _Incidents:
    def __init__(self) -> None:
        self.saved: list[Incident] = []

    async def save(self, incident: Incident) -> None:
        self.saved.append(incident)


class _Chunks:
    def __init__(self) -> None:
        self.calls: list[tuple[str | None, list[Chunk]]] = []

    async def replace_scope(self, incident_id: str | None, chunks: list[Chunk]) -> int:
        self.calls.append((incident_id, chunks))
        return 2


def _incident() -> Incident:
    return Incident(
        incident_id="INC-1",
        title="로그인 오류",
        status="ongoing",
        started_at=_AT,
        ended_at=None,
        topic_pack="incident",
    )


def _records() -> list[SourceRecord]:
    return [
        SourceRecord("log", "log:gw/1", _AT, "ERROR 세션 검증 실패"),
        SourceRecord("voc", "voc:V-1", _AT, "로그인이 안 돼요"),
    ]


async def _ingest(
    incidents: _Incidents,
    chunks: _Chunks,
    *,
    incident: Incident | None,
    records: list[SourceRecord],
    embedder: _Embedder | None = None,
    max_chunk_chars: int = 100,
) -> IngestResult:
    return await ingest_records(
        incident=incident,
        records=records,
        source_visibility=_VISIBILITY,
        max_chunk_chars=max_chunk_chars,
        tokenizer=_Tokenizer(),
        embedder=embedder,
        incidents=incidents,
        chunks=chunks,
    )


async def test_공개_등급은_출처_종류로_정한다() -> None:
    incidents, chunks = _Incidents(), _Chunks()

    await _ingest(incidents, chunks, incident=_incident(), records=_records())

    scope, saved = chunks.calls[0]
    assert scope == "INC-1"
    assert incidents.saved == [_incident()]
    assert [(chunk.source_ref, chunk.visibility) for chunk in saved] == [
        ("log:gw/1", "internal"),
        ("voc:V-1", "cs"),
    ]
    assert all(chunk.incident_id == "INC-1" for chunk in saved)
    assert saved[0].search_tokens == ("ERROR", "세션", "검증", "실패")


async def test_등급을_모르는_출처가_있으면_아무것도_저장하지_않는다() -> None:
    incidents, chunks = _Incidents(), _Chunks()
    records = [*_records(), SourceRecord("memo", "memo:1", None, "메모")]

    with pytest.raises(ValueError, match="memo"):
        await _ingest(incidents, chunks, incident=_incident(), records=records)

    assert incidents.saved == []
    assert chunks.calls == []


async def test_source_ref가_겹치면_아무것도_저장하지_않는다() -> None:
    incidents, chunks = _Incidents(), _Chunks()
    records = [_records()[0], _records()[0]]

    with pytest.raises(ValueError, match="log:gw/1"):
        await _ingest(incidents, chunks, incident=_incident(), records=records)

    assert chunks.calls == []


async def test_임베더가_없으면_임베딩만_빼고_저장한다() -> None:
    incidents, chunks = _Incidents(), _Chunks()

    result = await _ingest(incidents, chunks, incident=_incident(), records=_records())

    assert [chunk.embedding for chunk in chunks.calls[0][1]] == [None, None]
    assert result == IngestResult(saved=2, removed=2, embedded=False)


async def test_임베더가_있으면_나눈_조각마다_임베딩을_붙인다() -> None:
    incidents, chunks, embedder = _Incidents(), _Chunks(), _Embedder()
    records = [SourceRecord("log", "log:gw/1", _AT, "첫째 줄\n둘째 줄")]

    result = await _ingest(
        incidents,
        chunks,
        incident=_incident(),
        records=records,
        embedder=embedder,
        max_chunk_chars=5,
    )

    saved = chunks.calls[0][1]
    assert embedder.texts == ["첫째 줄", "둘째 줄"]
    assert [chunk.source_ref for chunk in saved] == ["log:gw/1~1", "log:gw/1~2"]
    assert [chunk.embedding and chunk.embedding[0] for chunk in saved] == [0.0, 1.0]
    assert result.embedded is True


async def test_임베딩_개수가_모자라면_저장하지_않는다() -> None:
    incidents, chunks = _Incidents(), _Chunks()

    with pytest.raises(ValueError, match="임베딩"):
        await _ingest(
            incidents,
            chunks,
            incident=_incident(),
            records=_records(),
            embedder=_Embedder(missing=1),
        )

    assert chunks.calls == []


async def test_장애가_없으면_공통_문서로_저장한다() -> None:
    incidents, chunks = _Incidents(), _Chunks()

    await _ingest(incidents, chunks, incident=None, records=_records())

    scope, saved = chunks.calls[0]
    assert scope is None
    assert incidents.saved == []
    assert all(chunk.incident_id is None for chunk in saved)
