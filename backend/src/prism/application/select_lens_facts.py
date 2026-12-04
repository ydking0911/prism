from collections.abc import Mapping, Sequence

from prism.domain.fact import FactRepository
from prism.domain.lens import Lens, LensInput, select_facts


async def select_lens_facts(
    *,
    incident_id: str,
    lenses: Sequence[Lens],
    source_visibility: Mapping[str, str],
    facts: FactRepository,
) -> list[LensInput]:
    """장애 하나의 Ledger를 한 번 읽어 렌즈마다 렌더러 입력을 만든다. 렌즈 순서를 지킨다."""
    ledger = await facts.list_for_incident(incident_id)
    return [select_facts(lens, ledger, source_visibility) for lens in lenses]
