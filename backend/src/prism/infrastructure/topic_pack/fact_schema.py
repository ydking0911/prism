"""주제 팩의 fact_schema.yaml 에서 수집과 Fact 추출에 필요한 값을 읽는다."""

from pathlib import Path
from typing import Any

import yaml

from prism.domain.fact import FactSchema, FactTypeSpec, ValueSpec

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


def load_fact_schema(pack_dir: Path) -> FactSchema:
    """Fact 유형, 값별 종류와 공개 등급, 출처 우선순위. 형식이 틀리면 유형과 값 이름을 알린다."""
    schema = _load(pack_dir)
    source_types = schema.get("source_types")
    fact_types = schema.get("fact_types")
    if not isinstance(source_types, list) or not source_types:
        raise ValueError(f"{pack_dir.name}: fact_schema.yaml 에 source_types 가 없다")
    if not isinstance(fact_types, dict) or not fact_types:
        raise ValueError(f"{pack_dir.name}: fact_schema.yaml 에 fact_types 가 없다")

    loaded: dict[str, FactTypeSpec] = {}
    for name, definition in fact_types.items():
        try:
            loaded[str(name)] = _fact_type(str(name), definition)
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"{pack_dir.name}: fact_types.{name}: {error}") from error
    return FactSchema(source_types=tuple(str(item) for item in source_types), fact_types=loaded)


def _fact_type(name: str, definition: Any) -> FactTypeSpec:
    if not isinstance(definition, dict):
        raise ValueError("매핑이 아니다")
    values = definition.get("values", {})
    if not isinstance(values, dict):
        raise ValueError("values 가 매핑이 아니다")
    return FactTypeSpec(
        name=name,
        description=str(definition.get("description", "")),
        visibility=definition["visibility"],
        values={str(key): _value(str(key), value) for key, value in values.items()},
    )


def _value(key: str, definition: Any) -> ValueSpec:
    if not isinstance(definition, dict):
        raise ValueError(f"{key}: 매핑이 아니다")
    operands = definition.get("minutes_between")
    if operands is not None and (
        not isinstance(operands, list)
        or len(operands) != 2
        or not all(isinstance(operand, str) for operand in operands)
    ):
        raise ValueError(f"{key}: minutes_between 은 값 이름 두 개여야 한다")
    try:
        return ValueSpec(
            kind=definition["kind"],
            visibility=definition["visibility"],
            unit=definition.get("unit"),
            minutes_between=(operands[0], operands[1]) if operands else None,
        )
    except KeyError as error:
        raise ValueError(f"{key}: {error.args[0]} 가 없다") from error
    except ValueError as error:
        raise ValueError(f"{key}: {error}") from error
