"""Tests named after the acceptance tests in the spec, plus the queue rules."""
import re
import unittest
from pathlib import Path
from datetime import datetime, timedelta

from clinicwait.app import App, DEMO_START
from clinicwait.clock import Clock


def minutes(text):
    h, m = map(int, text.split(":"))
    return h * 60 + m


class Base(unittest.TestCase):
    def setUp(self):
        self.app = App(Clock(DEMO_START)).seed()
        self.q, self.clinic, self.clock = self.app.queue, self.app.clinic, self.app.clock
        self.addCleanup(self.app.db.close)
        self.names = {}   # test label -> token, for walk-ins (their patient IDs are generated)

    def add(self, label, doctor, visit, **kwargs):
        result = self.q.addWalkIn(doctor, visit, **kwargs)
        self.names[label] = result["token"]
        return result

    def label(self, row):
        return next((name for name, token in self.names.items() if token == row["token"]), row["patient"])

    def row(self, patient):
        return next((r for r in self.q.getQueue()["rows"] if self.label(r) == patient), None)

    def order(self, doctor="lek. A"):
        return [self.label(r) for r in self.q.getQueue()["rows"] if r["doctor"] == doctor]

    def token(self, patient):
        return next(url for p, url in self.clinic.sent if p == patient).rsplit("/", 1)[1]

    def start(self, patient, doctor="lek. A"):
        self.clinic.checkInPatient(patient)
        self.clinic.openCard(patient, doctor)
        self.clock.advance(2)


class Acceptance(Base):
    def test_1_check_in_updates_the_whole_queue(self):
        self.clock.advance(20)                      # 09:20, P001 is late and absent
        before = self.row("P002")["time"]
        self.clinic.checkInPatient("P001")          # now takes a place ahead of P002
        self.assertEqual(self.row("P001")["state"], "waiting")
        self.assertGreater(minutes(self.row("P002")["time"]), minutes(before))

    def test_2_card_open_for_2_minutes_starts_visit_and_updates_times(self):
        self.clock.advance(10)
        self.clinic.checkInPatient("P001")
        self.clinic.openCard("P001", "lek. A")
        self.clock.advance(1)
        self.assertEqual(self.row("P001")["status"], "present")
        self.clock.advance(1)
        self.assertEqual(self.row("P001")["status"], "in_visit")
        self.assertEqual(self.row("P001")["time"], "09:10")   # backdated to card open
        self.assertEqual(self.row("P002")["time"], "09:25")   # 09:10 + 15 min median

    def test_3_tv_shows_checked_in_tickets_without_personal_data(self):
        self.clinic.checkInPatient("P001")
        rows = self.q.getPublicBoard()["rows"]
        self.assertIn("001", [r["ticket"] for r in rows])
        for r in rows:
            self.assertEqual(set(r), {"ticket", "number", "time", "state", "delay", "severity", "asap"})
        self.assertNotIn("P001", str(rows))

    def test_4_qr_from_booking_works_without_login_or_form(self):
        result = self.q.getWaitTime(self.token("P003"))
        self.assertEqual((result["state"], result["time"]), ("waiting", "09:30"))
        self.assertNotIn("P003", str(result))

    def test_5_staff_see_present_patients_and_times(self):
        self.clinic.checkInPatient("P002")
        self.assertEqual((self.row("P002")["status"], self.row("P002")["time"]), ("present", "09:15"))

    @unittest.skip("6: prediction error <= 5 min needs real visit data")
    def test_6_prediction_error(self):
        pass

    def test_7_other_day_is_on_time(self):
        result = self.q.getWaitTime(self.token("P008"))
        self.assertEqual((result["state"], result["time"]), ("on time", "09:00"))

    def test_7_closed_clinic_is_on_time(self):
        app = App(Clock(datetime(2026, 12, 4, 7, 45)))   # closed; planned patients within 90 min: 3
        self.addCleanup(app.db.close)
        app.seed()
        self.assertFalse(app.queue.getQueue()["open"])
        self.assertTrue(all(r["state"] == "on time" for r in app.queue.getQueue()["rows"]))
        self.assertEqual(len(app.queue.getPublicBoard()["rows"]), 3)


