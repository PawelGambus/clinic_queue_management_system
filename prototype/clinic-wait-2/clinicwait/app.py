"""Wires the components together and seeds demo data."""
from datetime import datetime, timedelta

from .clinic_system import ClinicSystem
from .clock import Clock
from .collector import EventCollector
from .db import connect
from .queue_service import QueueService

DOCTORS = ["Dr A", "Dr B"]
VISIT_TYPES = ["consultation", "follow-up"]
DEMO_START = datetime(2026, 12, 4, 9, 0)  # a Friday


class App:
    def __init__(self, clock=None, base_url="http://127.0.0.1:8000"):
        self.clock = clock or Clock(DEMO_START)
        self.db = connect()
        self.queue = QueueService(self.db, self.clock, base_url)
        self.collector = EventCollector(self.queue, self.clock)
        self.clinic = ClinicSystem(self.collector)

    def seed(self):
        history = {("Dr A", "consultation"): [14, 15, 18], ("Dr A", "follow-up"): [8, 10, 11],
                   ("Dr B", "consultation"): [18, 20, 25], ("Dr B", "follow-up"): [9, 10, 14]}
        with self.db:
            for (doctor, kind), minutes in history.items():
                for m in minutes:
                    self.queue.estimator.record(doctor, kind, m)
        day = self.clock.now().replace(hour=9, minute=0, second=0)
        plan = [("P001", "Dr A", "consultation", 0), ("P002", "Dr A", "follow-up", 15),
                ("P003", "Dr A", "consultation", 30), ("P004", "Dr A", "follow-up", 60),
                ("P005", "Dr B", "consultation", 0), ("P006", "Dr B", "consultation", 20),
                ("P007", "Dr B", "follow-up", 60)]
        for patient, doctor, kind, offset in plan:
            self.clinic.bookAppointment(patient, doctor, kind, day + timedelta(minutes=offset))
        next_day = day + timedelta(days=1)
        while next_day.weekday() >= 5:
            next_day += timedelta(days=1)
        self.clinic.bookAppointment("P008", "Dr A", "consultation", next_day)
        return self
