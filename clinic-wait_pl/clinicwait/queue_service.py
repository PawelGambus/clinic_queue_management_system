"""Queue Service: queue rules and estimated times (see the tech spec)."""
import secrets
import threading
from datetime import datetime, timedelta
from functools import wraps

from . import messages
from .estimator import Estimator

OPEN_HOUR, CLOSE_HOUR = 8, 18          # Monday to Friday
BUFFER_FROM_MINUTE = 50                # minutes :50-:59 of every hour stay unbooked
CARD_OPEN_THRESHOLD = timedelta(minutes=2)
AUTO_CLOSE = timedelta(minutes=90)
NO_SHOW = timedelta(minutes=90)
DELAY_TOLERANCE = timedelta(minutes=5)  # smaller predicted delays count as on time
PLANNED_WINDOW = timedelta(minutes=90)  # the TV shows planned patients this far ahead
SEVERITIES = ("critical", "high", "medium", "low")  # most urgent first


def operation(fn):
    """One lock, one transaction; time-based rules are applied before every call."""
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self.lock, self.db:
            before = self.db.total_changes
            self._tick(self.clock.now())
            result = fn(self, *args, **kwargs)
            if self.db.total_changes != before:
                self.notify()  # screens refresh at once
            return result
    return wrapper


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def _dt(text):
    return datetime.fromisoformat(text)


def _hhmm(dt):
    return dt.strftime("%H:%M")


def _number(visit):
    """The number shown to people: the ticket, with an E in front for an emergency."""
    return ("E" if visit["kind"] == "emergency" else "") + visit["ticket"]


