from typing import Protocol

from prism.domain.fact.fact import Fact


class FactRepository(Protocol):
    async def replace_incident(self, incident_id: str, facts: list[Fact]) -> int:
        """한 장애의 Fact를 주어진 목록으로 통째로 바꾼다. 지운 개수를 돌려준다.

        근거의 source_ref 가 그 장애나 공통 문서의 chunk에 없으면 ValueError 를 낸다.
        """
        ...

    async def list_for_incident(self, incident_id: str) -> list[Fact]:
        """한 장애의 Fact를 fact_id 순서로 돌려준다. 없으면 빈 목록이다.

        근거가 하나도 남지 않은 Fact가 있으면 ValueError 를 낸다.
        """
        ...
