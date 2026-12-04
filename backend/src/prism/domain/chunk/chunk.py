from dataclasses import dataclass
from datetime import datetime
from typing import Literal

# chunks.embedding 컬럼의 차원. 바꾸면 마이그레이션과 재수집이 필요하다.
EMBEDDING_DIMENSIONS = 1024

Visibility = Literal["public", "cs", "internal"]


@dataclass(frozen=True, slots=True)
class Chunk:
    """검색과 Fact 추출의 단위. incident_id 가 없으면 여러 장애가 함께 쓰는 공통 문서다."""

    incident_id: str | None
    source_type: str
    source_ref: str
    content: str
    search_tokens: tuple[str, ...]
    occurred_at: datetime | None
    visibility: Visibility
    embedding: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if self.visibility not in ("public", "cs", "internal"):
            raise ValueError(f"{self.source_ref}: 공개 등급이 틀렸다: {self.visibility}")
        if self.embedding is not None and len(self.embedding) != EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"{self.source_ref}: 임베딩 차원이 {len(self.embedding)}이다. "
                f"{EMBEDDING_DIMENSIONS}이어야 한다"
            )
