"""원천 데이터를 chunk로 만들어 저장하는 유스케이스."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from prism.application.ports import Embedder, Tokenizer
from prism.domain.chunk import Chunk, ChunkRepository, SourceRecord, split_record
from prism.domain.incident import Incident, IncidentRepository


@dataclass(frozen=True, slots=True)
class IngestResult:
    saved: int
    removed: int
    embedded: bool


async def ingest_records(
    *,
    incident: Incident | None,
    records: Sequence[SourceRecord],
    source_visibility: Mapping[str, str],
    max_chunk_chars: int,
    tokenizer: Tokenizer,
    embedder: Embedder | None,
    incidents: IncidentRepository,
    chunks: ChunkRepository,
) -> IngestResult:
    """한 범위의 원천 데이터를 수집한다. incident 가 없으면 공통 문서로 저장한다.

    공개 등급은 출처 종류로만 정한다. 등급을 모르는 출처가 하나라도 있으면 아무것도 저장하지 않는다.
    embedder 가 없으면 임베딩만 빼고 저장한다.
    """
    unknown = sorted({record.source_type for record in records} - source_visibility.keys())
    if unknown:
        raise ValueError(f"공개 등급이 정해지지 않은 출처다: {', '.join(unknown)}")

    pieces = [piece for record in records for piece in split_record(record, max_chunk_chars)]
    refs = [piece.source_ref for piece in pieces]
    duplicated = sorted({ref for ref in refs if refs.count(ref) > 1})
    if duplicated:
        raise ValueError(f"source_ref 가 겹친다: {', '.join(duplicated)}")

    embeddings: list[list[float]] | None = None
    if embedder is not None and pieces:
        embeddings = await embedder.embed_documents([piece.content for piece in pieces])
        if len(embeddings) != len(pieces):
            raise ValueError(f"임베딩 {len(embeddings)}개가 왔다. chunk는 {len(pieces)}개다")

    built = [
        Chunk(
            incident_id=incident.incident_id if incident else None,
            source_type=piece.source_type,
            source_ref=piece.source_ref,
            content=piece.content,
            search_tokens=tuple(tokenizer.tokenize(piece.content)),
            occurred_at=piece.occurred_at,
            visibility=source_visibility[piece.source_type],
            embedding=tuple(embeddings[index]) if embeddings is not None else None,
        )
        for index, piece in enumerate(pieces)
    ]

    if incident is not None:
        await incidents.save(incident)
    removed = await chunks.replace_scope(incident.incident_id if incident else None, built)
    return IngestResult(saved=len(built), removed=removed, embedded=embeddings is not None)
