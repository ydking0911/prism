from sqlalchemy import BigInteger, ForeignKey, Identity, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from prism.infrastructure.db.base import Base, Timestamps


class FactSourceRow(Timestamps, Base):
    __tablename__ = "fact_sources"
    __table_args__ = (
        UniqueConstraint("fact_id", "chunk_id", name="uq_fact_sources_fact_id_chunk_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    fact_id: Mapped[str] = mapped_column(
        ForeignKey("facts.fact_id", name="fk_fact_sources_facts", ondelete="CASCADE")
    )
    chunk_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("chunks.id", name="fk_fact_sources_chunks", ondelete="CASCADE")
    )
    excerpt: Mapped[str]
