from typing import Protocol

from prism.domain.incident.incident import Incident


class IncidentRepository(Protocol):
    async def save(self, incident: Incident) -> None:
        """장애를 저장한다. 같은 incident_id 가 있으면 내용을 덮어쓴다."""
        ...
