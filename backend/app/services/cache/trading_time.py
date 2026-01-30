"""A-share trading time checker.

Determines if current time is within A-share market trading hours.
"""

from datetime import datetime, time
from typing import Optional
import pytz


class ATradingTimeChecker:
    """Checker for A-share market trading hours.

    A-share trading sessions:
    - Morning: 09:30 - 11:30 (Beijing Time)
    - Afternoon: 13:00 - 15:00 (Beijing Time)
    - Closed: Weekends and holidays
    """

    # Trading sessions (Beijing Time)
    TRADING_SESSIONS = [
        (time(9, 30), time(11, 30)),  # Morning session
        (time(13, 0), time(15, 0)),  # Afternoon session
    ]

    # Weekend days (0=Monday, 6=Sunday)
    WEEKEND_DAYS = {5, 6}  # Saturday, Sunday

    # Beijing timezone
    TIMEZONE = pytz.timezone("Asia/Shanghai")

    def __init__(self, holidays: Optional[set[str]] = None):
        """Initialize trading time checker.

        Args:
            holidays: Optional set of holiday dates in 'YYYY-MM-DD' format
        """
        self._holidays = holidays or set()

    def _get_beijing_time(self) -> datetime:
        """Get current Beijing time."""
        return datetime.now(self.TIMEZONE)

    def is_weekend(self, dt: Optional[datetime] = None) -> bool:
        """Check if given time is on a weekend.

        Args:
            dt: Datetime to check (defaults to now)

        Returns:
            True if weekend, False otherwise
        """
        if dt is None:
            dt = self._get_beijing_time()
        return dt.weekday() in self.WEEKEND_DAYS

    def is_holiday(self, dt: Optional[datetime] = None) -> bool:
        """Check if given time is on a holiday.

        Args:
            dt: Datetime to check (defaults to now)

        Returns:
            True if holiday, False otherwise
        """
        if dt is None:
            dt = self._get_beijing_time()
        date_str = dt.strftime("%Y-%m-%d")
        return date_str in self._holidays

    def is_trading_session(self, dt: Optional[datetime] = None) -> bool:
        """Check if given time is within trading session hours.

        Args:
            dt: Datetime to check (defaults to now)

        Returns:
            True if within trading hours, False otherwise
        """
        if dt is None:
            dt = self._get_beijing_time()

        current_time = dt.time()

        for session_start, session_end in self.TRADING_SESSIONS:
            if session_start <= current_time <= session_end:
                return True

        return False

    def is_trading_time(self, dt: Optional[datetime] = None) -> bool:
        """Check if given time is a valid trading time.

        Combines all checks: not weekend, not holiday, within session.

        Args:
            dt: Datetime to check (defaults to now)

        Returns:
            True if valid trading time, False otherwise
        """
        if dt is None:
            dt = self._get_beijing_time()

        # Check weekend
        if self.is_weekend(dt):
            return False

        # Check holiday
        if self.is_holiday(dt):
            return False

        # Check trading session
        return self.is_trading_session(dt)

    def is_trading_day(self, dt: Optional[datetime] = None) -> bool:
        """Check if given date is a trading day (regardless of session).

        Args:
            dt: Datetime to check (defaults to now)

        Returns:
            True if trading day, False otherwise
        """
        if dt is None:
            dt = self._get_beijing_time()

        return not self.is_weekend(dt) and not self.is_holiday(dt)

    def get_refresh_interval(self) -> int:
        """Get recommended refresh interval based on trading time.

        Returns:
            Refresh interval in seconds:
            - 30 seconds during trading hours
            - 600 seconds (10 min) outside trading hours
        """
        if self.is_trading_time():
            return 30
        return 600

    def get_next_trading_session(self, dt: Optional[datetime] = None) -> Optional[datetime]:
        """Get the start time of the next trading session.

        Args:
            dt: Datetime to check from (defaults to now)

        Returns:
            Datetime of next trading session start, or None
        """
        if dt is None:
            dt = self._get_beijing_time()

        current_time = dt.time()

        # Check if before morning session today
        if self.is_trading_day(dt):
            morning_start, _ = self.TRADING_SESSIONS[0]
            afternoon_start, _ = self.TRADING_SESSIONS[1]

            if current_time < morning_start:
                return dt.replace(
                    hour=morning_start.hour,
                    minute=morning_start.minute,
                    second=0,
                    microsecond=0,
                )

            # Check if between sessions
            morning_end = self.TRADING_SESSIONS[0][1]
            if morning_end < current_time < afternoon_start:
                return dt.replace(
                    hour=afternoon_start.hour,
                    minute=afternoon_start.minute,
                    second=0,
                    microsecond=0,
                )

        # Need to find next trading day
        # Simplified: just return None for now
        return None

    def add_holidays(self, holidays: list[str]) -> None:
        """Add holidays to the checker.

        Args:
            holidays: List of dates in 'YYYY-MM-DD' format
        """
        self._holidays.update(holidays)

    def clear_holidays(self) -> None:
        """Clear all holidays."""
        self._holidays.clear()
