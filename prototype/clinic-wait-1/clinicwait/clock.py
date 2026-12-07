from datetime import datetime, timedelta


class Clock:
    """Real time by default. Pass a start time to get a manually driven demo clock."""

    def __init__(self, start=None):
        self._fixed = start

    def now(self):
        return self._fixed or datetime.now().replace(microsecond=0)

    def advance(self, minutes):
        self._fixed = self.now() + timedelta(minutes=minutes)
