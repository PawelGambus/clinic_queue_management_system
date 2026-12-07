# Clinic Wait Time (prototype)

Python 3.10+ and `reportlab` (QR codes). Everything else is the standard library.

    pip install -r requirements.txt
    CLINIC_STAFF_PASSWORD=demo python3 server.py
    python3 -m unittest

Open http://127.0.0.1:8000 (user `staff`). Pages: `/` reception tablet, `/sim` Clinic System
simulator, `/tv` waiting room, `/p/<token>` patient page (via the QR button).

To scan from a phone on the same network (demo data only, this is plain HTTP):

    python3 server.py --host 0.0.0.0 --base-url http://<your-LAN-IP>:8000

## Demo

1. `/sim`: check in P001, open the card, press +2 min. The visit starts.
2. `/tv` and the patient page update within 3 seconds.
3. "Fail the next event", then check someone in. The tablet shows an alert; fix it there.

## Layout (names follow the spec)

| Spec component | File |
| --- | --- |
| Clinic System (mock, invented API) | `clinicwait/clinic_system.py` |
| Event Collector | `clinicwait/collector.py` |
| Queue Service | `clinicwait/queue_service.py` |
| Estimator | `clinicwait/estimator.py` |
| Queue DB | `clinicwait/db.py` |
| Tablet, TV, Patient Page | `static/`, `server.py` |

## Choices made where the spec is silent

- A late, not checked-in patient does not delay others; removed 90 min after the slot.
- Minutes :50 to :59 are the buffer. Bookings there are rejected; walk-ins are queued there.
- Visit duration ends at card close if there was one, otherwise at the next visit start.
- Auto-closed and reset visits are not used for the median. No history at all: 15 min.
- TV: "Delayed by N minutes" = estimated time minus the planned slot (or arrival time, if later). Under 5 min counts as On-time (`DELAY_TOLERANCE`). Walk-ins and emergencies have no plan, so no label.
- Added `checkInManually` and `startVisitManually` so staff can fix failed events.
- Open hours: Monday to Friday, 08:00 to 18:00. Doctors and patients are placeholders.

## Not production ready

- Demo clock starting 2026-12-04 09:00; data is in memory and lost on restart.
- No HTTPS, one shared staff password (admin included), no audit log or data retention.
- GDPR: no names are stored, but patient IDs and visit data are still personal data.
- Acceptance test 6 (error of at most 5 min) is not verified: it needs real visit data.
- TV readability from every seat and the 30-second QR test need checking on site.
