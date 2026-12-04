"""값 종류(kind)별 규칙. 저장 형식으로 맞추고, 값이 원문에 실제로 적혀 있는지 본다."""

import math
import re
from datetime import datetime
from zoneinfo import ZoneInfo

type FactScalar = str | int | float

# 시각은 이 시간대로 맞춰 저장하고 표기한다 (fact_schema.yaml 의 value_kinds.time).
_ZONE = ZoneInfo("Asia/Seoul")
# 시각(14:04)이나 버전(v2.3.1)의 일부인 숫자는 수로 보지 않는다.
_NUMBER = re.compile(r"(?<![\d.:])\d[\d,]*(?:\.\d+)?%?(?![\d:%]|\.\d)")
# 14:02:11 에서 02:11 을 시각으로 읽지 않는다.
_CLOCK = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})")


def normalize_value(kind: str, raw: object) -> FactScalar:
    """값을 저장 형식으로 맞춘다. 형식이 틀리면 ValueError 를 낸다."""
    if kind == "time":
        return _normalize_time(raw)
    if kind in ("duration", "count"):
        return _normalize_integer(raw)
    if kind == "percent":
        if isinstance(raw, bool) or not isinstance(raw, int | float) or not 0 <= raw <= 1:
            raise ValueError(f"percent 는 0과 1 사이의 수여야 한다: {raw!r}")
        return round(float(raw), 6)
    if kind == "id":
        # 식별자가 숫자뿐이면 JSON 수로 올 수 있다.
        if isinstance(raw, int) and not isinstance(raw, bool):
            return str(raw)
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"id 는 비어 있지 않은 문자열이어야 한다: {raw!r}")
        return raw.strip()
    raise ValueError(f"값 종류가 틀렸다: {kind}")


def is_grounded(kind: str, value: FactScalar, excerpt: str, occurred_at: datetime | None) -> bool:
    """정규화한 값이 발췌에 적혀 있는지 본다.

    시각은 발췌에 시:분으로 적혀 있어야 한다. 발췌에 시각이 하나도 없을 때만
    원문의 기록 시각과 같은 값을 인정한다.
    """
    if kind == "time":
        moment = datetime.fromisoformat(str(value))
        recorded = _to_minute(occurred_at) if occurred_at is not None else None
        clocks = {f"{int(hour):02d}:{minute}" for hour, minute in _CLOCK.findall(excerpt)}
        if not clocks:
            return recorded == moment
        if moment.strftime("%H:%M") not in clocks:
            return False
        # 발췌에는 날짜가 없다. 기록한 날이나 그 전날의 시각만 인정한다.
        return recorded is None or 0 <= (recorded.date() - moment.date()).days <= 1
    if kind == "id":
        return str(value) in excerpt
    return any(_matches(kind, value, token) for token in _NUMBER.findall(excerpt))


def minutes_between(start: FactScalar, end: FactScalar) -> int:
    """두 시각 값의 차이(분). 끝이 시작보다 앞이면 ValueError 를 낸다."""
    delta = datetime.fromisoformat(str(end)) - datetime.fromisoformat(str(start))
    minutes = int(delta.total_seconds() // 60)
    if minutes < 0:
        raise ValueError("끝 시각이 시작 시각보다 앞이다")
    return minutes


def _to_minute(moment: datetime) -> datetime:
    return moment.astimezone(_ZONE).replace(second=0, microsecond=0)


def _normalize_time(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError(f"time 은 ISO 8601 문자열이어야 한다: {raw!r}")
    try:
        moment = datetime.fromisoformat(raw.strip())
    except ValueError:
        raise ValueError(f"time 은 ISO 8601 문자열이어야 한다: {raw!r}") from None
    if moment.tzinfo is None:
        raise ValueError(f"time 에 시간대가 없다: {raw!r}")
    return _to_minute(moment).isoformat()


def _normalize_integer(raw: object) -> int:
    if (
        isinstance(raw, bool)
        or not isinstance(raw, int | float)
        or not math.isfinite(raw)
        or raw != int(raw)
        or raw < 0
    ):
        raise ValueError(f"0 이상의 정수여야 한다: {raw!r}")
    return int(raw)


def _matches(kind: str, value: FactScalar, token: str) -> bool:
    number = float(token.rstrip("%").replace(",", ""))
    if kind == "percent":
        # 원문은 비율(0.18)로도 백분율(18%)로도 적는다.
        written = number / 100 if token.endswith("%") else number
        return math.isclose(written, float(value), abs_tol=1e-9)
    return not token.endswith("%") and number == float(value)
