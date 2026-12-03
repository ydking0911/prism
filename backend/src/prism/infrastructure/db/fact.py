from typing import Any

from sqlalchemy import REAL, CheckConstraint, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prism.infrastructure.db.base import VISIBILITY_CHECK, Base, Timestamps


class FactRow(Timestamps, Base):
    __tablename__ = "facts"
    __table_args__ = (
        CheckConstraint(VISIBILITY_CHECK, name="ck_facts_visibility"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_facts_confidence"),
        Index("ix_facts_incident_id", "incident_id"),
        Index("ix_facts_type", "type"),
    )

    fact_id: Mapped[str] = mapped_column(primary_key=True)
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.incident_id", name="fk_facts_incidents", ondelete="CASCADE")
    )
    type: Mapped[str]
    statement: Mapped[str]
    visibility: Mapped[str]
    fact_values: Mapped[dict[str, Any]] = mapped_column(JSONB)
    conflicts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    confidence: Mapped[float] = mapped_column(REAL)
    related_fact_ids: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'::text[]")
    )