class Rules(Base):
    def test_a_short_look_at_a_card_is_not_a_visit(self):
        self.clinic.checkInPatient("P001")
        self.clinic.openCard("P001", "lek. A")
        self.clock.advance(1)
        self.clinic.closeCard("P001", "lek. A")
        self.clock.advance(5)
        self.assertEqual(self.row("P001")["status"], "present")

    def test_next_visit_ends_previous_and_idle_time_is_not_counted(self):
        self.start("P001")
        self.clock.advance(10)                       # 12 min after the card was opened
        self.clinic.closeCard("P001", "lek. A")
        self.clock.advance(20)                       # idle
        self.start("P002")
        self.assertIsNone(self.row("P001"))
        values = [r[0] for r in self.app.db.execute(
            "SELECT minutes FROM history WHERE doctor_id='lek. A' AND visit_type='consultation'")]
        self.assertEqual(sorted(values), [12, 14, 15, 18])

    def test_auto_close_after_90_minutes_is_not_recorded(self):
        count = lambda: self.app.db.execute("SELECT COUNT(*) FROM history").fetchone()[0]
        before = count()
        self.start("P001")
        self.clock.advance(90)
        self.assertIsNone(self.row("P001"))
        self.assertEqual(count(), before)

    def test_no_show_is_removed_after_90_minutes(self):
        self.clock.advance(89)
        self.assertIsNotNone(self.row("P001"))
        self.clock.advance(1)
        self.assertIsNone(self.row("P001"))
        self.assertEqual(self.q.getWaitTime(self.token("P001"))["state"], "removed")

    def test_rescheduled_patient_is_kept(self):
        self.q.reschedule(self.token("P001"), datetime(2026, 12, 4, 14, 0))
        self.clock.advance(120)
        self.assertEqual(self.row("P001")["time"], "14:00")

    def test_late_absent_patient_does_not_delay_others(self):
        self.clock.advance(16)
        self.clinic.checkInPatient("P002")
        self.assertEqual(self.row("P001")["state"], "not checked in")
        self.assertEqual(self.row("P002")["time"], "09:16")

    def test_emergency_goes_first_and_walk_in_waits_for_buffer(self):
        self.clinic.checkInPatient("P001")
        self.add("W1", "lek. A", "consultation")
        self.add("E1", "lek. A", "consultation", emergency=True, severity="high")
        order = self.order()
        self.assertEqual(order[0], "E1")
        self.assertEqual(order[-2:], ["W1", "P004"])  # buffer 09:50 before the 10:00 slot

    def test_booking_inside_buffer_is_rejected(self):
        with self.assertRaises(ValueError):
            self.clinic.bookAppointment("P9", "lek. A", "follow-up", datetime(2026, 12, 4, 10, 55))

    def test_two_failed_attempts_recover_three_raise_an_alert(self):
        self.app.collector.fail_next = 2
        self.clinic.checkInPatient("P001")
        self.assertEqual(self.row("P001")["status"], "present")
        self.app.collector.fail_next = 3
        self.clinic.checkInPatient("P002")
        self.assertEqual(self.row("P002")["status"], "booked")
        self.assertEqual(len(self.app.collector.alerts), 1)
        self.q.checkInManually(self.token("P002"))
        self.assertEqual(self.row("P002")["status"], "present")

    def test_reset_clears_stuck_visit_only(self):
        self.start("P001")
        self.q.resetQueue("lek. A")
        self.assertIsNone(self.row("P001"))
        self.assertIsNotNone(self.row("P002"))


