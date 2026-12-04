"""주제 팩의 lenses/*.yaml 에서 사실 선택에 필요한 값을 읽는다."""

from pathlib import Path
from typing import Any

import yaml

from prism.domain.fact import FactSchema
from prism.domain.lens import Lens, Section, check_lens


def load_lenses(pack_dir: Path, schema: FactSchema) -> list[Lens]:
    """렌즈를 sort_order 순서로 돌려준다. 형식이 틀리거나 스키마와 맞지 않으면 파일을 알린다."""
    paths = sorted((pack_dir / "lenses").glob("*.yaml"))
    if not paths:
        raise ValueError(f"{pack_dir.name}: lenses 폴더에 렌즈가 없다")

    loaded: list[tuple[int, Lens]] = []
    for path in paths:
        try:
            order, lens = _lens(_read(path))
            check_lens(lens, schema)
        except (ValueError, TypeError, KeyError) as error:
            detail = str(error)
            if isinstance(error, KeyError):
                detail = f"{error.args[0]} 가 없다"
            elif isinstance(error, TypeError):
                detail = "retrieval, hard_filters, facts 는 매핑이어야 한다"
            raise ValueError(f"{pack_dir.name}/lenses/{path.name}: {detail}") from error
        loaded.append((order, lens))

    lens_ids = [lens.lens_id for _, lens in loaded]
    repeated = sorted({lens_id for lens_id in lens_ids if lens_ids.count(lens_id) > 1})
    if repeated:
        raise ValueError(f"{pack_dir.name}: lens_id 가 겹친다: {', '.join(repeated)}")
    return [lens for _, lens in sorted(loaded, key=lambda item: (item[0], item[1].lens_id))]


def _read(path: Path) -> dict[str, Any]:
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"YAML 형식이 틀렸다: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError("최상위가 매핑이 아니다")
    return loaded


def _lens(config: dict[str, Any]) -> tuple[int, Lens]:
    order = config.get("sort_order", 0)
    if not isinstance(order, int) or isinstance(order, bool):
        raise ValueError("sort_order 는 정수여야 한다")
    sections = config["output_schema"]
    if not isinstance(sections, list) or not sections:
        raise ValueError("output_schema 는 비어 있지 않은 목록이어야 한다")
    lens = Lens(
        lens_id=_text(config["lens_id"], "lens_id"),
        name=_text(config["name"], "name"),
        max_visibility=config["retrieval"]["hard_filters"]["max_visibility"],
        include_types=_names(config["facts"]["include_types"], "facts.include_types"),
        sections=tuple(_section(section) for section in sections),
    )
    return order, lens


def _section(config: Any) -> Section:
    if not isinstance(config, dict):
        raise ValueError("output_schema 의 항목이 매핑이 아니다")
    name = _text(config["section"], "section")
    required = config.get("required", False)
    if not isinstance(required, bool):
        raise ValueError(f"{name}: required 는 true 나 false 여야 한다")
    return Section(
        section=name,
        required=required,
        fact_types=_names(config.get("fact_types", []), f"{name}.fact_types"),
    )


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 는 비어 있지 않은 문자열이어야 한다")
    return value


def _names(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f"{field} 는 문자열 목록이어야 한다")
    if len(set(value)) != len(value):
        raise ValueError(f"{field} 에 같은 이름이 두 번 있다")
    return tuple(value)
