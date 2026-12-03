from datetime import datetime

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from prism.infrastructure.db.base import Base, Timestamps


class IncidentRow(Timestamps, Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint("status IN ('ongoing', 'resolved')", name="ck_incidents_status"),
    )

    incident_id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    status: Mapped[str]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    topic_pack: Mapped[str]
