"""The family's window: what happened today, and what to remind about.

A single page served from the standard library - no framework, no build step,
no internet. Binds to 127.0.0.1 by default so it never leaves the machine
unless the caregiver deliberately opens it up.
"""
from __future__ import annotations

import html
import json
import urllib.parse
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..config import Settings
from ..storage import KINDS, Store

PAGE = """<!DOCTYPE html><html><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{person} - care companion</title><style>
:root {{ color-scheme: light dark;
  --bg:#f7f7f9; --card:#fff; --ink:#1a1a20; --soft:#6b6b78; --line:#e4e4ea;
  --done:#2e7d4f; --left:#8a6d1f; --missed:#a33; --accent:#2f5aa8; }}
@media (prefers-color-scheme: dark) {{ :root {{
  --bg:#111116; --card:#1a1a22; --ink:#ececf2; --soft:#9a9aa8; --line:#2a2a34;
  --done:#6fd39b; --left:#e0c060; --missed:#f0888c; --accent:#8fb0ee; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:16px/1.55
  -apple-system,'Segoe UI',Roboto,sans-serif; padding:20px; max-width:760px;
  margin:0 auto; }}
h1 {{ font-size:22px; font-weight:600; margin:6px 0 2px; }}
.sub {{ color:var(--soft); margin-bottom:18px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:14px;
  padding:16px 18px; margin-bottom:16px; }}
h2 {{ font-size:15px; text-transform:uppercase; letter-spacing:.08em;
  color:var(--soft); font-weight:600; margin:0 0 12px; }}
.row {{ display:flex; align-items:baseline; gap:12px; padding:7px 0;
  border-bottom:1px solid var(--line); }}
.row:last-child {{ border-bottom:0; }}
.time {{ font-variant-numeric:tabular-nums; color:var(--soft); min-width:52px; }}
.tag {{ font-size:12px; padding:2px 9px; border-radius:99px; border:1px solid currentColor; }}
.done {{ color:var(--done); }} .left {{ color:var(--left); }}
.missed {{ color:var(--missed); }} .waiting {{ color:var(--soft); }}
.grow {{ flex:1; }}
.stats {{ display:flex; gap:22px; flex-wrap:wrap; }}
.stat b {{ display:block; font-size:24px; font-weight:600; }}
.stat span {{ color:var(--soft); font-size:13px; }}
form {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; }}
input,select,button {{ font:inherit; padding:9px 11px; border-radius:9px;
  border:1px solid var(--line); background:var(--bg); color:var(--ink); }}
input[name=title] {{ flex:1; min-width:180px; }}
button {{ background:var(--accent); color:#fff; border:0; cursor:pointer;
  padding:9px 18px; }}
button.del {{ background:none; color:var(--soft); font-size:13px; padding:0; }}
.alert {{ color:var(--missed); }}
.note {{ color:var(--soft); font-size:14px; margin-top:10px; }}
</style></head><body>
<h1>{person}</h1>
<div class="sub">{today}</div>

<div class="card"><h2>today</h2><div class="stats">
  <div class="stat"><b class="done">{done}</b><span>taken</span></div>
  <div class="stat"><b class="left">{declined}</b><span>left for later</span></div>
  <div class="stat"><b class="missed">{missed}</b><span>missed</span></div>
  <div class="stat"><b>{exchanges}</b><span>conversations</span></div>
</div></div>

<div class="card"><h2>reminders today</h2>{events}</div>
{alerts}
<div class="card"><h2>all reminders</h2>{reminders}
  <form method="post" action="/add" style="margin-top:14px">
    <input name="title" placeholder="what to remind" required>
    <input name="at" placeholder="08:00" size="6" required>
    <select name="kind">{kinds}</select>
    <input name="note" placeholder="a helpful detail" size="18">
    <button type="submit">add</button>
  </form>
  <div class="note">Times can be written as 8:00, 08:00 or 7pm.</div>
</div>

<div class="card"><h2>people</h2>{people}
  <form method="post" action="/person" style="margin-top:14px">
    <input name="name" placeholder="name" required>
    <input name="relationship" placeholder="daughter, neighbour..." size="16">
    <input name="note" placeholder="something to mention" size="18">
    <button type="submit">add</button>
  </form>
</div>

<div class="note">This page is on this computer only. Nothing is sent anywhere.</div>
</body></html>"""


def _esc(text: str) -> str:
    return html.escape(str(text or ""))