class TvBoard(Base):
    def board(self):
        return {r["ticket"]: r["delay"] for r in self.q.getPublicBoard()["rows"]}

    def test_on_time_when_the_estimate_matches_the_plan(self):
        self.clinic.checkInPatient("P002")
        self.assertEqual(self.board()["002"], 0)

    def test_delay_is_measured_against_the_planned_slot(self):
        for p in ("P001", "P002", "P003"):
            self.clinic.checkInPatient(p)
        self.add("E1", "lek. A", "consultation", emergency=True, severity="high")   # 15 min first
        board = self.board()
        self.assertEqual([board[t] for t in ("008", "001", "002", "003")], [None, 15, 15, 10])

    def test_small_delays_count_as_on_time(self):
        self.clinic.checkInPatient("P001")
        self.add("E1", "lek. A", "follow-up", emergency=True, severity="high")   # 10 min -> delay 10
        self.assertEqual(self.board()["001"], 10)
        self.q.removePatient(self.names["E1"])
        self.assertEqual(self.board()["001"], 0)

    def test_late_arrival_is_not_a_clinic_delay(self):
        self.clock.advance(20)
        self.clinic.checkInPatient("P001")   # planned 09:00, arrives 09:20, doctor is free
        self.assertEqual(self.board()["001"], 0)

    def test_no_plan_no_label_in_room_or_walk_in(self):
        self.start("P001")
        self.add("W1", "lek. B", "consultation")
        board = self.board()
        self.assertEqual((board["001"], board["008"]), (None, None))

    def test_closed_clinic_shows_everyone_on_time(self):
        app = App(Clock(datetime(2026, 12, 4, 7, 45)))   # closed; planned patients within 90 min: 3
        self.addCleanup(app.db.close)
        app.seed()
        self.assertEqual({r["delay"] for r in app.queue.getPublicBoard()["rows"]}, {0})


class Emergency(Base):
    def board(self):
        return self.q.getPublicBoard()["rows"]

    def test_severity_is_required_and_checked(self):
        for bad in (None, "", "urgent"):
            with self.assertRaises(ValueError):
                self.add("E1", "lek. A", "consultation", emergency=True, severity=bad)
        self.assertIsNone(self.row("E1"))

    def test_emergency_is_on_the_tv_at_once_most_urgent_first(self):
        self.add("E1", "lek. A", "consultation", emergency=True, severity="low")
        self.add("E2", "lek. B", "consultation", emergency=True, severity="critical")
        self.add("E3", "lek. A", "consultation", emergency=True, severity="high")
        first = self.board()[:2]
        self.assertEqual([r["severity"] for r in first], ["critical", "high"])
        self.assertEqual([r["asap"] for r in first], [True, True])
        self.assertTrue(all(r["number"].startswith("E") for r in first))
        low = next(r for r in self.board() if r["severity"] == "low")   # in time order with the others
        self.assertFalse(low["asap"])
        self.assertEqual(self.board().index(low) >= 2, True)
        self.assertNotIn("E2", str(first))

    def test_only_high_and_critical_jump_the_queue(self):
        self.add("E1", "lek. A", "consultation", emergency=True, severity="medium")
        self.add("E2", "lek. A", "consultation", emergency=True, severity="critical")
        order = self.order()
        self.assertEqual(order[0], "E2")
        self.assertLess(order.index("P001"), order.index("E1"))   # same slot, booked earlier
        self.assertLess(order.index("E1"), order.index("P002"))   # arrived before P002's slot

    def test_numbers_are_generated_and_emergencies_get_an_e(self):
        first = self.add("W1", "lek. A", "consultation")
        second = self.add("E1", "lek. B", "consultation", emergency=True, severity="low")
        self.assertEqual((first["number"], second["number"]), ("008", "E009"))   # tickets run per day: 7 booked today
        self.assertEqual((self.row("W1")["patient"], self.row("E1")["patient"]), ("P009", "P010"))
        self.assertEqual(self.q.getWaitTime(second["token"])["number"], "E009")
        self.assertEqual(self.q.getDesk()["number"], "E009")


    def test_emergency_in_the_room_is_a_normal_row(self):
        token = self.add("E1", "lek. A", "consultation", emergency=True, severity="critical")["token"]
        self.q.startVisitManually(token)
        row = next(r for r in self.board() if r["state"] == "now" and r["time"] == "09:00")
        self.assertIsNone(row["severity"])
        self.assertTrue(self.q.getWaitTime(token)["state"] == "now")

    def test_patient_page_says_asap_for_high_and_critical_only(self):
        high = self.add("E1", "lek. A", "consultation", emergency=True, severity="high")["token"]
        low = self.add("E2", "lek. B", "consultation", emergency=True, severity="low")["token"]
        self.assertTrue(self.q.getWaitTime(high)["asap"])
        self.assertFalse(self.q.getWaitTime(low)["asap"])

    def test_non_emergency_ignores_severity(self):
        self.add("W1", "lek. A", "consultation", severity="critical")
        self.assertIsNone(self.row("W1")["severity"])


