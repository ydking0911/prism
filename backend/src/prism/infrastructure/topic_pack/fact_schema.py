"""주제 팩의 fact_schema.yaml 에서 수집에 필요한 값을 읽는다."""

from pathlib import Path
from typing import Any

import yaml

_VISIBILITIES = {"public", "cs", "internal"}


def _load(pack_dir: Path) -> dict[str, Any]:
    path = pack_dir / "fact_schema.yaml"
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: YAML 형식이 틀렸다: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError(f"{path}: 최상위가 매핑이 아니다")
    return loaded


def load_source_visibility(pack_dir: Path) -> dict[str, str]:
    """출처 종류별 원문 공개 등급. source_types 에 있는 출처가 빠짐없이 들어 있어야 한다."""
    schema = _load(pack_dir)
    visibility = schema.get("source_visibility")
    if not isinstance(visibility, dict):
        raise ValueError(f"{pack_dir.name}: fact_schema.yaml 에 source_visibility 가 없다")

    missing = sorted(set(schema.get("source_types", [])) - visibility.keys())
    if missing:
        raise ValueError(f"{pack_dir.name}: 공개 등급이 없는 출처다: {', '.join(missing)}")
    wrong = sorted(key for key, value in visibility.items() if value not in _VISIBILITIES)
    if wrong:
        raise ValueError(f"{pack_dir.name}: 공개 등급 값이 틀린 출처다: {', '.join(wrong)}")
    return {str(key): str(value) for key, value in visibility.items()}


def load_chunk_max_chars(pack_dir: Path) -> int:
    """chunk 하나의 최대 글자 수."""
    value = _load(pack_dir).get("chunk_max_chars")
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{pack_dir.name}: chunk_max_chars 는 1 이상의 정수여야 한다")
    return value


def load_search_terms(pack_dir: Path) -> list[str]:
    """형태소 분석기가 쪼개지 않아야 하는 용어. 없으면 빈 목록이다."""
    terms = _load(pack_dir).get("search_terms", [])
    if not isinstance(terms, list) or not all(isinstance(term, str) and term for term in terms):
        raise ValueError(f"{pack_dir.name}: search_terms 는 문자열 목록이어야 한다")
    return terms
