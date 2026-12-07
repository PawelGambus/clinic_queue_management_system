"""Tests named after the acceptance tests in the spec, plus the queue rules."""
import unittest
from datetime import datetime, timedelta

from clinicwait.app import App


def minutes(text):
    h, m = map(int, text.split(":"))
    return h * 60 + m


class Base(unittest.TestCase):
    def setUp(self):
        self.app = App().seed()
        self.q, self.clinic, self.clock = self.app.queue, self.app.clinic, self.app.clock
        self.addCleanup(self.app.db.close)

    def row(self, patient):
        return next((r for r in self.q.getQueue()["rows"] if r["patient"] == patient), None)

    def token(self, patient):
        return next(url for p, url in self.clinic.sent if p == patient).rsplit("/", 1)[1]

    def start(self, patient, doctor="Dr A"):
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
        self.clinic.openCard("P001", "Dr A")
        self.clock.advance(1)
        self.assertEqual(self.row("P001")["status"], "present")
        self.clock.advance(1)
        self.assertEqual(self.row("P001")["status"], "in_visit")
        self.assertEqual(self.row("P001")["time"], "09:10")   # backdated to card open
        self.assertEqual(self.row("P002")["time"], "09:25")   # 09:10 + 15 min median

    def test_3_tv_shows_checked_in_tickets_without_personal_data(self):
        self.assertEqual(self.q.getPublicBoard()["rows"], [])
        self.clinic.checkInPatient("P001")
        rows = self.q.getPublicBoard()["rows"]
        self.assertEqual([set(r) for r in rows], [{"ticket", "time", "state", "delay"}])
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
        app = App()
        self.addCleanup(app.db.close)
        app.clock._fixed = datetime(2026, 12, 4, 7, 0)
        app.seed()
        self.assertFalse(app.queue.getQueue()["open"])
        self.assertTrue(all(r["state"] == "on time" for r in app.queue.getQueue()["rows"]))
        self.assertEqual(len(app.queue.getPublicBoard()["rows"]), 7)


class Rules(Base):
    def test_a_short_look_at_a_card_is_not_a_visit(self):
        self.clinic.checkInPatient("P001")
        self.clinic.openCard("P001", "Dr A")
        self.clock.advance(1)
        self.clinic.closeCard("P001", "Dr A")
        self.clock.advance(5)
        self.assertEqual(self.row("P001")["status"], "present")

    def test_next_visit_ends_previous_and_idle_time_is_not_counted(self):
        self.start("P001")
        self.clock.advance(10)                       # 12 min after the card was opened
        self.clinic.closeCard("P001", "Dr A")
        self.clock.advance(20)                       # idle
        self.start("P002")
        self.assertIsNone(self.row("P001"))
        values = [r[0] for r in self.app.db.execute(
            "SELECT minutes FROM history WHERE doctor_id='Dr A' AND visit_type='consultation'")]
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
        self.q.addWalkIn("W1", "Dr A", "consultation")
        self.q.addWalkIn("E1", "Dr A", "consultation", emergency=True)
        order = [r["patient"] for r in self.q.getQueue()["rows"] if r["doctor"] == "Dr A"]
        self.assertEqual(order[0], "E1")
        self.assertEqual(order[-2:], ["W1", "P004"])  # buffer 09:50 before the 10:00 slot

    def test_booking_inside_buffer_is_rejected(self):
        with self.assertRaises(ValueError):
            self.clinic.bookAppointment("P9", "Dr A", "follow-up", datetime(2026, 12, 4, 10, 55))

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
        self.q.resetQueue("Dr A")
        self.assertIsNone(self.row("P001"))
        self.assertIsNotNone(self.row("P002"))


class TvBoard(Base):
    def board(self):
        return {r["ticket"]: r["delay"] for r in self.q.getPublicBoard()["rows"]}

    def test_on_time_when_the_estimate_matches_the_plan(self):
        self.clinic.checkInPatient("P002")
        self.assertEqual(self.board(), {"002": 0})

    def test_delay_is_measured_against_the_planned_slot(self):
        for p in ("P001", "P002", "P003"):
            self.clinic.checkInPatient(p)
        self.q.addWalkIn("E1", "Dr A", "consultation", emergency=True)   # takes 15 min first
        self.assertEqual(self.board(), {"008": None, "001": 15, "002": 15, "003": 10})

    def test_small_delays_count_as_on_time(self):
        self.clinic.checkInPatient("P001")
        self.q.addWalkIn("E1", "Dr A", "follow-up", emergency=True)      # 10 min -> delay 10
        self.assertEqual(self.board()["001"], 10)
        self.q.removePatient(next(r["token"] for r in self.q.getQueue()["rows"] if r["patient"] == "E1"))
        self.assertEqual(self.board()["001"], 0)

    def test_late_arrival_is_not_a_clinic_delay(self):
        self.clock.advance(20)
        self.clinic.checkInPatient("P001")   # planned 09:00, arrives 09:20, doctor is free
        self.assertEqual(self.board(), {"001": 0})

    def test_no_plan_no_label_in_room_or_walk_in(self):
        self.start("P001")
        self.q.addWalkIn("W1", "Dr B", "consultation")
        self.assertEqual(self.board(), {"001": None, "008": None})

    def test_closed_clinic_shows_everyone_on_time(self):
        app = App()
        self.addCleanup(app.db.close)
        app.clock._fixed = datetime(2026, 12, 4, 7, 0)
        app.seed()
        self.assertEqual({r["delay"] for r in app.queue.getPublicBoard()["rows"]}, {0})


if __name__ == "__main__":
    unittest.main()
