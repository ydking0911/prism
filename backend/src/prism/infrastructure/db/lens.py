from typing import Any

from sqlalchemy import CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prism.infrastructure.db.base import Base, Timestamps


class LensRow(Timestamps, Base):
    __tablename__ = "lenses"
    __table_args__ = (CheckConstraint("origin IN ('pack', 'studio')", name="ck_lenses_origin"),)

    lens_id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    topic_pack: Mapped[str]
    is_default: Mapped[bool]
    origin: Mapped[str]
    sort_order: Mapped[int]
    config: Mapped[dict[str, Any]] = mapped_column(JSONB)
