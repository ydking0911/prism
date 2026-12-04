from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.chunk import Chunk, SourceRecord
from prism.infrastructure.db.chunk import ChunkRow


class SqlChunkRepository:
    """세션을 받아 쓰기만 한다. 커밋은 호출한 쪽이 한다."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def replace_scope(self, incident_id: str | None, chunks: list[Chunk]) -> int:
        in_scope = (
            ChunkRow.incident_id.is_(None)
            if incident_id is None
            else ChunkRow.incident_id == incident_id
        )
        kept_refs = [chunk.source_ref for chunk in chunks]
        # source_ref 는 전체에서 하나다. 다른 범위의 chunk를 조용히 가져오지 않는다.
        taken = await self._session.scalars(
            select(ChunkRow.source_ref)
            .where(ChunkRow.source_ref.in_(kept_refs), ~in_scope)
            .order_by(ChunkRow.source_ref)
        )
        if conflicts := taken.all():
            raise ValueError(f"다른 범위에 이미 있는 source_ref 다: {', '.join(conflicts)}")
        deleted = await self._session.execute(
            delete(ChunkRow).where(in_scope, ChunkRow.source_ref.not_in(kept_refs))
        )
        if not chunks:
            return deleted.rowcount

        statement = insert(ChunkRow).values(
            [
                {
                    "incident_id": chunk.incident_id,
                    "source_type": chunk.source_type,
                    "source_ref": chunk.source_ref,
                    "content": chunk.content,
                    "search_tokens": " ".join(chunk.search_tokens),
                    "occurred_at": chunk.occurred_at,
                    "visibility": chunk.visibility,
                    "embedding": list(chunk.embedding) if chunk.embedding is not None else None,
                }
                for chunk in chunks
            ]
        )
        new = statement.excluded
        await self._session.execute(
            statement.on_conflict_do_update(
                constraint="uq_chunks_source_ref",
                set_={
                    "incident_id": new.incident_id,
                    "source_type": new.source_type,
                    "content": new.content,
                    "search_tokens": new.search_tokens,
                    "occurred_at": new.occurred_at,
                    "visibility": new.visibility,
                    # 새 임베딩이 없을 때는 원문이 그대로인 경우에만 기존 임베딩을 남긴다.
                    "embedding": case(
                        (new.embedding.is_not(None), new.embedding),
                        (ChunkRow.content == new.content, ChunkRow.embedding),
                        else_=None,
                    ),
                    "updated_at": func.now(),
                },
            )
        )
        return deleted.rowcount

    async def list_for_incident(self, incident_id: str) -> list[SourceRecord]:
        rows = await self._session.execute(
            select(
                ChunkRow.source_type, ChunkRow.source_ref, ChunkRow.occurred_at, ChunkRow.content
            )
            .where((ChunkRow.incident_id == incident_id) | ChunkRow.incident_id.is_(None))
            .order_by(ChunkRow.occurred_at.asc().nulls_last(), ChunkRow.source_ref)
        )
        return [
            SourceRecord(
                source_type=row.source_type,
                source_ref=row.source_ref,
                occurred_at=row.occurred_at,
                content=row.content,
            )
            for row in rows
        ]
