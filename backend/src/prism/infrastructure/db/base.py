"""모든 테이블이 따르는 공통 정의 (docs/CONVENTIONS.md 6절)."""

from datetime import datetime

from sqlalchemy import MetaData, Text, func
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

VISIBILITY_CHECK = "visibility IN ('public', 'cs', 'internal')"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={"pk": "pk_%(table_name)s"})
    type_annotation_map = {str: Text, datetime: TIMESTAMP(timezone=True)}


class Timestamps:
    """created_at, updated_at. 모든 테이블에 붙인다."""

    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), sort_order=100)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), sort_order=101
    )
