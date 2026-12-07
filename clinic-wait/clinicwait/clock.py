from datetime import datetime, timedelta


class Clock:
    """The computer's own clock. Pass a start time to get a manually driven clock (tests)."""

    def __init__(self, start=None):
        self._fixed = start
        self._skew = timedelta(0)

    def now(self):
        return self._fixed or (datetime.now() + self._skew).replace(microsecond=0)

    def advance(self, minutes):
        """Tests: move the manual clock. Demo: skip ahead; time keeps running from there."""
        if self._fixed:
            self._fixed += timedelta(minutes=minutes)
        else:
            self._skew += timedelta(minutes=minutes)
