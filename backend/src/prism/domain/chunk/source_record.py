from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SourceRecord:
    """원천 데이터 한 건. 로그 한 줄, 티켓 댓글 하나, 런북 한 항목 같은 단위다."""

    source_type: str
    source_ref: str
    occurred_at: datetime | None
    content: str

    def __post_init__(self) -> None:
        if not self.source_ref.startswith(f"{self.source_type}:"):
            raise ValueError(
                f"{self.source_ref}: source_ref 는 '{self.source_type}:' 로 시작해야 한다"
            )
        if not self.content.strip():
            raise ValueError(f"{self.source_ref}: 원문이 비어 있다")
        if self.occurred_at is not None and self.occurred_at.tzinfo is None:
            raise ValueError(f"{self.source_ref}: 시각에 시간대가 없다")
