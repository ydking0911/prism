from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from prism.domain.chunk import EMBEDDING_DIMENSIONS
from prism.infrastructure.db.base import VISIBILITY_CHECK, Base, Timestamps


class ChunkRow(Timestamps, Base):
    __tablename__ = "chunks"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('log', 'alert', 'deploy', 'commit', 'ticket', 'runbook', 'voc')",
            name="ck_chunks_source_type",
        ),
        CheckConstraint(VISIBILITY_CHECK, name="ck_chunks_visibility"),
        UniqueConstraint("source_ref", name="uq_chunks_source_ref"),
        Index("ix_chunks_incident_id", "incident_id"),
        Index("ix_chunks_source_type", "source_type"),
        Index(
            "ix_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    incident_id: Mapped[str | None] = mapped_column(
        ForeignKey("incidents.incident_id", name="fk_chunks_incidents", ondelete="CASCADE")
    )
    source_type: Mapped[str]
    source_ref: Mapped[str]
    content: Mapped[str]
    search_tokens: Mapped[str]
    occurred_at: Mapped[datetime | None]
    visibility: Mapped[str]
    # 임베딩 키 없이 수집한 chunk는 비어 있다.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
