from typing import Protocol

from prism.domain.fact.fact import Fact


class FactRepository(Protocol):
    async def replace_incident(self, incident_id: str, facts: list[Fact]) -> int:
        """한 장애의 Fact를 주어진 목록으로 통째로 바꾼다. 지운 개수를 돌려준다.

        근거의 source_ref 가 그 장애나 공통 문서의 chunk에 없으면 ValueError 를 낸다.
        """
        ...
