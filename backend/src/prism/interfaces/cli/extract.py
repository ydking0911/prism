"""Fact 추출 명령. `prism-extract <주제 팩> [장애 ID ...]`"""

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy.exc import DBAPIError

from prism.application.extract_facts import ExtractionResult, extract_facts
from prism.infrastructure.config import Settings, load_settings
from prism.infrastructure.db import (
    SqlChunkRepository,
    SqlFactRepository,
    create_engine,
    create_session_factory,
)
from prism.infrastructure.llm import LanguageModelError, open_claude_model
from prism.infrastructure.topic_pack import list_incident_ids, load_fact_schema

# 이미지 안에서 주제 팩이 놓이는 위치 (backend/Dockerfile)
_DEFAULT_PACKS_DIR = Path("/app/topic_packs")
_LLM_TIMEOUT_SECONDS = 300.0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="prism-extract", description="수집된 chunk에서 Fact를 뽑아 저장한다."
    )
    parser.add_argument("topic_pack", help="주제 팩 이름. 예: incident")
    parser.add_argument("incident_ids", nargs="*", help="추출할 장애 ID. 비우면 전부 추출한다")
    parser.add_argument("--packs-dir", type=Path, default=_DEFAULT_PACKS_DIR)
    args = parser.parse_args(argv)

    try:
        asyncio.run(_run(load_settings(), args.packs_dir / args.topic_pack, args.incident_ids))
    except (ValueError, OSError, LanguageModelError) as error:
        sys.exit(f"추출 실패: {error}")
    except DBAPIError as error:
        # 기본 메시지는 SQL 인자를 통째로 찍는다. 원인만 남긴다.
        sys.exit(f"추출 실패: DB 오류: {error.orig}")


async def _run(settings: Settings, pack_dir: Path, incident_ids: list[str]) -> None:
    if not pack_dir.is_dir():
        raise ValueError(f"{pack_dir}: 주제 팩 폴더가 없다")
    schema = load_fact_schema(pack_dir)
    targets = incident_ids or list_incident_ids(pack_dir)

    api_key = settings.llm_api_key.get_secret_value()
    if not api_key:
        raise ValueError(
            "LLM_API_KEY 가 비어 있어 추출하지 않았다. .env 에 키를 넣고 다시 실행한다"
        )

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        async with open_claude_model(
            api_key=api_key, model=settings.llm_model, timeout_seconds=_LLM_TIMEOUT_SECONDS
        ) as model:
            for incident_id in targets:
                # 장애 하나가 트랜잭션 하나다. 실패한 장애의 Fact는 그대로 남는다.
                async with session_factory() as session, session.begin():
                    result = await extract_facts(
                        incident_id=incident_id,
                        schema=schema,
                        model=model,
                        chunks=SqlChunkRepository(session),
                        facts=SqlFactRepository(session),
                    )
                _report(incident_id, result)
    finally:
        await engine.dispose()


def _report(incident_id: str, result: ExtractionResult) -> None:
    print(
        f"{incident_id}: Fact {result.saved}개 저장, {result.removed}개 삭제, "
        f"충돌 {result.conflicts}건, 버린 항목 {len(result.rejections)}건"
    )
    for rejection in result.rejections:
        target = f"{rejection.index}번 Fact" + (f"의 {rejection.key}" if rejection.key else "")
        print(f"  버림: {target}: {rejection.reason}")
