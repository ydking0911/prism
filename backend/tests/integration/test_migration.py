import re
import subprocess
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from prism.infrastructure.config import load_settings
from prism.infrastructure.db import Base, create_engine


@pytest.fixture(scope="module", autouse=True)
def _migrated(backend_root: Path) -> None:
    subprocess.run(["alembic", "upgrade", "head"], cwd=backend_root, check=True)


@pytest.fixture
async def connection() -> AsyncIterator[AsyncConnection]:
    engine = create_engine(load_settings())
    async with engine.connect() as opened:
        yield opened
    await engine.dispose()


@pytest.fixture(scope="module")
def db_schema(repo_root: Path) -> str:
    return (repo_root / "docs" / "db-schema.md").read_text(encoding="utf-8")


def _head_revision(backend_root: Path) -> str:
    script = ScriptDirectory.from_config(Config(str(backend_root / "alembic.ini")))
    head = script.get_current_head()
    assert head, "마이그레이션 파일이 없다"
    return head


def _documented_columns(db_schema: str) -> dict[str, set[str]]:
    """db-schema.md 의 테이블별 컬럼 이름. 공통 컬럼은 문서 규칙대로 더한다."""
    tables: dict[str, set[str]] = {}
    for section in re.split(r"^## ", db_schema, flags=re.MULTILINE)[1:]:
        name = section.split("\n", 1)[0].strip()
        if not re.fullmatch(r"[a-z_]+", name):
            continue
        column_table = section.split("| 컬럼 |", 1)[1].split("\n\n", 1)[0]
        columns = set(re.findall(r"^\| ([a-z_]+) \|", column_table, re.MULTILINE))
        tables[name] = columns | {"created_at", "updated_at"}
    return tables


async def test_DB가_최신_리비전까지_적용되어_있다(
    connection: AsyncConnection, backend_root: Path
) -> None:
    current = await connection.scalar(text("SELECT version_num FROM alembic_version"))

    assert current == _head_revision(backend_root)


async def test_마이그레이션_결과가_ORM_모델과_같다(connection: AsyncConnection) -> None:
    differences = await connection.run_sync(
        lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata)
    )

    assert differences == []


async def test_vector_확장이_설치되어_있다(connection: AsyncConnection) -> None:
    installed = await connection.scalar(
        text("SELECT count(*) FROM pg_extension WHERE extname = 'vector'")
    )

    assert installed == 1


async def test_공개_등급이_없는_행은_저장되지_않는다(connection: AsyncConnection) -> None:
    insert = text(
        "INSERT INTO chunks (source_type, source_ref, content, search_tokens) "
        "VALUES ('log', 'log:test#1', '원문', '원문')"
    )

    with pytest.raises(IntegrityError):
        await connection.execute(insert)
    await connection.rollback()


def test_DB_스펙의_코드_기준이_최신_리비전과_같다(db_schema: str, backend_root: Path) -> None:
    match = re.search(r"^\| 코드 기준 \| Alembic 리비전 `(\w+)`", db_schema, re.MULTILINE)

    assert match, "db-schema.md 머리말에 리비전 ID가 없다"
    assert match.group(1) == _head_revision(backend_root)


async def test_DB_스펙의_테이블과_컬럼이_실제_DB와_같다(
    connection: AsyncConnection, db_schema: str
) -> None:
    rows = await connection.execute(
        text(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name <> 'alembic_version'"
        )
    )
    actual: dict[str, set[str]] = {}
    for table_name, column_name in rows:
        actual.setdefault(table_name, set()).add(column_name)

    assert actual == _documented_columns(db_schema)
