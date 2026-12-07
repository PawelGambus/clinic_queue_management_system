"""Wires the components together and seeds demo data."""
from datetime import datetime, timedelta

from . import messages
from .clinic_system import ClinicSystem
from .clock import Clock
from .collector import EventCollector
from .db import connect
from .queue_service import QueueService, _iso

DOCTORS = ["lek. A", "lek. B"]
VISIT_TYPES = ["consultation", "follow-up"]
DEMO_START = datetime(2026, 12, 4, 9, 0)  # a Friday; used by the tests


class App:
    def __init__(self, clock=None, base_url="http://127.0.0.1:8000", open_hours=(8, 18), lang=None):
        self.lang = lang or messages.DEFAULT_LANG
        self.clock = clock or Clock()
        self.db = connect()
        self.queue = QueueService(self.db, self.clock, base_url, open_hours, self.lang)
        self.collector = EventCollector(self.queue, self.clock)
        self.clinic = ClinicSystem(self.collector)

    def seed_history(self):
        history = {("lek. A", "consultation"): [14, 15, 18], ("lek. A", "follow-up"): [8, 10, 11],
                   ("lek. B", "consultation"): [18, 20, 25], ("lek. B", "follow-up"): [9, 10, 14]}
        with self.db:
            for (doctor, kind), minutes in history.items():
                for m in minutes:
                    self.queue.estimator.record(doctor, kind, m)

    def seed(self):
        """Fixed 09:00 schedule on the clock's day (tests)."""
        self.seed_history()
        day = self.clock.now().replace(hour=9, minute=0, second=0)
        plan = [("P001", "lek. A", "consultation", 0), ("P002", "lek. A", "follow-up", 15),
                ("P003", "lek. A", "consultation", 30), ("P004", "lek. A", "follow-up", 60),
                ("P005", "lek. B", "consultation", 0), ("P006", "lek. B", "consultation", 20),
                ("P007", "lek. B", "follow-up", 60)]
        for patient, doctor, kind, offset in plan:
            self.clinic.bookAppointment(patient, doctor, kind, day + timedelta(minutes=offset))
        next_day = day + timedelta(days=1)
        while next_day.weekday() >= 5:
            next_day += timedelta(days=1)
        self.clinic.bookAppointment("P008", "lek. A", "consultation", next_day)
        return self

    def seed_live(self):
        """Demo queue around the computer's current time: the schedule started 30 minutes
        before now. Earlier patients are done or in the room, later ones are still to come."""
        self.seed_history()
        now = self.clock.now().replace(second=0)
        start = now - timedelta(minutes=30)
        # (patient, doctor, visit type, minutes after start, progress)
        plan = [("P001", "lek. A", "consultation", 0, "done"),
                ("P002", "lek. A", "follow-up", 15, "room"),
                ("P003", "lek. A", "consultation", 35, None),
                ("P004", "lek. A", "follow-up", 50, None),
                ("P005", "lek. A", "consultation", 75, None),
                ("P006", "lek. A", "follow-up", 135, None),       # beyond the TV's 90 minutes
                ("P007", "lek. B", "consultation", 0, "done"),
                ("P008", "lek. B", "consultation", 20, "room"),
                ("P009", "lek. B", "follow-up", 40, "present"),   # arrived early
                ("P010", "lek. B", "consultation", 60, None),
                ("P011", "lek. B", "follow-up", 90, None)]
        q = self.queue
        with self.db:  # direct inserts: this is a snapshot of a day already under way
            for patient, doctor, kind, offset, progress in plan:
                slot = start + timedelta(minutes=offset)
                visit = q._insert(patient, doctor, kind, "scheduled", slot, "booked")
                if progress == "done":
                    q._set(visit, status="done", started_at=_iso(slot))
                elif progress == "room":
                    q._set(visit, status="in_visit", started_at=_iso(slot))
                elif progress == "present":
                    q._set(visit, status="present", arrived_at=_iso(now))
            q._insert("P012", "lek. A", "consultation", "scheduled",
                      (start + timedelta(days=1)).replace(hour=9, minute=0), "booked")
        return self
