"""Estimator: median visit duration per doctor and visit type."""
from statistics import median

DEFAULT_MINUTES = 15


class Estimator:
    def __init__(self, db):
        self.db = db

    def getMedian(self, doctor_id, visit_type):
        # Most specific history first, then wider fallbacks for a cold start.
        for where, args in (
            ("doctor_id=? AND visit_type=?", (doctor_id, visit_type)),
            ("doctor_id=?", (doctor_id,)),
            ("visit_type=?", (visit_type,)),
        ):
            rows = self.db.execute(f"SELECT minutes FROM history WHERE {where}", args).fetchall()
            if rows:
                return median(r["minutes"] for r in rows)
        return DEFAULT_MINUTES

    def record(self, doctor_id, visit_type, minutes):
        self.db.execute("INSERT INTO history VALUES (?,?,?)", (doctor_id, visit_type, minutes))