class UnplannedCounter(Base):
    def count(self):
        return self.q.getPublicBoard()["unplanned_today"]

    def test_counts_walk_ins_and_emergencies_registered_today(self):
        self.assertEqual(self.count(), 0)                      # booked patients are planned
        self.add("W1", "lek. A", "consultation")
        self.add("E1", "lek. B", "consultation", emergency=True, severity="low")
        self.assertEqual(self.count(), 2)

    def test_raising_the_priority_of_a_booked_patient_is_not_a_new_unplanned_admission(self):
        self.clinic.checkInPatient("P002")
        self.q.setSeverity(self.token("P002"), "high")
        self.assertEqual(self.count(), 0)

    def test_removed_entries_are_not_counted_and_a_move_does_not_uncount(self):
        gone = self.add("W1", "lek. A", "consultation")["token"]
        moved = self.add("W2", "lek. A", "consultation")["token"]
        self.q.removePatient(gone)
        self.q.rescheduleToday(moved, 15, 0)
        self.assertEqual(self.count(), 1)

    def test_a_new_day_starts_at_zero(self):
        self.add("W1", "lek. A", "consultation")
        self.clock.advance(24 * 60)
        self.assertEqual(self.count(), 0)


class PlannedWindow(Base):
    def tickets(self):
        return [r["ticket"] for r in self.q.getPublicBoard()["rows"]]

    def test_planned_patients_are_shown_for_the_next_90_minutes(self):
        self.clinic.bookAppointment("P20", "lek. A", "follow-up", datetime(2026, 12, 4, 10, 30))   # 08 ticket
        self.clinic.bookAppointment("P21", "lek. A", "follow-up", datetime(2026, 12, 4, 10, 45))   # 09 ticket
        shown = self.tickets()
        self.assertIn("004", shown)        # P004 at 10:00
        self.assertIn("008", shown)        # 10:30 is exactly 90 minutes ahead
        self.assertNotIn("009", shown)     # 10:45 is not
        self.assertNotIn("008", self.tickets()[:0])
        self.clock.advance(15)
        self.assertIn("009", self.tickets())

    def test_not_checked_in_late_patients_are_not_listed(self):
        self.clock.advance(20)
        self.assertNotIn("001", self.tickets())      # planned 09:00, absent
        self.clinic.checkInPatient("P001")
        self.assertIn("001", self.tickets())


class LiveUpdates(Base):
    def test_changes_wake_the_screens_reads_do_not(self):
        version = self.q.version
        self.q.getPublicBoard()
        self.q.getQueue()
        self.assertEqual(self.q.version, version)
        self.clinic.checkInPatient("P001")
        self.assertGreater(self.q.version, version)


