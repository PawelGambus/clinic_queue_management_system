"""Event Collector: receives Clinic System events and forwards them, 3 attempts."""
import uuid

ATTEMPTS = 3


class EventCollector:
    def __init__(self, queue, clock):
        self.queue, self.clock = queue, clock
        self.alerts = []       # kept here so they survive a Queue Service outage
        self.fail_next = 0     # demo/test hook: make the next N delivery attempts fail

    def onAppointmentBooked(self, patient_id, doctor_id, visit_type, slot):
        return self._publish("appointment_booked", patient_id=patient_id, doctor_id=doctor_id,
                             visit_type=visit_type, slot=slot)

    def onPatientCheckedIn(self, patient_id, ts=None):
        return self._publish("checked_in", ts=ts, patient_id=patient_id)

    def onCardOpened(self, patient_id, doctor_id, ts=None):
        return self._publish("card_opened", ts=ts, patient_id=patient_id, doctor_id=doctor_id)

    def onCardClosed(self, patient_id, doctor_id, ts=None):
        return self._publish("card_closed", ts=ts, patient_id=patient_id, doctor_id=doctor_id)

    def _publish(self, kind, ts=None, **data):
        event = {"event_id": uuid.uuid4().hex, "type": kind, "ts": ts or self.clock.now(), **data}
        for _ in range(ATTEMPTS):
            try:
                if self.fail_next > 0:
                    self.fail_next -= 1
                    raise ConnectionError("simulated delivery failure")
                return self.queue.publishEvent(event)
            except ValueError:
                raise  # invalid data: retrying cannot help
            except Exception:
                continue
        self.alerts.append(f"{event['ts']:%H:%M} {kind} for patient {data['patient_id']} "
                           "was not delivered. Fix the queue manually.")
        return None
