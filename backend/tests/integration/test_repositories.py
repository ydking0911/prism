import subprocess
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.chunk import EMBEDDING_DIMENSIONS, Chunk
from prism.domain.fact import Conflict, Fact, FactSource, FactValue
from prism.domain.incident import Incident
from prism.infrastructure.config import load_settings
from prism.infrastructure.db import (
    ChunkRow,
    FactRow,
    FactSourceRow,
    IncidentRow,
    SqlChunkRepository,
    SqlFactRepository,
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


async def test_장애의_chunk와_공통_문서를_시각_순서로_돌려준다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, incident_id=_OTHER_INCIDENT_ID)
    repository = SqlChunkRepository(session)
    await repository.replace_scope(
        _OTHER_INCIDENT_ID, [_chunk("other", incident_id=_OTHER_INCIDENT_ID)]
    )
    await repository.replace_scope(_INCIDENT_ID, [_chunk("b", "나중 원문"), _chunk("a")])

    listed = await repository.list_for_incident(_INCIDENT_ID)

    mine = [record for record in listed if record.source_ref.startswith(_REF_PREFIX)]
    assert [(record.source_ref, record.content) for record in mine] == [
        (f"{_REF_PREFIX}a", "원문"),
        (f"{_REF_PREFIX}b", "나중 원문"),
    ]
    assert all(record.source_type == "log" and record.occurred_at == _AT for record in mine)


def _fact(number: int, *refs: str, incident_id: str = _INCIDENT_ID, **overrides: object) -> Fact:
    fields: dict[str, object] = {
        "fact_id": f"F-TESTREPO-{number:02d}",
        "incident_id": incident_id,
        "type": "impact_scope",
        "statement": "로그인 요청 일부가 실패함",
        "visibility": "public",
        "values": {},
        "sources": tuple(FactSource(f"{_REF_PREFIX}{ref}", "원문") for ref in refs),
        "confidence": 0.9,
    }
    return Fact(**(fields | overrides))  # type: ignore[arg-type]


async def _fact_rows(session: AsyncSession) -> dict[str, FactRow]:
    session.expire_all()
    found = await session.scalars(select(FactRow).where(FactRow.fact_id.like("F-TESTREPO-%")))
    return {row.fact_id: row for row in found}


async def _excerpts(session: AsyncSession) -> list[tuple[str, str, str]]:
    found = await session.execute(
        select(FactSourceRow.fact_id, ChunkRow.source_ref, FactSourceRow.excerpt)
        .join(ChunkRow, ChunkRow.id == FactSourceRow.chunk_id)
        .where(FactSourceRow.fact_id.like("F-TESTREPO-%"))
        .order_by(FactSourceRow.fact_id, ChunkRow.source_ref)
    )
    return [(row.fact_id, row.source_ref.removeprefix(_REF_PREFIX), row.excerpt) for row in found]


async def test_Fact를_값과_충돌과_근거까지_저장한다(session: AsyncSession) -> None:
    await _save_incident(session)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(None, [_chunk("common", incident_id=None)])
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log"), _chunk("ticket")])
    fact = _fact(
        1,
        "log",
        "common",
        values={
            "start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public"),
            "error_rate": FactValue(0.18, "percent", None, "internal"),
        },
        conflicts=(
            Conflict(
                "start",
                "2026-12-01T14:05:00+09:00",
                f"{_REF_PREFIX}ticket",
                "14:05부터",
                f"{_REF_PREFIX}log",
            ),
        ),
        related_fact_ids=("F-TESTREPO-02",),
    )

    removed = await SqlFactRepository(session).replace_incident(
        _INCIDENT_ID, [fact, _fact(2, "log")]
    )

    row = (await _fact_rows(session))["F-TESTREPO-01"]
    assert removed == 0
    assert (row.incident_id, row.type, row.visibility) == (_INCIDENT_ID, "impact_scope", "public")
    assert row.fact_values == {
        "start": {
            "v": "2026-12-01T14:02:00+09:00",
            "kind": "time",
            "unit": None,
            "visibility": "public",
        },
        "error_rate": {"v": 0.18, "kind": "percent", "unit": None, "visibility": "internal"},
    }
    assert row.conflicts == [
        {
            "key": "start",
            "v": "2026-12-01T14:05:00+09:00",
            "source_ref": f"{_REF_PREFIX}ticket",
            "excerpt": "14:05부터",
            "adopted_source_ref": f"{_REF_PREFIX}log",
            "resolved_by": "source_priority",
        }
    ]
    assert row.confidence == pytest.approx(0.9)
    assert row.related_fact_ids == ["F-TESTREPO-02"]
    assert await _excerpts(session) == [
        ("F-TESTREPO-01", "common", "원문"),
        ("F-TESTREPO-01", "log", "원문"),
        ("F-TESTREPO-02", "log", "원문"),
    ]


async def test_다시_추출하면_그_장애의_Fact만_통째로_바꾼다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, incident_id=_OTHER_INCIDENT_ID)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log")])
    await chunks.replace_scope(
        _OTHER_INCIDENT_ID, [_chunk("other", incident_id=_OTHER_INCIDENT_ID)]
    )
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [_fact(1, "log"), _fact(2, "log")])
    await repository.replace_incident(
        _OTHER_INCIDENT_ID, [_fact(9, "other", incident_id=_OTHER_INCIDENT_ID)]
    )

    removed = await repository.replace_incident(_INCIDENT_ID, [_fact(3, "log")])

    assert removed == 2
    assert sorted(await _fact_rows(session)) == ["F-TESTREPO-03", "F-TESTREPO-09"]
    assert await _excerpts(session) == [
        ("F-TESTREPO-03", "log", "원문"),
        ("F-TESTREPO-09", "other", "원문"),
    ]


