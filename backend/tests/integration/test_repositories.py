import subprocess
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.chunk import EMBEDDING_DIMENSIONS, Chunk
from prism.domain.incident import Incident
from prism.infrastructure.config import load_settings
from prism.infrastructure.db import (
    ChunkRow,
    IncidentRow,
    SqlChunkRepository,
    SqlIncidentRepository,
    create_engine,
)

_AT = datetime(2026, 12, 1, 14, 2, tzinfo=UTC)
_INCIDENT_ID = "INC-TEST-REPO"
_OTHER_INCIDENT_ID = "INC-TEST-REPO-2"
_REF_PREFIX = "log:repo-test/"


@pytest.fixture(scope="module", autouse=True)
def _migrated(backend_root: Path) -> None:
    subprocess.run(["alembic", "upgrade", "head"], cwd=backend_root, check=True)


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    """테스트가 쓴 행은 끝나면 되돌린다."""
    engine = create_engine(load_settings())
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(bind=connection, expire_on_commit=False) as opened:
            yield opened
        await transaction.rollback()
    await engine.dispose()


def _vector(position: int) -> tuple[float, ...]:
    return tuple(1.0 if index == position else 0.0 for index in range(EMBEDDING_DIMENSIONS))


def _chunk(
    ref: str,
    content: str = "원문",
    *,
    incident_id: str | None = _INCIDENT_ID,
    embedding: tuple[float, ...] | None = None,
) -> Chunk:
    return Chunk(
        incident_id=incident_id,
        source_type="log",
        source_ref=f"{_REF_PREFIX}{ref}",
        content=content,
        search_tokens=("원문", "토큰"),
        occurred_at=_AT,
        visibility="internal",
        embedding=embedding,
    )


async def _save_incident(
    session: AsyncSession, title: str = "저장소 테스트", incident_id: str = _INCIDENT_ID
) -> None:
    await SqlIncidentRepository(session).save(
        Incident(
            incident_id=incident_id,
            title=title,
            status="ongoing",
            started_at=_AT,
            ended_at=None,
            topic_pack="incident",
        )
    )


async def _rows(session: AsyncSession) -> dict[str, ChunkRow]:
    session.expire_all()
    found = await session.scalars(
        select(ChunkRow).where(ChunkRow.source_ref.like(f"{_REF_PREFIX}%"))
    )
    return {row.source_ref.removeprefix(_REF_PREFIX): row for row in found}


async def test_장애를_다시_저장하면_덮어쓴다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, title="바뀐 제목")

    titles = await session.scalars(
        select(IncidentRow.title).where(IncidentRow.incident_id == _INCIDENT_ID)
    )

    assert titles.all() == ["바뀐 제목"]


async def test_같은_데이터를_다시_수집해도_행이_늘지_않는다(session: AsyncSession) -> None:
    await _save_incident(session)
    repository = SqlChunkRepository(session)

    await repository.replace_scope(_INCIDENT_ID, [_chunk("1"), _chunk("2")])
    removed = await repository.replace_scope(_INCIDENT_ID, [_chunk("1", "고친 원문"), _chunk("2")])

    rows = await _rows(session)
    assert removed == 0
    assert sorted(rows) == ["1", "2"]
    assert rows["1"].content == "고친 원문"
    assert rows["1"].search_tokens == "원문 토큰"


async def test_목록에서_빠진_chunk만_지우고_다른_범위는_건드리지_않는다(
    session: AsyncSession,
) -> None:
    await _save_incident(session)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(None, [_chunk("common", incident_id=None)])
    await repository.replace_scope(_INCIDENT_ID, [_chunk("1"), _chunk("2")])

    removed = await repository.replace_scope(_INCIDENT_ID, [_chunk("2")])

    assert removed == 1
    assert sorted(await _rows(session)) == ["2", "common"]


async def test_빈_목록을_주면_그_범위만_비운다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, incident_id=_OTHER_INCIDENT_ID)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(
        _OTHER_INCIDENT_ID, [_chunk("other", incident_id=_OTHER_INCIDENT_ID)]
    )
    await repository.replace_scope(_INCIDENT_ID, [_chunk("1"), _chunk("2")])

    removed = await repository.replace_scope(_INCIDENT_ID, [])

    assert removed == 2
    assert sorted(await _rows(session)) == ["other"]


async def test_다른_범위에_있는_source_ref는_가져오지_않는다(session: AsyncSession) -> None:
    await _save_incident(session)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(_INCIDENT_ID, [_chunk("1", "장애의 원문")])

    with pytest.raises(ValueError, match=f"{_REF_PREFIX}1"):
        await repository.replace_scope(None, [_chunk("1", "공통 문서의 원문", incident_id=None)])

    rows = await _rows(session)
    assert rows["1"].incident_id == _INCIDENT_ID
    assert rows["1"].content == "장애의 원문"


async def test_새_임베딩이_오면_기존_임베딩을_바꾼다(session: AsyncSession) -> None:
    await _save_incident(session)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(_INCIDENT_ID, [_chunk("1", embedding=_vector(0))])

    await repository.replace_scope(_INCIDENT_ID, [_chunk("1", embedding=_vector(5))])

    embedding = (await _rows(session))["1"].embedding
    assert embedding is not None
    assert [float(value) for value in embedding] == list(_vector(5))


async def test_임베딩_없이_다시_수집하면_원문이_같은_chunk만_임베딩을_남긴다(
    session: AsyncSession,
) -> None:
    await _save_incident(session)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(
        _INCIDENT_ID, [_chunk("same", embedding=_vector(0)), _chunk("edited", embedding=_vector(1))]
    )

    await repository.replace_scope(_INCIDENT_ID, [_chunk("same"), _chunk("edited", "고친 원문")])

    rows = await _rows(session)
    assert rows["same"].embedding is not None
    assert [float(value) for value in rows["same"].embedding] == list(_vector(0))
    assert rows["edited"].embedding is None


async def test_임베딩으로_가까운_chunk를_찾는다(session: AsyncSession) -> None:
    await _save_incident(session)
    await SqlChunkRepository(session).replace_scope(
        _INCIDENT_ID,
        [
            _chunk("far", embedding=_vector(5)),
            _chunk("near", embedding=_vector(9)),
            _chunk("none"),
        ],
    )

    nearest = await session.scalars(
        select(ChunkRow.source_ref)
        .where(ChunkRow.incident_id == _INCIDENT_ID, ChunkRow.embedding.is_not(None))
        .order_by(ChunkRow.embedding.cosine_distance(list(_vector(9))))
    )

    assert nearest.all() == [f"{_REF_PREFIX}near", f"{_REF_PREFIX}far"]
