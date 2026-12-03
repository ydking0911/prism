from dataclasses import dataclass
from datetime import datetime
from typing import Literal

IncidentStatus = Literal["ongoing", "resolved"]


@dataclass(frozen=True, slots=True)
class Incident:
    incident_id: str
    title: str
    status: IncidentStatus
    started_at: datetime
    ended_at: datetime | None
    topic_pack: str

    def __post_init__(self) -> None:
        if self.status not in ("ongoing", "resolved"):
            raise ValueError(f"{self.incident_id}: status 는 ongoing 또는 resolved 여야 한다")
        times = [self.started_at] if self.ended_at is None else [self.started_at, self.ended_at]
        if any(time.tzinfo is None for time in times):
            raise ValueError(f"{self.incident_id}: 시각에 시간대가 없다")
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError(f"{self.incident_id}: 종료 시각이 시작 시각보다 이르다")
