"""HTTP server for the prototype.  Run: python3 server.py  (see README.md)"""
import argparse
import base64
import hmac
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from pathlib import Path

from reportlab.graphics.barcode import qrencoder

from clinicwait import messages
from clinicwait.app import App, DOCTORS, VISIT_TYPES

STATIC = Path(__file__).parent / "static"
PUBLIC_FILES = {"/tv": "tv.html", "/app.css": "app.css", "/common.js": "common.js"}
STAFF_FILES = {"/": "staff.html", "/tablet": "tablet.html", "/desk": "desk.html", "/sim": "sim.html"}
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}


def qr_svg(text):
    qr = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    qr.addData(text)
    qr.make()
    n, quiet = qr.getModuleCount(), 4
    path = "".join(f"M{c + quiet} {r + quiet}h1v1h-1z"
                   for r in range(n) for c in range(n) if qr.isDark(r, c))
    size = n + 2 * quiet
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges">'
            f'<rect width="{size}" height="{size}" fill="#fff"/><path d="{path}" fill="#000"/></svg>')


def parse_time(text):
    hour, minute = text.split(":")  # a malformed value becomes a 400
    return int(hour), int(minute)


def parse_hours(text):
    if text == "always":
        return None
    start, end = (int(part) for part in text.split("-"))
    return (start, end)


def make_handler(app, password):
    expected = "Basic " + base64.b64encode(f"staff:{password}".encode()).decode()
    q = app.queue
    t, texts = q.t, messages.catalogue(app.lang)
    script_texts = {k: v for k, v in texts.items() if not k.startswith("err_")}
    i18n_js = f"const LANG = {json.dumps(app.lang)};\nconst T = {json.dumps(script_texts, ensure_ascii=False)};\n"

    def page(name):
        """A static file; in HTML pages {{key}} becomes the text in the chosen language."""
        raw = (STATIC / name).read_bytes()
        if not name.endswith(".html"):
            return raw
        values = {**texts, "lang": app.lang}
        return re.sub(r"\{\{(\w[\w -]*)\}\}", lambda m: escape(values[m.group(1)]), raw.decode()).encode()

    def staff_state():
        data = q.getQueue()
        data.update(alerts=app.collector.alerts, doctors=DOCTORS, types=VISIT_TYPES)
        return data

    def skip_ahead(b):
        app.clock.advance(int(b["minutes"]))
        q.notify()  # times changed without any database change

    actions = {
        "addWalkIn": lambda b: q.addWalkIn(b["doctor"], b["type"], bool(b.get("emergency")), b.get("severity")),
        "checkInManually": lambda b: q.checkInManually(b["token"]),
        "startVisitManually": lambda b: q.startVisitManually(b["token"]),
        "removePatient": lambda b: q.removePatient(b["token"]),
        "reschedule": lambda b: q.rescheduleToday(b["token"], *parse_time(b["time"])),
        "setSeverity": lambda b: q.setSeverity(b["token"], b.get("severity")),
        "showOnDesk": lambda b: q.showOnDesk(b["token"]),
        "resetDesk": lambda b: q.resetDesk(),
        "resetQueue": lambda b: q.resetQueue(b["doctor"]),
        "dismissAlerts": lambda b: app.collector.alerts.clear(),
        # Simulator: stands in for what staff already do in the Clinic System.
        "sim/checkIn": lambda b: app.clinic.checkInPatient(b["patient"]),
        "sim/openCard": lambda b: app.clinic.openCard(b["patient"], b["doctor"]),
        "sim/closeCard": lambda b: app.clinic.closeCard(b["patient"], b["doctor"]),
        "sim/advance": skip_ahead,
        "sim/failDeliveries": lambda b: setattr(app.collector, "fail_next", 3),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # URLs contain patient tokens: do not log them

        def _send(self, status, body, content_type="application/json", extra=None):
            if not isinstance(body, (bytes, str)):
                body = json.dumps(body)
            body = body.encode() if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _file(self, name):
            self._send(200, page(name), TYPES[Path(name).suffix])

        def _staff(self):
            if hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected.encode()):
                return True
            self._send(401, {"error": t("err_staff_login")},
                       extra={"WWW-Authenticate": 'Basic realm="clinic staff"'})
            return False

        def _stream(self):
            """Live connection for the TV: says "changed" whenever the queue changes."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            last = q.version
            try:
                self.wfile.write(b": connected\n\n")
                while True:
                    with q.changed:
                        changed = q.changed.wait_for(lambda: q.version != last, timeout=15)
                        last = q.version
                    self.wfile.write(b"data: changed\n\n" if changed else b": keepalive\n\n")
            except OSError:
                pass  # the TV went away

        def do_GET(self):
            path, _, query = self.path.partition("?")
            try:
                if path == "/api/board/events":
                    return self._stream()
                if path == "/i18n.js":
                    return self._send(200, i18n_js, "text/javascript")
                if path in PUBLIC_FILES:
                    return self._file(PUBLIC_FILES[path])
                if path.startswith("/p/"):
                    return self._file("patient.html")
                if path == "/api/board":
                    return self._send(200, q.getPublicBoard())
                if path.startswith("/api/wait/"):
                    return self._send(200, q.getWaitTime(path.rsplit("/", 1)[1]))
                if not self._staff():
                    return
                if path in STAFF_FILES:
                    return self._file(STAFF_FILES[path])
                if path == "/api/staff/queue":
                    return self._send(200, staff_state())
                if path == "/api/desk":
                    return self._send(200, q.getDesk())
                if path == "/api/desk/qr" and q.desk_token:
                    return self._send(200, qr_svg(f"{q.base_url}/p/{q.desk_token}"), "image/svg+xml")
                self._send(404, {"error": t("err_not_found")})
            except LookupError:
                self._send(404, {"error": t("err_not_found")})

        def do_POST(self):
            if not self._staff():
                return
            # JSON only: blocks cross-site form posts that would reuse the staff login.
            if self.headers.get("Content-Type") != "application/json":
                return self._send(415, {"error": t("err_json")})
            action = actions.get(self.path.removeprefix("/api/staff/"))
            if not action:
                return self._send(404, {"error": t("err_not_found")})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                self._send(200, {"result": action(body)})
            except (ValueError, KeyError, LookupError, AttributeError, TypeError) as error:
                self._send(400, {"error": str(error)})

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--base-url", help="adres zapisany w kodach QR")
    parser.add_argument("--lang", choices=sorted(messages.CATALOGUE), default=messages.DEFAULT_LANG,
                        help="język wszystkich ekranów")
    parser.add_argument("--open-hours", type=parse_hours, default="always",
                        help='godziny otwarcia od poniedziałku do piątku, np. 8-18; domyślnie "always", żeby demo działało o każdej porze')
    args = parser.parse_args()
    password = os.environ.get("CLINIC_STAFF_PASSWORD") or secrets.token_urlsafe(6)
    base_url = args.base_url or f"http://127.0.0.1:{args.port}"
    app = App(base_url=base_url, open_hours=args.open_hours, lang=args.lang).seed_live()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(app, password))
    print(f"Recepcja (personel)  {base_url}/      (użytkownik: staff, hasło: {password})")
    print(f"Symulator             {base_url}/sim")
    print(f"Telewizor w poczekalni {base_url}/tv")
    print(f"Tablet pacjenta       {base_url}/tablet   (podgląd; na urządzeniu otwórz /desk)")
    print("Strona pacjenta       zeskanuj lub otwórz kod QR z tabletu")
    print("Kolejka demo powstaje wokół aktualnej godziny tego komputera.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
