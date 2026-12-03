"""Alembic 실행 환경. 접속 정보는 설정 클래스에서, 테이블 정의는 ORM 모델에서 가져온다."""

import asyncio
import logging

from alembic import context
from sqlalchemy.engine import Connection

from prism.infrastructure.config import load_settings
from prism.infrastructure.db import Base, create_engine

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")

target_metadata = Base.metadata


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_engine(load_settings())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("오프라인 모드는 쓰지 않는다. compose의 DB에 연결해서 실행한다.")

asyncio.run(_run_online())
