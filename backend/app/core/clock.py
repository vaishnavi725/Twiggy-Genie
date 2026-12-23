"""Injectable IST clock and open-hours evaluation (supports midnight-crossing ranges)."""

from datetime import datetime, time
from typing import Protocol
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


class Clock(Protocol):
    """Protocol for injectable time source used by open-hours and expiry checks."""

    def now_ist(self) -> datetime:
        """Return timezone-aware current time in Asia/Kolkata (IST)."""
        ...


class SystemClock:
    """Default production clock returning real IST time."""

    def now_ist(self) -> datetime:
        return datetime.now(tz=IST)


class FixedClock:
    """Deterministic clock for unit and integration tests."""

    def __init__(self, dt: datetime) -> None:
        if dt.tzinfo is None:
            self._dt = dt.replace(tzinfo=IST)
        else:
            self._dt = dt.astimezone(IST)

    def now_ist(self) -> datetime:
        return self._dt


def parse_open_hours_to_minutes(open_hours: str) -> tuple[int, int]:
    """Parse 'HH:MM-HH:MM' into (start_minute_of_day, end_minute_of_day)."""
    parts = open_hours.strip().split("-")
    if len(parts) != 2:
        raise ValueError(f"Invalid open_hours format: {open_hours!r}")
    start_t = time.fromisoformat(parts[0].strip())
    end_t = time.fromisoformat(parts[1].strip())
    start_min = start_t.hour * 60 + start_t.minute
    end_min = end_t.hour * 60 + end_t.minute
    return start_min, end_min


def is_within_open_hours(
    open_start_min: int,
    open_end_min: int,
    now_ist: datetime,
) -> bool:
    """Check whether `now_ist` falls inside `[start, end)` including midnight wrap."""
    local = now_ist.astimezone(IST) if now_ist.tzinfo else now_ist.replace(tzinfo=IST)
    current_min = local.hour * 60 + local.minute
    if open_start_min == open_end_min:
        return True  # 24-hour range
    if open_start_min < open_end_min:
        return open_start_min <= current_min < open_end_min
    # Crosses midnight, e.g., 18:00-02:00 (1080 .. 120)
    return current_min >= open_start_min or current_min < open_end_min


def is_restaurant_open_now(
    *,
    is_open_flag: bool,
    open_start_min: int,
    open_end_min: int,
    now_ist: datetime,
) -> tuple[bool, str]:
    """Return `(open_bool, reason)` enforcing both `is_open` flag and IST hours."""
    if not is_open_flag:
        return False, "Restaurant is currently marked closed."
    if not is_within_open_hours(open_start_min, open_end_min, now_ist):
        local_str = now_ist.astimezone(IST).strftime("%H:%M IST")
        s_h, s_m = divmod(open_start_min, 60)
        e_h, e_m = divmod(open_end_min, 60)
        return (
            False,
            f"Restaurant is outside operating hours ({s_h:02d}:{s_m:02d}-{e_h:02d}:{e_m:02d} IST; current time is {local_str}).",
        )
    return True, "Open"
