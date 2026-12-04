"""주제 팩의 data/ 아래 원천 데이터 파일을 읽는다. 형식은 docs/architecture.md 에 있다."""

import json
from datetime import datetime
from pathlib import Path

from prism.domain.chunk import SourceRecord
from prism.domain.incident import Incident

_COMMON = "common"


def list_incident_ids(pack_dir: Path) -> list[str]:
    data_dir = pack_dir / "data"
    if not data_dir.is_dir():
        return []
    return sorted(
        child.name
        for child in data_dir.iterdir()
        if child.is_dir() and child.name != _COMMON and (child / "incident.json").is_file()
    )


def load_incident(pack_dir: Path, incident_id: str) -> tuple[Incident, list[SourceRecord]]:
    incident_dir = pack_dir / "data" / incident_id
    path = incident_dir / "incident.json"
    if not path.is_file():
        raise ValueError(f"{path}: 파일이 없다")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw["incident_id"] != incident_id:
            raise ValueError(f"incident_id 가 폴더 이름과 다르다: {raw['incident_id']}")
        incident = Incident(
            incident_id=raw["incident_id"],
            title=raw["title"],
            status=raw["status"],
            started_at=datetime.fromisoformat(raw["started_at"]),
            ended_at=datetime.fromisoformat(raw["ended_at"]) if raw["ended_at"] else None,
            topic_pack=pack_dir.name,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: {error!r}") from error
    return incident, _load_records(incident_dir / "records.jsonl")


def load_common_records(pack_dir: Path) -> list[SourceRecord]:
    """여러 장애가 함께 쓰는 문서. 파일이 없으면 빈 목록이다."""
    path = pack_dir / "data" / _COMMON / "records.jsonl"
    return _load_records(path) if path.is_file() else []


def _load_records(path: Path) -> list[SourceRecord]:
    if not path.is_file():
        raise ValueError(f"{path}: 파일이 없다")
    records: list[SourceRecord] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            occurred_at = raw["occurred_at"]
            records.append(
                SourceRecord(
                    source_type=raw["source_type"],
                    source_ref=raw["source_ref"],
                    occurred_at=datetime.fromisoformat(occurred_at) if occurred_at else None,
                    content=raw["content"],
                )
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"{path} {number}번째 줄: {error!r}") from error
    return records
