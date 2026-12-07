# Clinic Wait Time

**Every patient knows how long the wait will be, and nobody on the staff has to do extra work to make that true.**

[Polski](../clinic-wait_pl/README.md) | English

This is a working prototype of a wait-time system for a medical clinic. It shows patients an honest, constantly updated estimate of when they will see the doctor: on the waiting room TV, on a tablet at the reception desk, and on their own phone. It learns from what the clinic staff already do in their normal software, so reception and doctors do not get new chores.

You do not need to be technical to read this page. It explains the goal, what each person in the clinic sees, and walks through everyday situations with screenshots. If you want to try it, there is a short guide further down.

![How the pieces fit together](docs/images/overview.png)

## Contents

1. [The problem](#the-problem)
2. [The idea](#the-idea)
3. [What each person gets](#what-each-person-gets)
4. [How the estimate is made](#how-the-estimate-is-made)
5. [What each person sees](#what-each-person-sees)
6. [Everyday scenarios](#everyday-scenarios)
7. [Privacy](#privacy)
8. [The rules at a glance](#the-rules-at-a-glance)
9. [What this is, and what it is not yet](#what-this-is-and-what-it-is-not-yet)
10. [Try it yourself](#try-it-yourself)
11. [Development history](#development-history)

## The problem

Waiting is hard enough. Waiting without knowing for how long is worse. In a typical clinic:

- patients ask the reception again and again, "how much longer?", and nobody can answer with confidence;
- when a doctor runs late, the delay builds up all day and only the people in the waiting room feel it;
- when an emergency arrives, everyone else silently waits longer and does not understand why;
- not every patient has a smartphone, so an app alone would leave some people out.

## The idea

Show the truth, in plain view, all day.

- **A TV in the waiting room** lists every patient by ticket number with a status ("On-time", "Delayed by 10 minutes", "Emergency") and an estimated time to be seen.
- **A tablet at the reception desk** shows the patient who has just arrived their own number, doctor, wait time and a QR code.
- **The QR code** lets patients check their wait on their own phone at any moment, even from the café next door. No app, no account, no login.
- **The reception screen** gives staff the whole queue and the controls to fix anything.

The estimates need no extra clicks from the staff. The system listens to events the clinic software already produces: a patient is checked in, a doctor opens the patient's card, a doctor closes it. From these it works out how long visits really take and keeps every estimate current.

## What each person gets

| Who | What they get | What they have to do |
| --- | --- | --- |
| **Patient in the waiting room** | An honest wait time on the TV and the tablet, an explanation when there is a delay, and a QR code for their phone | Look at the screen. Scan the QR code if they want to leave and come back |
| **Patient without a smartphone** | The same information on the TV, by ticket number | Remember their number |
| **Reception staff** | The whole queue on one screen, a live preview of exactly what patients see on the tablet, and one-click fixes (check in, move to another time, change priority, remove) | Register patients who come without an appointment. Nothing else is new |
| **Doctors** | Nothing new on their screens. Fewer interruptions of the "when will I be called?" kind should follow | Nothing. They keep opening and closing patient cards as always |
| **Clinic manager** | A calmer waiting room, honest delay information, and a daily counter of unplanned admissions on the TV | Nothing |
| **IT** | A small system with no external services, readable code and tests (see the [technical notes](docs/TECHNICAL.md)) | Connect it to the real clinic software, which this prototype imitates |

## How the estimate is made

In plain words, in four steps:

1. **The system notices what happens.** Check-in at the desk, a doctor opening a patient's card, closing it. These come from the clinic's normal software.
2. **It remembers how long visits take.** For every doctor and every type of visit (for example "consultation" or "follow-up") it keeps the typical length, using the median of past visits. Short glances at a card, under 2 minutes, do not count as a visit.
3. **It calculates each patient's turn.** The estimate is the rest of the visit in progress, plus the typical lengths of the patients ahead. A patient with an appointment is never called before their appointment time, so free time absorbs small delays.
4. **It shows the result everywhere at once.** Screens change within a second of anything happening at the reception desk, and refresh every 30 seconds anyway.

A delay is only announced when it is meaningful: less than 5 minutes still counts as "On-time".

## What each person sees

### Waiting room TV

The TV lists everyone who is present plus everyone with an appointment in the next 90 minutes. It pages through the list every 17 seconds. It shows ticket numbers only, never names.

![Waiting room TV, normal day](docs/images/tv-overview.png)

Next to the title: how many patients came without an appointment today. At the bottom left: when the screen last updated. At the bottom right: the page number. A thin yellow strip along the bottom edge drains smoothly from right to left while the current page is on screen, so everyone can see when the next page is coming.

### Tablet at the reception desk

Shows only the patient who has just been registered or checked in. The QR code takes 70% of the width so it scans easily from a phone. When nobody is being served, the tablet shows a welcome message so one patient never sees another patient's details.

| Welcome screen | A patient with an appointment |
| --- | --- |
| ![Welcome screen](docs/images/tablet-welcome.png) | ![Patient with an appointment](docs/images/tablet-planned.png) |

### The patient's phone

Opened by scanning the QR code. It shows only that patient's visit, and keeps updating. No account is needed.

<img src="docs/images/phone.png" alt="Patient's phone page" width="260">

### Reception screen

The whole queue for every doctor. Next to the queue, a live preview of the patient tablet inside a tablet frame, so staff always know what patients can see. Each row has buttons to check a patient in, start the visit, move it to another time, remove it, or show it on the tablet, and a priority dropdown.

![Reception screen](docs/images/staff-screen.png)

Moving a patient to another time uses a clock face like a phone's: first the hour, then the minutes. Typing the time works too.

<img src="docs/images/time-picker.png" alt="Time picker" width="260">

## Everyday scenarios

### 1. A patient with an appointment arrives

The patient checks in as usual. The tablet immediately shows their doctor, patient number, estimated wait and the QR code, with a green "On-time" or a red "Delayed by N minutes" at the top. They scan the code and sit down, or step outside, and follow the wait on their phone.

![Tablet after check-in](docs/images/tablet-planned.png)

### 2. A patient arrives without an appointment

Reception picks the doctor and the type of visit and presses one button. The system gives the patient the next number in line and puts them into the doctor's reserve time, the last 10 minutes of each hour that are kept free for exactly this. The TV and the tablet update straight away, and the counter next to the TV title, "(N unplanned today)", goes up by one.

![Tablet for a patient without an appointment](docs/images/tablet-walkin.png)

### 3. An emergency

Reception ticks "emergency" and chooses a priority: low, medium, high or critical. The patient gets a number starting with **E** and appears on the TV in a red row.

- **High and critical** patients are marked **ASAP**. They go to the very top, in front of everyone waiting, and stay on the first page of the TV. "ASAP" and the priority text pulse slowly so nobody overlooks them. They never interrupt a visit already in progress.
- **Low and medium** emergencies are also red, but wait their turn in order of arrival.

Everyone else sees at once why their time moved, because their estimate and a "Delayed by" note update on the TV.

![TV with emergencies](docs/images/tv-emergency.png)

![Tablet for a critical emergency](docs/images/tablet-emergency.png)

### 4. The doctor runs late

Nobody has to announce anything. When a visit runs longer than usual, the estimates of everyone behind it move, and the TV shows "Delayed by N minutes" in red next to the time. When the doctor catches up, the notes return to a green "On-time". The delay is measured from the planned appointment time, or from the patient's arrival if they came late, so patients are never blamed for the clinic's delay or the other way around.

### 5. A patient steps out

The QR code is the answer. The patient scans it once and keeps the page on their phone. It shows the estimated time and how many minutes remain, and tells them when it is their turn. Patients who have no phone simply watch the TV for their number.

### 6. A patient does not come, or comes late

A patient who has not arrived is shown by reception as "expected", and does not delay anyone else. If they have not arrived 90 minutes after the appointment time, they drop out of the queue. If they arrive late, they are placed in the queue from their arrival, and reception can also move them to a new time.

### 7. Reception fixes something

Staff can change the priority of any waiting patient from a dropdown in the queue. Raising a patient with an appointment to an emergency gives them an E number and moves them up; choosing "None" puts them back where they were. A stuck visit can be reset by an administrator button without touching the other patients. If the connection to the clinic software fails three times in a row, the reception screen shows an alert and staff can check the patient in or start the visit by hand.

### 8. Trying everything without a real clinic

The prototype includes a simulator page that imitates the clinic software: check patients in, open and close cards, and skip the clock forward. It lets you try everything on this page without a real clinic system.

![Simulator](docs/images/simulator.png)

## Privacy

- The TV shows ticket numbers only. No names, no diagnoses.
- The tablet never shows a patient ID or a name, and returns to a welcome message when staff reset it, or shows the next patient automatically.
- The phone page is opened with a long random link inside the QR code. Only someone holding the code can open it, and it shows only that one visit.
- The system stores patient IDs and visit times, no names and no medical data. Patient IDs and visit data can still be personal data under GDPR, so a real deployment needs a proper data protection review. This prototype has no audit log and no retention rules yet.

## The rules at a glance

| Rule | Value |
| --- | --- |
| Reserve time for the doctor | The last 10 minutes of every hour, :50 to :59, cannot be booked. People without an appointment wait there |
| A delay counts as "On-time" | Up to 5 minutes |
| Patients with an appointment shown on the TV | Those due within the next 90 minutes, plus everyone present |
| A patient who does not come | Removed from the queue 90 minutes after the appointment time |
| A visit starts | When the doctor has had the patient's card open for 2 minutes |
| A forgotten visit ends | 90 minutes after it started, and it is not used to learn visit lengths |
| Typical visit length | Median of the doctor's past visits of that type. With no history yet: 15 minutes |
| Screens refresh | Within a second of a change, and every 30 seconds regardless |
| TV pages | Change every 17 seconds. The yellow strip at the bottom shows how much time is left on the current page |
| Unplanned admissions counter | Patients registered today without an appointment, including emergencies. Entries that are removed are not counted |

## What this is, and what it is not yet

This is a **prototype**: it shows the whole idea working, with demo data that is built around the current time of your computer. It is a good basis for a conversation with a clinic and for a real project, but it is not a finished product.

- The clinic software is imitated by a simulator, and the connection to a real one has to be built.
- Data is kept in memory and is lost when the server restarts.
- No encrypted connection, one shared staff password, no audit log, no data retention rules.
- The accuracy goal (estimates within 5 minutes) cannot be checked without real visit data from a real clinic.
- The readability of the TV from every seat, and how quickly patients can scan the QR code, need testing on site.

## Development history

The author provides a separate record of how this project was refined: the problem brief, the delegation plan, the acceptance tests, the design notes and the earlier prototype iterations with their refinement notes. See [Development history](../README.md#development-history) in the top-level README. It is not needed to run or understand the project.

## Try it yourself

You need a computer with Python 3.10 or newer. Then, in a terminal, in this folder:

    pip install -r requirements.txt
    CLINIC_STAFF_PASSWORD=demo python3 server.py

On Windows PowerShell, set the password first with `$env:CLINIC_STAFF_PASSWORD="demo"`, then run `python server.py`.

Open these addresses in a browser (user name `staff`, password `demo`, except for the TV):

| Address | What it is |
| --- | --- |
| http://127.0.0.1:8000/ | Reception screen for staff |
| http://127.0.0.1:8000/tablet | The patient tablet, shown in a tablet frame |
| http://127.0.0.1:8000/tv | Waiting room TV (no login) |
| http://127.0.0.1:8000/sim | Simulator of the clinic software |

A good first five minutes:

1. Put the TV and the tablet page side by side. On the reception screen, add a patient without an appointment, then an emergency with the priority "critical". Watch both screens react.
2. On the simulator page, check a patient in. The tablet shows them. Press "Skip 5 min" a few times and watch the estimates move.
3. On the reception screen, press "Move" on a patient to try the clock face.

To use the Polish version, use the folder `clinic-wait_pl`, or start this one with `python3 server.py --lang pl`.

The technical details (components, rules, how to run the tests, how text is translated) are in [docs/TECHNICAL.md](docs/TECHNICAL.md).
