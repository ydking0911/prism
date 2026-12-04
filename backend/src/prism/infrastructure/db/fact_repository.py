from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.fact import Fact
from prism.infrastructure.db.chunk import ChunkRow
from prism.infrastructure.db.fact import FactRow
from prism.infrastructure.db.fact_source import FactSourceRow


class SqlFactRepository:
    """세션을 받아 쓰기만 한다. 커밋은 호출한 쪽이 한다."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def replace_incident(self, incident_id: str, facts: list[Fact]) -> int:
        chunk_ids = await self._chunk_ids(incident_id, facts)
        # fact_sources 는 ON DELETE CASCADE 로 함께 지워진다.
        deleted = await self._session.execute(
            delete(FactRow).where(FactRow.incident_id == incident_id)
        )
        if not facts:
            return deleted.rowcount

        await self._session.execute(
            insert(FactRow),
            [
                {
                    "fact_id": fact.fact_id,
                    "incident_id": incident_id,
                    "type": fact.type,
                    "statement": fact.statement,
                    "visibility": fact.visibility,
                    "fact_values": {
                        key: {
                            "v": value.v,
                            "kind": value.kind,
                            "unit": value.unit,
                            "visibility": value.visibility,
                        }
                        for key, value in fact.values.items()
                    },
                    "conflicts": [
                        {
                            "key": conflict.key,
                            "v": conflict.v,
                            "source_ref": conflict.source_ref,
                            "excerpt": conflict.excerpt,
                            "adopted_source_ref": conflict.adopted_source_ref,
                            "resolved_by": conflict.resolved_by,
                        }
                        for conflict in fact.conflicts
                    ],
                    "confidence": fact.confidence,
                    "related_fact_ids": list(fact.related_fact_ids),
                }
                for fact in facts
            ],
        )
        await self._session.execute(
            insert(FactSourceRow),
            [
                {
                    "fact_id": fact.fact_id,
                    "chunk_id": chunk_ids[source.source_ref],
                    "excerpt": source.excerpt,
                }
                for fact in facts
                for source in fact.sources
            ],
        )
        return deleted.rowcount

    async def _chunk_ids(self, incident_id: str, facts: list[Fact]) -> dict[str, int]:
        """근거의 source_ref 를 chunk ID로 바꾼다. 그 장애와 공통 문서의 chunk만 인정한다."""
        wrong = sorted({fact.fact_id for fact in facts if fact.incident_id != incident_id})
        if wrong:
            raise ValueError(f"다른 장애의 Fact다: {', '.join(wrong)}")
        refs = {source.source_ref for fact in facts for source in fact.sources}
        if not refs:
            return {}
        rows = await self._session.execute(
            select(ChunkRow.source_ref, ChunkRow.id).where(
                ChunkRow.source_ref.in_(refs),
                (ChunkRow.incident_id == incident_id) | ChunkRow.incident_id.is_(None),
            )
        )
        found = {row.source_ref: row.id for row in rows}
        missing = sorted(refs - found.keys())
        if missing:
            raise ValueError(f"chunk가 없는 source_ref 다: {', '.join(missing)}")
        return found