class Desk(Base):
    def test_starts_on_the_welcome_screen(self):
        self.assertEqual(self.q.getDesk(), {"welcome": True})

    def test_check_in_shows_the_patient_without_personal_data(self):
        self.clinic.checkInPatient("P003")
        desk = self.q.getDesk()
        self.assertEqual((desk["welcome"], desk["doctor"], desk["ticket"], desk["delay"]), (False, "lek. A", "003", 0))
        self.assertNotIn("P003", str(desk))

    def test_the_next_registration_replaces_the_screen_and_reset_clears_it(self):
        self.clinic.checkInPatient("P003")
        walk_in = self.add("W1", "lek. B", "follow-up")
        self.assertEqual(self.q.getDesk()["ticket"], walk_in["ticket"])
        self.add("E1", "lek. A", "consultation", emergency=True, severity="high")
        self.assertTrue(self.q.getDesk()["asap"])
        self.q.resetDesk()
        self.assertEqual(self.q.getDesk(), {"welcome": True})
        self.q.checkInManually(self.token("P004"))
        self.assertEqual(self.q.getDesk()["ticket"], "004")

    def test_staff_can_show_any_entry(self):
        self.q.showOnDesk(self.token("P006"))
        self.assertEqual(self.q.getDesk()["doctor"], "lek. B")

    def test_delay_reaches_the_screen(self):
        self.add("E1", "lek. A", "consultation", emergency=True, severity="high")
        self.clinic.checkInPatient("P001")        # now behind a 15 minute emergency
        self.assertEqual(self.q.getDesk()["delay"], 15)

    def test_screen_goes_back_to_welcome_when_the_patient_leaves_the_queue(self):
        self.clinic.checkInPatient("P003")
        self.q.removePatient(self.token("P003"))
        self.assertEqual(self.q.getDesk(), {"welcome": True})

    def test_changes_reach_the_live_connection(self):
        version = self.q.version
        self.q.resetDesk()
        self.assertGreater(self.q.version, version)


class SeverityChange(Base):
    def test_raise_and_clear_a_planned_patient(self):
        self.clinic.checkInPatient("P002")
        token = self.token("P002")
        self.q.setSeverity(token, "high")
        self.assertEqual((self.row("P002")["kind"], self.row("P002")["severity"]), ("emergency", "high"))
        on_tv = {r["ticket"]: r for r in self.q.getPublicBoard()["rows"]}["002"]
        self.assertEqual((on_tv["severity"], on_tv["asap"]), ("high", True))
        self.q.setSeverity(token, "")
        self.assertEqual((self.row("P002")["kind"], self.row("P002")["severity"]), ("scheduled", None))

    def test_change_between_severities_reorders_the_queue(self):
        a = self.add("E1", "lek. A", "consultation", emergency=True, severity="low")["token"]
        self.add("E2", "lek. A", "consultation", emergency=True, severity="high")
        self.assertEqual(self.order()[0], "E2")
        self.q.setSeverity(a, "critical")
        self.assertEqual(self.order()[:2], ["E1", "E2"])

    def test_clearing_an_emergency_makes_it_a_walk_in(self):
        token = self.add("E1", "lek. A", "consultation", emergency=True, severity="low")["token"]
        self.q.setSeverity(token, None)
        self.assertEqual((self.row("E1")["kind"], self.row("E1")["severity"]), ("walkin", None))

    def test_only_for_patients_who_are_waiting(self):
        with self.assertRaises(ValueError):
            self.q.setSeverity(self.token("P003"), "high")            # has not arrived
        self.start("P001")
        with self.assertRaises(ValueError):
            self.q.setSeverity(self.token("P001"), "high")            # already in the room
        self.clinic.checkInPatient("P002")
        with self.assertRaises(ValueError):
            self.q.setSeverity(self.token("P002"), "urgent")


