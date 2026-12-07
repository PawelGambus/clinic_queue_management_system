# Clinic Wait Time (prototype)

Python 3.10+ and `reportlab` (QR codes). Everything else is the standard library.

    pip install -r requirements.txt
    CLINIC_STAFF_PASSWORD=demo python3 server.py
    python3 -m unittest

Open http://127.0.0.1:8000 (user `staff`). Pages:

| Page | For | Login |
| --- | --- | --- |
| `/` | Reception, staff screen: queue management and a live preview of the patient screen | staff |
| `/desk` | Reception, patient screen (tablet fixed to the desk) | staff (log in once on that tablet) |
| `/tv` | Waiting room TV | none |
| `/p/<token>` | Patient's phone (QR code) | none, the token is the key |
| `/sim` | Simulator of the existing Clinic System | staff |

To scan from a phone on the same network (demo data only, this is plain HTTP):

    python3 server.py --host 0.0.0.0 --base-url http://<your-LAN-IP>:8000

## Time and demo data

- The clock is the computer's own clock. The demo queue is built when the server starts,
  around that time: the schedule began 30 minutes earlier, so some patients are done,
  two are in the room, one has arrived early and the rest are still to come.
- The demo is open at any time of day. For real opening hours use `--open-hours 8-18`
  (Monday to Friday).
- Data is in memory and lost on restart.

## Demo

1. Open `/tv` and `/desk` in two windows. On `/` register a walk-in or an emergency (tick
   "emergency", then choose a severity): the TV and the patient screen update within a second.
   High and critical show ASAP.
2. On `/sim`, check in a patient, open the card and wait 2 minutes (or press Skip 2 min):
   the visit starts. Skip buttons move the demo clock forward; time keeps running.
3. "Fail the next event", then check someone in. The tablet shows an alert; fix it there.

## Reception

- **Staff screen (`/`)**: walk-in form (severity is greyed out until "emergency" is ticked), the queue
  with a severity dropdown in every row (enabled once the patient has checked in), and a live
  preview of the patient screen with a button that resets it to "Welcome to the clinic".
  Raising the severity of a planned patient makes them an emergency; "Normal" puts them back.
- **Move** opens a time picker for today: type HH:MM, or use the clock face (hour first, then minutes).
- **Patient screen (`/desk`)**: black screen showing the last patient registered or checked in
  (walk-in, emergency, or a planned patient arriving): doctor, ticket number, QR code and the
  estimated wait time in yellow. "Admission time: On-time" (green tick) or "Delayed by N minutes"
  (red alert icon) is at the top. It never shows the patient ID. The next registration replaces it
  automatically; staff can also pick "Show to patient" in a row, or reset it.

## Waiting room screen

- Updates at once on every change at the reception desk (live connection), and also
  every 30 seconds. Pages rotate every 17 seconds. Changed rows, page changes, the minutes of the
  clock and "Last updated" fade out and in together; the seconds tick without animation.
- Shows everyone who is present and all planned patients for the next 90 minutes.
- Emergencies are red stripes pinned to every page, patient number "EMERGENCY", sorted by severity.
  A patient already in the room is shown as a normal row.
- "Delayed by N minutes" = estimated time minus the planned slot (or arrival time, if later).
  Under 5 minutes counts as On-time (`DELAY_TOLERANCE`). Walk-ins have no plan, so no label.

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
- An emergency goes before everyone waiting, most severe first, but never interrupts a visit in progress.
- Visit duration ends at card close if there was one, otherwise at the next visit start.
- Auto-closed and reset visits are not used for the median. No history at all: 15 min.
- Added `checkInManually` and `startVisitManually` so staff can fix failed events.
- Doctors and patients are placeholders.

## Not production ready

- No HTTPS, one shared staff password (admin included), no audit log or data retention.
- GDPR: no names are stored, but patient IDs and visit data are still personal data.
- Acceptance test 6 (error of at most 5 min) is not verified: it needs real visit data.
- TV readability from every seat and the 30-second QR test need checking on site.
