from typing import Protocol

from prism.domain.chunk.chunk import Chunk
from prism.domain.chunk.source_record import SourceRecord


class ChunkRepository(Protocol):
    async def replace_scope(self, incident_id: str | None, chunks: list[Chunk]) -> int:
        """한 범위(장애 하나 또는 공통 문서)의 chunk를 주어진 목록과 같게 맞춘다.

        source_ref 가 같은 chunk는 내용을 덮어쓰고, 목록에 없는 chunk는 지운다.
        source_ref 가 다른 범위에 이미 있으면 ValueError 를 낸다. 지운 개수를 돌려준다.
        임베딩 없이 저장할 때 원문이 그대로면 기존 임베딩을 남긴다.
        """
        ...

    async def list_for_incident(self, incident_id: str) -> list[SourceRecord]:
        """한 장애의 chunk와 공통 문서의 chunk를 원문 단위로 돌려준다.

        시각 순서로 돌려주고 시각이 없는 것은 뒤에 둔다.
        """
        ...