class RescheduleToday(Base):
    def test_hour_and_minutes_only(self):
        self.q.rescheduleToday(self.token("P003"), 11, 30)
        self.assertEqual(self.row("P003")["slot"], "11:30")

    def test_bad_times_are_refused(self):
        token = self.token("P003")
        for hour, minute in ((9, 75), (25, 0), (-1, 10), (8, 0), (11, 55)):   # range, past, buffer
            with self.assertRaises(ValueError, msg=(hour, minute)):
                self.q.rescheduleToday(token, hour, minute)
        self.assertEqual(self.row("P003")["slot"], "09:30")


class LiveSeed(unittest.TestCase):
    def test_schedule_started_30_minutes_before_the_computers_time(self):
        now = datetime(2026, 12, 7, 15, 10, 42)
        app = App(Clock(now), open_hours=None).seed_live()
        self.addCleanup(app.db.close)
        first = app.db.execute("SELECT MIN(slot) FROM visits WHERE substr(slot,1,10)='2026-12-07'").fetchone()[0]
        self.assertEqual(first, "2026-12-07T14:40:00")
        rows = app.queue.getQueue()["rows"]
        self.assertEqual(sorted({r["status"] for r in rows}), ["booked", "in_visit", "present"])
        board = app.queue.getPublicBoard()
        self.assertTrue(board["open"])
        self.assertIn("now", [r["state"] for r in board["rows"]])
        self.assertEqual(len(board["rows"]), 8)      # 2 in room, 1 present, 5 planned within 90 min

    def test_demo_is_open_at_night_when_no_hours_are_set(self):
        app = App(Clock(datetime(2026, 12, 6, 23, 10)), open_hours=None).seed_live()   # a Sunday
        self.addCleanup(app.db.close)
        self.assertTrue(app.queue.getPublicBoard()["open"])


if __name__ == "__main__":
    unittest.main()


class Texts(unittest.TestCase):
    """Every language has the same keys, and every key a page uses exists."""
    static = Path(__file__).parent.parent / "static"

    def test_languages_have_the_same_keys_and_plural_forms(self):
        from clinicwait import messages
        en, pl = messages.EN, messages.PL
        self.assertEqual(set(en), set(pl))
        for key in en:
            self.assertEqual(isinstance(en[key], list), isinstance(pl[key], list), key)
        self.assertEqual(len(pl["status_delayed"]), 3)

    def test_pages_only_use_keys_that_exist(self):
        from clinicwait import messages
        used = set()
        for page in self.static.glob("*.html"):
            text = page.read_text()
            used |= set(re.findall(r"\{\{(\w[\w -]*)\}\}", text))
            used |= set(re.findall(r"\bT\.(\w+)", text))
            used |= set(re.findall(r'\b(?:plural|fmt)\("(\w+)"', text))
        used.discard("lang")
        self.assertTrue(used)
        self.assertEqual(used - set(messages.EN), set())

    def test_every_visible_key_is_used_somewhere(self):
        from clinicwait import messages
        code = "".join(p.read_text() for p in self.static.glob("*.html"))
        dynamic = ("sev_", "visit_", "kind_", "state_", "err_")   # looked up by name at run time
        unused = [k for k in messages.EN if not k.startswith(dynamic) and k not in code]
        self.assertEqual(unused, [])

    def test_error_texts_follow_the_language(self):
        app = App(Clock(DEMO_START), lang="pl").seed()
        self.addCleanup(app.db.close)
        with self.assertRaises(ValueError) as caught:
            app.queue.addWalkIn("lek. A", "consultation", emergency=True)
        self.assertIn("priorytet", str(caught.exception))

    def test_this_package_speaks_polish_by_default(self):
        from clinicwait import messages
        self.assertEqual(messages.DEFAULT_LANG, "pl")
        app = App(Clock(DEMO_START)).seed()
        self.addCleanup(app.db.close)
        with self.assertRaises(ValueError) as caught:
            app.queue.addWalkIn("lek. A", "consultation", emergency=True)
        self.assertIn("priorytet", str(caught.exception))
