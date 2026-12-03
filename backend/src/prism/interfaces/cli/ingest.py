"""원천 데이터 수집 명령. `prism-ingest <주제 팩> [장애 ID ...]`"""

import argparse
import asyncio
import sys
from pathlib import Path

import httpx2
from sqlalchemy.exc import DBAPIError

from prism.application.ingest_records import IngestResult, ingest_records
from prism.application.ports import Embedder
from prism.domain.chunk import EMBEDDING_DIMENSIONS, SourceRecord
from prism.domain.incident import Incident
from prism.infrastructure.config import Settings, load_settings
from prism.infrastructure.db import (
    SqlChunkRepository,
    SqlIncidentRepository,
    create_engine,
    create_session_factory,
)
from prism.infrastructure.embedding import CohereEmbedder, EmbeddingError
from prism.infrastructure.tokenizer import KiwiTokenizer
from prism.infrastructure.topic_pack import (
    list_incident_ids,
    load_chunk_max_chars,
    load_common_records,
    load_incident,
    load_search_terms,
    load_source_visibility,
)

# 이미지 안에서 주제 팩이 놓이는 위치 (backend/Dockerfile)
_DEFAULT_PACKS_DIR = Path("/app/topic_packs")
_EMBEDDING_TIMEOUT_SECONDS = 60.0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="prism-ingest", description="주제 팩의 원천 데이터를 chunk로 저장한다."
    )
    parser.add_argument("topic_pack", help="주제 팩 이름. 예: incident")
    parser.add_argument("incident_ids", nargs="*", help="수집할 장애 ID. 비우면 전부 수집한다")
    parser.add_argument("--packs-dir", type=Path, default=_DEFAULT_PACKS_DIR)
    args = parser.parse_args(argv)

    try:
        asyncio.run(_run(load_settings(), args.packs_dir / args.topic_pack, args.incident_ids))
    except (ValueError, OSError, EmbeddingError) as error:
        sys.exit(f"수집 실패: {error}")
    except DBAPIError as error:
        # 기본 메시지는 SQL 인자(원문, 임베딩)를 통째로 찍는다. 원인만 남긴다.
        sys.exit(f"수집 실패: DB 오류: {error.orig}")


async def _run(settings: Settings, pack_dir: Path, incident_ids: list[str]) -> None:
    if not pack_dir.is_dir():
        raise ValueError(f"{pack_dir}: 주제 팩 폴더가 없다")
    source_visibility = load_source_visibility(pack_dir)
    max_chunk_chars = load_chunk_max_chars(pack_dir)

    # 파일을 먼저 다 읽어서 형식 오류가 있으면 저장을 시작하기 전에 멈춘다.
    scopes: list[tuple[Incident | None, list[SourceRecord]]] = [
        (None, load_common_records(pack_dir))
    ]
    scopes += [
        load_incident(pack_dir, incident_id)
        for incident_id in incident_ids or list_incident_ids(pack_dir)
    ]

    tokenizer = KiwiTokenizer(load_search_terms(pack_dir))
    api_key = settings.embedding_api_key.get_secret_value()
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    try:
        async with httpx2.AsyncClient(timeout=_EMBEDDING_TIMEOUT_SECONDS) as client:
            embedder: Embedder | None = None
            if api_key:
                embedder = CohereEmbedder(
                    client=client,
                    api_key=api_key,
                    model=settings.embedding_model,
                    dimensions=EMBEDDING_DIMENSIONS,
                )
            for incident, records in scopes:
                # 범위 하나가 트랜잭션 하나다. 실패한 범위는 통째로 되돌리고 앞선 범위는 남는다.
                async with session_factory() as session, session.begin():
                    result = await ingest_records(
                        incident=incident,
                        records=records,
                        source_visibility=source_visibility,
                        max_chunk_chars=max_chunk_chars,
                        tokenizer=tokenizer,
                        embedder=embedder,
                        incidents=SqlIncidentRepository(session),
                        chunks=SqlChunkRepository(session),
                    )
                _report(incident.incident_id if incident else "공통 문서", result)
    finally:
        await engine.dispose()

    if not api_key:
        print(
            "EMBEDDING_API_KEY 가 비어 있어 임베딩은 만들지 않았다. "
            ".env 에 키를 넣고 다시 실행하면 채워진다."
        )


def _report(scope: str, result: IngestResult) -> None:
    embedding = "임베딩 포함" if result.embedded else "임베딩 없음"
    print(f"{scope}: chunk {result.saved}개 저장, {result.removed}개 삭제 ({embedding})")