def _render(store: Store, settings: Settings, day: date) -> str:
    rep = store.day_report(day)
    status_label = {"done": ("done", "taken"), "declined": ("left", "left for later"),
                    "missed": ("missed", "missed"), "pending": ("waiting", "waiting")}
    rows = []
    for e in rep["reminders"]:
        css, label = status_label.get(e["status"], ("waiting", e["status"]))
        rows.append(f'<div class="row"><span class="time">{e["due_at"][11:16]}</span>'
                    f'<span class="grow">{_esc(e["title"])}</span>'
                    f'<span class="tag {css}">{label}</span></div>')
    events = "".join(rows) or '<div class="row">nothing scheduled today</div>'

    alerts = ""
    if rep["alerts"]:
        items = "".join(f'<div class="row"><span class="time">{a["ts"][11:16]}</span>'
                        f'<span class="grow alert">{_esc(a["text"])}</span></div>'
                        for a in rep["alerts"])
        alerts = f'<div class="card"><h2>worth a look</h2>{items}</div>'

    rem_rows = []
    for r in store.list_reminders(active_only=False):
        note = f' &middot; {_esc(r.note)}' if r.note else ""
        rem_rows.append(
            f'<div class="row"><span class="time">{r.at_time}</span>'
            f'<span class="grow">{_esc(r.title)}<span class="tag waiting" '
            f'style="margin-left:8px">{_esc(r.kind)}</span>{note}</span>'
            f'<form method="post" action="/remove">'
            f'<input type="hidden" name="id" value="{r.id}">'
            f'<button class="del" type="submit">remove</button></form></div>')
    reminders = "".join(rem_rows) or '<div class="row">no reminders yet</div>'

    ppl = "".join(
        f'<div class="row"><span class="grow">{_esc(p["name"])}'
        f'{" &middot; " + _esc(p["relationship"]) if p["relationship"] else ""}'
        f'{" &middot; " + _esc(p["note"]) if p["note"] else ""}</span></div>'
        for p in store.list_people()) or '<div class="row">nobody added yet</div>'

    kinds = "".join(f'<option value="{k}">{k}</option>' for k in KINDS)
    return PAGE.format(
        person=_esc(settings.care.person_name), today=day.strftime("%A %d %B %Y"),
        done=rep["counts"]["done"], declined=rep["counts"]["declined"],
        missed=rep["counts"]["missed"], exchanges=rep["exchanges"],
        events=events, alerts=alerts, reminders=reminders, people=ppl, kinds=kinds)


def make_handler(store: Store, settings: Settings):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CareCompanion"

        def log_message(self, *args):       # quiet console
            pass

        def _send(self, body: str, status: int = 200, ctype: str = "text/html"):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _redirect(self, to: str = "/"):
            self.send_response(303)
            self.send_header("Location", to)
            self.end_headers()

        def _trusted(self) -> bool:
            """Other websites open in the same browser must not reach this page.

            On a loopback address only local host names are accepted (stops DNS
            rebinding), and a form post must come from this page itself."""
            host = (self.headers.get("Host") or "").lower()
            if self.server.server_address[0] in ("127.0.0.1", "::1"):
                name = urllib.parse.urlsplit(f"//{host}").hostname
                if name not in ("127.0.0.1", "localhost", "::1"):
                    return False
            origin = self.headers.get("Origin")
            if self.command == "POST" and origin is not None:
                return urllib.parse.urlsplit(origin).netloc.lower() == host
            return True

        def do_GET(self):
            if not self._trusted():
                self._send("forbidden", 403, "text/plain")
                return
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            if parsed.path == "/":
                day = date.today()
                if "date" in query:
                    try:
                        day = date.fromisoformat(query["date"][0])
                    except ValueError:
                        pass
                store.materialise_day(day)
                self._send(_render(store, settings, day))
            elif parsed.path == "/api/today":
                self._send(json.dumps(store.day_report(date.today()), indent=1),
                           ctype="application/json")
            elif parsed.path == "/health":
                self._send(json.dumps({"ok": True}), ctype="application/json")
            else:
                self._send("not found", 404, "text/plain")

        def do_POST(self):
            if not self._trusted():
                self._send("forbidden", 403, "text/plain")
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8") if length else ""
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
            if self.path == "/add" and form.get("title"):
                store.add_reminder(form["title"], form.get("at", "09:00"),
                                   form.get("kind", "other"), "daily",
                                   form.get("note", ""))
            elif self.path == "/remove":
                try:
                    store.delete_reminder(int(form.get("id", "0")))
                except ValueError:
                    pass
            elif self.path == "/person" and form.get("name"):
                store.add_person(form["name"], form.get("relationship", ""),
                                 form.get("note", ""))
            self._redirect()

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8770, settings: Settings | None = None,
          store: Store | None = None, serve_forever: bool = True):
    settings = settings or Settings.load()
    store = store or Store(settings.db_path)
    httpd = ThreadingHTTPServer((host, port), make_handler(store, settings))
    if serve_forever:
        print(f"Care dashboard for {settings.care.person_name}: "
              f"http://{host}:{port}   (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            httpd.server_close()
    return httpd