class QueueService:
    def __init__(self, db, clock, base_url="http://127.0.0.1:8000", open_hours=(OPEN_HOUR, CLOSE_HOUR), lang=None):
        self.db, self.clock, self.base_url = db, clock, base_url
        self.t = messages.translator(lang)  # texts for errors shown to staff
        self.open_hours = open_hours  # Monday to Friday, or None for always open
        self.estimator = Estimator(db)
        self.lock = threading.RLock()
        self.changed = threading.Condition()
        self.version = 0
        self.desk_token = None  # who the patient screen at the reception desk shows

    def notify(self):
        """Wake everything waiting for a change (the TV's live connection)."""
        with self.changed:
            self.version += 1
            self.changed.notify_all()

    # ---------- events from the Event Collector ----------
    @operation
    def publishEvent(self, event):
        """Apply one event. Safe to retry: an event_id is applied once.
        Returns the QR URL for a booking, otherwise None."""
        if self.db.execute("SELECT 1 FROM seen_events WHERE event_id=?", (event["event_id"],)).fetchone():
            return None
        kind, at = event["type"], event["ts"]
        result = None
        if kind == "appointment_booked":
            slot = event["slot"]
            self._check_slot(slot)
            visit_id = self._insert(event["patient_id"], event["doctor_id"], event["visit_type"],
                                    "scheduled", slot, "booked")
            result = self._token_url(visit_id)
        elif kind == "checked_in":
            visit = self._find(event["patient_id"], at, ("booked",))
            if visit:
                self._set(visit["id"], status="present", arrived_at=_iso(at))
                self.desk_token = visit["token"]
        elif kind == "card_opened":
            self._card_opened(event["patient_id"], event["doctor_id"], at)
        elif kind == "card_closed":
            self._card_closed(event["patient_id"], event["doctor_id"], at)
        else:
            raise ValueError(self.t("err_unknown_event", kind=kind))
        self.db.execute("INSERT INTO seen_events VALUES (?)", (event["event_id"],))
        self._tick(self.clock.now())
        return result

    def _card_opened(self, patient_id, doctor_id, at):
        current = self._find(patient_id, at, ("in_visit",), doctor_id)
        if current:
            self._set(current["id"], card_closed_at=None)
            return
        # A doctor looks at one card at a time: a new card replaces the pending one.
        self.db.execute("DELETE FROM pending_opens WHERE doctor_id=?", (doctor_id,))
        visit = self._find(patient_id, at, ("present",), doctor_id)
        if visit:
            self.db.execute("INSERT INTO pending_opens VALUES (?,?,?)", (doctor_id, visit["id"], _iso(at)))

    def _card_closed(self, patient_id, doctor_id, at):
        current = self._find(patient_id, at, ("in_visit",), doctor_id)
        if current:
            self._set(current["id"], card_closed_at=_iso(at))
            return
        visit = self._find(patient_id, at, ("present",), doctor_id)
        if visit:  # closed before the threshold: it was only a look
            self.db.execute("DELETE FROM pending_opens WHERE visit_id=?", (visit["id"],))

    # ---------- time-based rules ----------
    def _tick(self, now):
        due = self.db.execute("SELECT * FROM pending_opens WHERE opened_at<=? ORDER BY opened_at",
                              (_iso(now - CARD_OPEN_THRESHOLD),)).fetchall()
        for p in due:
            self._start(p["visit_id"], _dt(p["opened_at"]))
        # Auto-closed visits are not recorded: their duration is unknown.
        self.db.execute("UPDATE visits SET status='done' WHERE status='in_visit' AND started_at<=?",
                        (_iso(now - AUTO_CLOSE),))
        self.db.execute("UPDATE visits SET status='removed' WHERE status='booked' AND slot<=?",
                        (_iso(now - NO_SHOW),))

    def _start(self, visit_id, at):
        """Start a visit, backdated to when the card was opened; ends the previous one."""
        visit = self._get(visit_id)
        self.db.execute("DELETE FROM pending_opens WHERE visit_id=?", (visit_id,))
        if visit["status"] != "present":
            return
        for prev in self.db.execute("SELECT * FROM visits WHERE doctor_id=? AND status='in_visit'",
                                    (visit["doctor_id"],)).fetchall():
            # Prefer the card-close time, so idle time between patients is not counted.
            end = _dt(prev["card_closed_at"]) if prev["card_closed_at"] else at
            minutes = (end - _dt(prev["started_at"])).total_seconds() / 60
            if 0 < minutes <= AUTO_CLOSE.total_seconds() / 60:
                self.estimator.record(prev["doctor_id"], prev["visit_type"], minutes)
            self._set(prev["id"], status="done")
        self._set(visit_id, status="in_visit", started_at=_iso(at))

    # ---------- Reception Tablet ----------
    @operation
    def addWalkIn(self, doctor_id, visit_type, emergency=False, severity=None):
        """Register a patient who has no appointment. The patient ID and the ticket number
        are generated: the next ones after those already in use."""
        if not (doctor_id and visit_type):
            raise ValueError(self.t("err_walkin_required"))
        if emergency and severity not in SEVERITIES:
            raise ValueError(self.t("err_choose_priority"))
        severity = severity if emergency else None
        now = self.clock.now()
        if emergency:
            slot, kind = now, "emergency"
        else:  # walk-ins are placed in the next buffer
            slot = now.replace(minute=BUFFER_FROM_MINUTE, second=0)
            if slot < now:
                slot += timedelta(hours=1)
            if slot.date() != now.date():
                slot = now
            kind = "walkin"
        visit_id = self._insert(self._next_patient_id(), doctor_id, visit_type, kind, slot, "present", severity,
                                unplanned_on=now.date().isoformat())
        url = self._token_url(visit_id)
        visit = self._get(visit_id)
        self.desk_token = visit["token"]
        return {"ticket": visit["ticket"], "number": _number(visit), "token": visit["token"], "url": url}

    @operation
    def createPatientToken(self, patient_id):
        """QR URL for the patient's next upcoming visit."""
        row = self.db.execute(
            "SELECT id FROM visits WHERE patient_id=? AND status IN ('booked','present') "
            "AND slot>=? ORDER BY slot", (patient_id, _iso(self.clock.now()))).fetchone()
        if not row:
            raise ValueError(self.t("err_no_upcoming"))
        return self._token_url(row["id"])

    @operation
    def reschedule(self, token, slot):
        visit = self._by_token(token)
        self._check_slot(slot)
        if slot <= self.clock.now():
            raise ValueError(self.t("err_future"))
        if visit["status"] in ("in_visit", "done"):
            raise ValueError(self.t("err_started"))
        ticket = visit["ticket"] if _dt(visit["slot"]).date() == slot.date() else self._next_ticket(slot)
        self.db.execute("DELETE FROM pending_opens WHERE visit_id=?", (visit["id"],))
        self._set(visit["id"], slot=_iso(slot), status="booked", kind="scheduled", ticket=ticket,
                  arrived_at=None, severity=None, base_kind="scheduled")

    @operation
    def removePatient(self, token):
        visit = self._by_token(token)
        self.db.execute("DELETE FROM pending_opens WHERE visit_id=?", (visit["id"],))
        self._set(visit["id"], status="removed")

    @operation
    def checkInManually(self, token):
        visit = self._by_token(token)
        if visit["status"] != "booked" or _dt(visit["slot"]).date() != self.clock.now().date():
            raise ValueError(self.t("err_today_only"))
        self._set(visit["id"], status="present", arrived_at=_iso(self.clock.now()))
        self.desk_token = visit["token"]

    @operation
    def startVisitManually(self, token):
        visit = self._by_token(token)
        if visit["status"] != "present":
            raise ValueError(self.t("err_check_in_first"))
        self._start(visit["id"], self.clock.now())

    @operation
    def resetQueue(self, doctor_id):
        """Admin: drop stuck state (current visit, pending card). Waiting patients stay."""
        self.db.execute("DELETE FROM pending_opens WHERE doctor_id=?", (doctor_id,))
        self.db.execute("UPDATE visits SET status='done' WHERE doctor_id=? AND status='in_visit'", (doctor_id,))

    @operation
    def getQueue(self):
        """Staff view of today's queue, per doctor."""
        now = self.clock.now()
        rows = []
        for doctor_id in self._doctors_today(now):
            for v, eta, state in self._estimate(doctor_id, now):
                rows.append({"doctor": doctor_id, "ticket": v["ticket"], "number": _number(v), "patient": v["patient_id"],
                             "type": v["visit_type"], "kind": v["kind"], "severity": v["severity"], "status": v["status"],
                             "token": v["token"], "time": _hhmm(eta), "slot": _hhmm(_dt(v["slot"])), "state": state})
        return {"now": _iso(now), "open": self._is_open(now), "rows": rows}

    @operation
    def rescheduleToday(self, token, hour, minute):
        """Move a visit to another time today (hour and minutes only)."""
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(self.t("err_time_range"))
        now = self.clock.now()
        self.reschedule(token, now.replace(hour=hour, minute=minute, second=0))

    @operation
    def setSeverity(self, token, severity):
        """Staff: raise, change or clear the emergency severity of a waiting patient.
        Clearing it puts the patient back where they came from (planned or walk-in)."""
        visit = self._by_token(token)
        severity = severity or None
        if severity is not None and severity not in SEVERITIES:
            raise ValueError(self.t("err_priority_invalid"))
        if visit["status"] != "present":
            raise ValueError(self.t("err_priority_waiting"))
        if severity:
            self._set(visit["id"], kind="emergency", severity=severity)
        else:
            self._set(visit["id"], kind=visit["base_kind"] or "walkin", severity=None)

    # ---------- patient screen at the reception desk ----------
    @operation
    def showOnDesk(self, token):
        self._by_token(token)
        self.desk_token = token
        self.notify()

    @operation
    def resetDesk(self):
        """Back to the welcome screen, so the next patient sees nothing of the last one."""
        self.desk_token = None
        self.notify()

    @operation
    def getDesk(self):
        """What the patient screen shows: the last patient registered or checked in.
        No patient ID; the QR code is served separately."""
        if not self.desk_token:
            return {"welcome": True}
        visit = self._by_token(self.desk_token)
        info = self.getWaitTime(self.desk_token)
        if info["state"] in ("finished", "removed"):
            return {"welcome": True}
        return {"welcome": False, "doctor": visit["doctor_id"], "ticket": info["ticket"], "number": info["number"],
                "state": info["state"], "time": info["time"], "minutes": info["minutes"],
                "delay": info["delay"], "asap": info["asap"]}

    # ---------- public screens: ticket numbers only ----------
    @operation
    def getPublicBoard(self):
        now = self.clock.now()
        is_open = self._is_open(now)
        horizon = now + PLANNED_WINDOW
        rows = []
        for doctor_id in self._doctors_today(now):
            for v, eta, state in self._estimate(doctor_id, now):
                # Everyone present, plus planned patients for the next 90 minutes.
                planned = state in ("waiting", "on time") and _dt(v["slot"]) <= horizon
                if v["status"] in ("present", "in_visit") or planned:
                    severity = v["severity"] if v["kind"] == "emergency" and state != "now" else None
                    rows.append({"ticket": v["ticket"], "number": _number(v), "time": _hhmm(eta), "state": state,
                                 "delay": self._delay(v, eta, state), "severity": severity,
                                 "asap": severity in ("critical", "high"), "_sort": eta})

        def order(r):  # only ASAP patients jump the queue; everyone else is in time order
            rank = SEVERITIES.index(r["severity"]) if r["asap"] else len(SEVERITIES)
            return (rank, r["_sort"], r["ticket"])
        rows.sort(key=order)
        for r in rows:
            del r["_sort"]
        return {"now": _iso(now), "open": is_open, "rows": rows, "unplanned_today": self._unplanned_today(now)}

    @operation
    def getWaitTime(self, token):
        now = self.clock.now()
        v = self._by_token(token)
        slot = _dt(v["slot"])
        result = {"ticket": v["ticket"], "number": _number(v), "date": slot.date().isoformat(), "time": None, "minutes": None,
                  "asap": False, "delay": None}
        if v["status"] == "done":
            return {**result, "state": "finished"}
        if v["status"] == "removed":
            return {**result, "state": "removed"}
        if slot.date() != now.date():
            return {**result, "state": "on time", "time": _hhmm(slot), "delay": 0}
        for row, eta, state in self._estimate(v["doctor_id"], now):
            if row["id"] == v["id"]:
                minutes = max(0, round((eta - now).total_seconds() / 60)) if state == "waiting" else None
                asap = (state == "waiting" and v["kind"] == "emergency" and v["severity"] in ("critical", "high"))
                return {**result, "state": state, "time": _hhmm(eta), "minutes": minutes, "asap": asap,
                        "delay": self._delay(v, eta, state)}
        raise LookupError(self.t("err_visit_not_in_queue"))

    # ---------- internals ----------
    def _estimate(self, doctor_id, now):
        """[(visit, estimated start, state)] for one doctor today.
        estimate = rest of current visit + medians of patients ahead; booked
        patients are never called before their slot, so free time absorbs delays."""
        rows = self.db.execute(
            "SELECT * FROM visits WHERE doctor_id=? AND substr(slot,1,10)=? "
            "AND status IN ('booked','present','in_visit') "
            "ORDER BY status!='in_visit', "  # only high and critical emergencies jump the queue
            "CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, slot, id",
            (doctor_id, now.date().isoformat())).fetchall()
        if not self._is_open(now) and not any(r["status"] != "booked" for r in rows):
            return [(r, _dt(r["slot"]), "on time") for r in rows]
        free, out = now, []
        for v in rows:
            length = timedelta(minutes=self.estimator.getMedian(doctor_id, v["visit_type"]))
            if v["status"] == "in_visit":
                started = _dt(v["started_at"])
                free = max(now, started + length)
                out.append((v, started, "now"))
                continue
            slot = _dt(v["slot"])
            if v["status"] == "booked" and slot < now:
                # Late and not checked in: shown, but does not delay anyone else.
                out.append((v, free, "not checked in"))
                continue
            eta = max(free, slot) if v["kind"] == "scheduled" else free
            free = eta + length
            out.append((v, eta, "waiting"))
        return out

    def _delay(self, v, eta, state):
        """Predicted delay in minutes: 0 = on time, None = no plan to compare with
        (walk-ins, emergencies, patient already in the room).
        Measured from the planned slot, or from arrival if the patient came late,
        so a patient's own lateness is not shown as the clinic's delay."""
        if state == "on time":
            return 0
        if state != "waiting" or v["kind"] != "scheduled":
            return None
        start = _dt(v["slot"])
        if v["arrived_at"]:
            start = max(start, _dt(v["arrived_at"]))
        late = eta - start
        return round(late.total_seconds() / 60) if late >= DELAY_TOLERANCE else 0

    def _is_open(self, now):
        if self.open_hours is None:
            return True
        start, end = self.open_hours
        return now.weekday() < 5 and start <= now.hour < end

    def _check_slot(self, slot):
        if not self._is_open(slot):
            raise ValueError(self.t("err_closed"))
        if slot.minute >= BUFFER_FROM_MINUTE:
            raise ValueError(self.t("err_buffer"))

    def _doctors_today(self, now):
        return [r[0] for r in self.db.execute(
            "SELECT DISTINCT doctor_id FROM visits WHERE substr(slot,1,10)=? ORDER BY 1",
            (now.date().isoformat(),))]

    def _next_ticket(self, slot):
        row = self.db.execute("SELECT MAX(CAST(ticket AS INTEGER)) FROM visits WHERE substr(slot,1,10)=?",
                              (slot.date().isoformat(),)).fetchone()
        return f"{(row[0] or 0) + 1:03d}"

    def _unplanned_today(self, now):
        """Patients registered today without an appointment (walk-ins and emergencies).
        Booked patients whose priority was raised are not counted; removed entries are not."""
        return self.db.execute("SELECT COUNT(*) FROM visits WHERE unplanned_on=? AND status!='removed'",
                               (now.date().isoformat(),)).fetchone()[0]

    def _next_patient_id(self):
        row = self.db.execute("SELECT MAX(CAST(substr(patient_id,2) AS INTEGER)) FROM visits "
                              "WHERE patient_id GLOB 'P[0-9]*'").fetchone()
        return f"P{(row[0] or 0) + 1:03d}"

    def _insert(self, patient_id, doctor_id, visit_type, kind, slot, status, severity=None, unplanned_on=None):
        return self.db.execute(
            "INSERT INTO visits (patient_id,doctor_id,visit_type,kind,slot,ticket,token,status,severity,base_kind,unplanned_on) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (patient_id, doctor_id, visit_type, kind, _iso(slot), self._next_ticket(slot),
             secrets.token_urlsafe(16), status, severity,
             "walkin" if kind == "emergency" else kind, unplanned_on)).lastrowid

    def _token_url(self, visit_id):
        return f"{self.base_url}/p/{self._get(visit_id)['token']}"

    def _get(self, visit_id):
        return self.db.execute("SELECT * FROM visits WHERE id=?", (visit_id,)).fetchone()

    def _by_token(self, token):
        row = self.db.execute("SELECT * FROM visits WHERE token=?", (token,)).fetchone()
        if not row:
            raise LookupError(self.t("err_unknown_token"))
        return row

    def _find(self, patient_id, at, statuses, doctor_id=None):
        marks = ",".join("?" * len(statuses))
        sql = (f"SELECT * FROM visits WHERE patient_id=? AND substr(slot,1,10)=? AND status IN ({marks})")
        args = [patient_id, at.date().isoformat(), *statuses]
        if doctor_id:
            sql += " AND doctor_id=?"
            args.append(doctor_id)
        return self.db.execute(sql + " ORDER BY slot", args).fetchone()

    def _set(self, visit_id, **fields):
        columns = ",".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE visits SET {columns} WHERE id=?", (*fields.values(), visit_id))
