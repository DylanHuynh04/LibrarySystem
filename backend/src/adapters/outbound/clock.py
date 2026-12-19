"""System and mock clock adapters (UTC+7 Asia/Ho_Chi_Minh)."""
from datetime import date, datetime, timedelta, timezone
from typing import Optional

VN_TZ = timezone(timedelta(hours=7))


class SystemClockAdapter:
    """UTC+7 clock supporting optional mock override for deterministic testing."""

    def __init__(self) -> None:
        self._mock_now: Optional[datetime] = None

    def now(self) -> datetime:
        if self._mock_now is not None:
            return self._mock_now
        return datetime.now(VN_TZ)

    def today(self) -> date:
        return self.now().date()

    def set_mock_now(self, dt: Optional[datetime]) -> None:
        if dt is None:
            self._mock_now = None
        elif dt.tzinfo is None:
            self._mock_now = dt.replace(tzinfo=VN_TZ)
        else:
            self._mock_now = dt.astimezone(VN_TZ)

    def reset(self) -> None:
        self._mock_now = None


default_clock = SystemClockAdapter()