async def test_빈_목록을_주면_그_장애의_Fact를_비운다(session: AsyncSession) -> None:
    await _save_incident(session)
    await SqlChunkRepository(session).replace_scope(_INCIDENT_ID, [_chunk("log")])
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [_fact(1, "log")])

    removed = await repository.replace_incident(_INCIDENT_ID, [])

    assert removed == 1
    assert await _fact_rows(session) == {}


async def test_근거의_chunk가_없으면_기존_Fact를_지우지_않고_멈춘다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, incident_id=_OTHER_INCIDENT_ID)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log")])
    await chunks.replace_scope(
        _OTHER_INCIDENT_ID, [_chunk("other", incident_id=_OTHER_INCIDENT_ID)]
    )
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [_fact(1, "log")])

    with pytest.raises(ValueError, match=f"{_REF_PREFIX}missing"):
        await repository.replace_incident(_INCIDENT_ID, [_fact(2, "missing")])
    # 다른 장애의 chunk는 근거로 쓸 수 없다.
    with pytest.raises(ValueError, match=f"{_REF_PREFIX}other"):
        await repository.replace_incident(_INCIDENT_ID, [_fact(2, "other")])
    with pytest.raises(ValueError, match="F-TESTREPO-02"):
        await repository.replace_incident(
            _INCIDENT_ID, [_fact(2, "log", incident_id=_OTHER_INCIDENT_ID)]
        )

    assert sorted(await _fact_rows(session)) == ["F-TESTREPO-01"]


async def test_chunk가_지워지면_그_근거_연결도_지워진다(session: AsyncSession) -> None:
    await _save_incident(session)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log"), _chunk("ticket")])
    await SqlFactRepository(session).replace_incident(_INCIDENT_ID, [_fact(1, "log", "ticket")])

    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log")])

    assert await _excerpts(session) == [("F-TESTREPO-01", "log", "원문")]


async def test_장애의_Fact를_저장한_그대로_fact_id_순서로_돌려준다(session: AsyncSession) -> None:
    await _save_incident(session)
    await _save_incident(session, incident_id=_OTHER_INCIDENT_ID)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(None, [_chunk("common", incident_id=None)])
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log"), _chunk("ticket")])
    await chunks.replace_scope(
        _OTHER_INCIDENT_ID, [_chunk("other", incident_id=_OTHER_INCIDENT_ID)]
    )
    first = _fact(
        1,
        "log",
        "common",
        values={
            "start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public"),
            "error_rate": FactValue(0.18, "percent", None, "internal"),
            "count": FactValue(1240, "count", "건", "internal"),
        },
        conflicts=(
            Conflict(
                "start",
                "2026-12-01T14:05:00+09:00",
                f"{_REF_PREFIX}ticket",
                "14:05부터",
                f"{_REF_PREFIX}log",
            ),
        ),
        related_fact_ids=("F-TESTREPO-02",),
    )
    second = _fact(2, "log", type="status", visibility="cs", confidence=1.0)
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [second, first])
    await repository.replace_incident(
        _OTHER_INCIDENT_ID, [_fact(3, "other", incident_id=_OTHER_INCIDENT_ID)]
    )

    found = await repository.list_for_incident(_INCIDENT_ID)

    assert [fact.fact_id for fact in found] == ["F-TESTREPO-01", "F-TESTREPO-02"]
    assert found[0] == replace(first, confidence=found[0].confidence)
    assert found[0].confidence == pytest.approx(0.9)
    assert found[1] == second
    assert await repository.list_for_incident("INC-TEST-REPO-NONE") == []


async def test_근거가_남지_않은_Fact가_있으면_알린다(session: AsyncSession) -> None:
    await _save_incident(session)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log"), _chunk("ticket")])
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [_fact(1, "log"), _fact(2, "ticket")])

    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log")])

    with pytest.raises(ValueError, match="근거가 남지 않은 Fact가 있다: F-TESTREPO-02"):
        await repository.list_for_incident(_INCIDENT_ID)


async def test_확정값의_출처가_지워진_Fact가_있으면_다시_추출하라고_알린다(
    session: AsyncSession,
) -> None:
    await _save_incident(session)
    chunks = SqlChunkRepository(session)
    await chunks.replace_scope(_INCIDENT_ID, [_chunk("log"), _chunk("ticket")])
    fact = _fact(
        1,
        "log",
        "ticket",
        values={"start": FactValue("2026-12-01T14:02:00+09:00", "time", None, "public")},
        conflicts=(
            Conflict(
                "start",
                "2026-12-01T14:05:00+09:00",
                f"{_REF_PREFIX}ticket",
                "14:05부터",
                f"{_REF_PREFIX}log",
            ),
        ),
    )
    repository = SqlFactRepository(session)
    await repository.replace_incident(_INCIDENT_ID, [fact])

    await chunks.replace_scope(_INCIDENT_ID, [_chunk("ticket")])

    with pytest.raises(ValueError, match=f"{_INCIDENT_ID}: 저장된 Fact가 깨졌다.*다시 추출"):
        await repository.list_for_incident(_INCIDENT_ID)
