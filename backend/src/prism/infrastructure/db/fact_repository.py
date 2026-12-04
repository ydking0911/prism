from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.fact import Conflict, Fact, FactSource, FactValue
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

    async def list_for_incident(self, incident_id: str) -> list[Fact]:
        rows = (
            await self._session.scalars(
                select(FactRow).where(FactRow.incident_id == incident_id).order_by(FactRow.fact_id)
            )
        ).all()
        found = await self._session.execute(
            select(FactSourceRow.fact_id, ChunkRow.source_ref, FactSourceRow.excerpt)
            .join(FactRow, FactRow.fact_id == FactSourceRow.fact_id)
            .join(ChunkRow, ChunkRow.id == FactSourceRow.chunk_id)
            .where(FactRow.incident_id == incident_id)
            .order_by(FactSourceRow.id)
        )
        sources: dict[str, list[FactSource]] = {}
        for source in found:
            sources.setdefault(source.fact_id, []).append(
                FactSource(source.source_ref, source.excerpt)
            )

        # chunk가 지워지면 근거 연결도 지워진다. 근거가 없는 Fact는 문서에 쓸 수 없다.
        orphans = [row.fact_id for row in rows if row.fact_id not in sources]
        if orphans:
            raise ValueError(
                f"{incident_id}: 근거가 남지 않은 Fact가 있다: {', '.join(orphans)}. "
                "그 장애의 Fact를 다시 추출한다"
            )
        try:
            return [_to_fact(row, tuple(sources[row.fact_id])) for row in rows]
        except ValueError as error:
            # 근거 일부가 지워져 확정값의 출처가 사라진 경우다.
            raise ValueError(
                f"{incident_id}: 저장된 Fact가 깨졌다 ({error}). 그 장애의 Fact를 다시 추출한다"
            ) from error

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


def _to_fact(row: FactRow, sources: tuple[FactSource, ...]) -> Fact:
    return Fact(
        fact_id=row.fact_id,
        incident_id=row.incident_id,
        type=row.type,
        statement=row.statement,
        visibility=row.visibility,
        values={
            key: FactValue(
                v=value["v"], kind=value["kind"], unit=value["unit"], visibility=value["visibility"]
            )
            for key, value in row.fact_values.items()
        },
        sources=sources,
        conflicts=tuple(Conflict(**conflict) for conflict in row.conflicts),
        confidence=row.confidence,
        related_fact_ids=tuple(row.related_fact_ids),
    )
