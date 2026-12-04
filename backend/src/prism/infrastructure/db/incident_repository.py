from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from prism.domain.incident import Incident
from prism.infrastructure.db.incident import IncidentRow


class SqlIncidentRepository:
    """세션을 받아 쓰기만 한다. 커밋은 호출한 쪽이 한다."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, incident: Incident) -> None:
        values = {
            "title": incident.title,
            "status": incident.status,
            "started_at": incident.started_at,
            "ended_at": incident.ended_at,
            "topic_pack": incident.topic_pack,
        }
        statement = insert(IncidentRow).values(incident_id=incident.incident_id, **values)
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[IncidentRow.incident_id],
                set_={**values, "updated_at": func.now()},
            )
        )
