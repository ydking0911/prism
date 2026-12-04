"""렌즈별 사실 선택 확인 명령. `prism-select <주제 팩> [장애 ID ...]`"""

import argparse
import asyncio
import sys
from itertools import combinations
from pathlib import Path

from sqlalchemy.exc import DBAPIError

from prism.application.select_lens_facts import select_lens_facts
from prism.domain.lens import LensInput, overlap_rate
from prism.infrastructure.config import Settings, load_settings
from prism.infrastructure.db import SqlFactRepository, create_engine, create_session_factory
from prism.infrastructure.topic_pack import (
    list_incident_ids,
    load_fact_schema,
    load_lenses,
    load_source_visibility,
)

# 이미지 안에서 주제 팩이 놓이는 위치 (backend/Dockerfile)
_DEFAULT_PACKS_DIR = Path("/app/topic_packs")
# 두 렌즈의 입력이 이만큼 겹치면 렌즈별 차이를 다시 본다 (기획서 D1의 재검토 조건)
_OVERLAP_LIMIT = 0.8


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="prism-select",
        description="렌즈마다 고른 Fact, 비어 있는 필수 섹션, 렌즈 사이의 겹침률을 보여 준다.",
    )
    parser.add_argument("topic_pack", help="주제 팩 이름. 예: incident")
    parser.add_argument("incident_ids", nargs="*", help="확인할 장애 ID. 비우면 전부 확인한다")
    parser.add_argument("--packs-dir", type=Path, default=_DEFAULT_PACKS_DIR)
    args = parser.parse_args(argv)

    try:
        empty = asyncio.run(
            _run(load_settings(), args.packs_dir / args.topic_pack, args.incident_ids)
        )
    except (ValueError, OSError) as error:
        sys.exit(f"선택 실패: {error}")
    except DBAPIError as error:
        # 기본 메시지는 SQL 인자를 통째로 찍는다. 원인만 남긴다.
        sys.exit(f"선택 실패: DB 오류: {error.orig}")
    if empty:
        sys.exit(f"렌즈가 받을 Fact가 없는 장애가 있다: {', '.join(empty)}. Fact를 추출했는지 본다")


async def _run(settings: Settings, pack_dir: Path, incident_ids: list[str]) -> list[str]:
    """어느 렌즈도 Fact를 받지 못한 장애의 ID를 돌려준다."""
    if not pack_dir.is_dir():
        raise ValueError(f"{pack_dir}: 주제 팩 폴더가 없다")
    lenses = load_lenses(pack_dir, load_fact_schema(pack_dir))
    source_visibility = load_source_visibility(pack_dir)
    targets = incident_ids or list_incident_ids(pack_dir)

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    empty: list[str] = []
    try:
        for incident_id in targets:
            async with session_factory() as session:
                inputs = await select_lens_facts(
                    incident_id=incident_id,
                    lenses=lenses,
                    source_visibility=source_visibility,
                    facts=SqlFactRepository(session),
                )
            if any(selected.facts for selected in inputs):
                _report(incident_id, inputs)
            else:
                empty.append(incident_id)
    finally:
        await engine.dispose()
    return empty


def _report(incident_id: str, inputs: list[LensInput]) -> None:
    print(incident_id)
    for selected in inputs:
        fact_ids = ", ".join(fact.fact_id for fact in selected.facts) or "없음"
        print(f"  {selected.lens_id}: Fact {len(selected.facts)}개 ({fact_ids})")
        for section, fact_types in selected.unfilled.items():
            print(
                f"    필수 섹션 {section}: 채울 Fact가 없다 (필요한 유형: {', '.join(fact_types)})"
            )

    rates = [
        (overlap_rate(first, second), first.lens_id, second.lens_id)
        for first, second in combinations(inputs, 2)
    ]
    for rate, first_id, second_id in rates:
        print(f"  겹침률 {first_id} / {second_id}: {rate:.0%}")
    if rates:
        highest = max(rate for rate, _, _ in rates)
        verdict = "이상이다. 렌즈별 차이를 다시 본다" if highest >= _OVERLAP_LIMIT else "미만이다"
        print(f"  가장 높은 겹침률 {highest:.0%}: 기준 {_OVERLAP_LIMIT:.0%} {verdict}")
