"""FastAPI 앱을 만든다. 설정과 DB 엔진을 실제 구현과 묶는 곳은 여기 하나다."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from prism.infrastructure.config import load_settings
from prism.infrastructure.db import create_engine
from prism.interfaces.http.health import router as health_router

# docs/api-contract.md 의 버전과 같아야 한다 (docs/CONVENTIONS.md 8.1).
CONTRACT_VERSION = "0.0.1"


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.engine = create_engine(load_settings())
    try:
        yield
    finally:
        await app.state.engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="PRISM API", version=CONTRACT_VERSION, lifespan=_lifespan)
    app.include_router(health_router, prefix="/api")
    return app


app = create_app()
