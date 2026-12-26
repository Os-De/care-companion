"""Everything the companion remembers, in one small SQLite file.

Local-first by design: nothing leaves the machine unless the caregiver turns
on an API brain. The file lives in data/care.db and is safe to back up by
copying it.

Tables
  reminders          the recurring things: medicines, meals, appointments
  reminder_events    one row per occurrence, so we know what was actually done
  people             family, friends, carers - names, faces, relationships
  journal            a plain diary of the day for the caregiver to read
  facts              small things learned about the person, for warm recall
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS reminders (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT    NOT NULL,
    kind         TEXT    NOT NULL DEFAULT 'other',
    at_time      TEXT    NOT NULL,               -- 'HH:MM' local
    days         TEXT    NOT NULL DEFAULT 'daily', -- 'daily' | 'mon,wed,fri'
    note         TEXT    DEFAULT '',
    active       INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS reminder_events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    reminder_id  INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
    due_at       TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'pending', -- pending|done|declined|missed
    offered      INTEGER NOT NULL DEFAULT 0,
    last_offered TEXT,
    responded_at TEXT,
    note         TEXT    DEFAULT '',
    UNIQUE(reminder_id, due_at)
);
CREATE INDEX IF NOT EXISTS idx_events_due ON reminder_events(due_at, status);
CREATE TABLE IF NOT EXISTS people (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE,
    relationship TEXT    DEFAULT '',
    note         TEXT    DEFAULT '',
    phone        TEXT    DEFAULT '',
    photo_path   TEXT    DEFAULT '',
    times_seen   INTEGER NOT NULL DEFAULT 0,
    last_seen    TEXT,
    created_at   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS journal (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT    NOT NULL,
    kind         TEXT    NOT NULL,   -- said|heard|reminder|mood|alert|note
    speaker      TEXT    DEFAULT '',
    text         TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_journal_ts ON journal(ts);
CREATE TABLE IF NOT EXISTS facts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    topic        TEXT    NOT NULL,
    text         TEXT    NOT NULL,
    source       TEXT    DEFAULT 'conversation',
    ts           TEXT    NOT NULL,
    recalled_count INTEGER NOT NULL DEFAULT 0,   -- memory lane bookkeeping
    last_recalled  TEXT,
    UNIQUE(topic, text)
);
"""

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
KINDS = ("medication", "meal", "drink", "appointment", "activity", "rest", "other")

# Real people do not answer "medication" - they answer "pill", "my tablet",
# "meal and rest". Every answer is welcome; nothing is silently thrown away.
KIND_ALIASES = {
    "medication": ("medicine", "medicines", "meds", "med", "pill", "pills",
                   "tablet", "tablets", "capsule", "injection", "insulin",
                   "drops", "inhaler", "prescription"),
    "meal": ("food", "breakfast", "lunch", "dinner", "supper", "eat",
             "eating", "snack", "toast", "porridge", "sandwich"),
    "drink": ("water", "tea", "coffee", "juice", "milk", "drinking",
              "hydrate", "hydration", "cuppa", "squash"),
    "appointment": ("appt", "doctor", "doctors", "dentist", "hospital",
                    "clinic", "visit", "visitor", "meeting", "hairdresser",
                    "chiropodist", "physio"),
    "activity": ("walk", "walking", "exercise", "exercises", "garden",
                 "gardening", "puzzle", "puzzles", "music", "singing",
                 "outing", "stroll", "chair exercises"),
    "rest": ("sleep", "nap", "bed", "bedtime", "lie down", "sit down",
             "relax", "quiet time"),
}


def _mentions(word: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


def normalise_kind(value: str) -> str:
    """Forgiving: "pill" means medication, "lunch" means meal, and a phrase
    like "meal and rest" settles on one of the kinds it mentions instead of
    being quietly filed as "other"."""
    low = (value or "").strip().lower()
    if not low:
        return "other"
    if low in KINDS:
        return low
    for kind in KINDS:
        if _mentions(kind, low):
            return kind
    for kind, aliases in KIND_ALIASES.items():
        for alias in aliases:
            if _mentions(alias, low):
                return kind
    return "other"


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


@dataclass
class Reminder:
    id: int
    title: str
    kind: str
    at_time: str
    days: str
    note: str
    active: bool

    def happens_on(self, day: date) -> bool:
        if self.days.strip().lower() in ("daily", "", "everyday", "every day"):
            return True
        wanted = {d.strip().lower()[:3] for d in self.days.split(",") if d.strip()}
        return WEEKDAYS[day.weekday()] in wanted

    def due_datetime(self, day: date) -> datetime | None:
        try:
            hh, mm = (int(x) for x in self.at_time.split(":")[:2])
        except (ValueError, IndexError):
            return None
        return datetime.combine(day, datetime.min.time()).replace(hour=hh, minute=mm)


@dataclass
class DueEvent:
    event_id: int
    reminder_id: int
    title: str
    kind: str
    note: str
    due_at: datetime
    offered: int
    last_offered: datetime | None


class Store:
    """A tiny, thread-safe wrapper. One Store per process is plenty."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        with self._lock:
            self.db.executescript(SCHEMA)
            self._migrate()
            self.db.commit()

    def _migrate(self) -> None:
        """Older databases quietly gain any columns added since - a family
        upgrading must never lose the memories already collected."""
        for column, spec in (("recalled_count", "INTEGER NOT NULL DEFAULT 0"),
                             ("last_recalled", "TEXT")):
            try:
                self.db.execute(f"ALTER TABLE facts ADD COLUMN {column} {spec}")
            except sqlite3.OperationalError:
                pass                       # already there

    def close(self) -> None:
        with self._lock:
            self.db.close()

    # ---------------------------------------------------------------- reminders
    def add_reminder(self, title: str, at_time: str, kind: str = "other",
                     days: str = "daily", note: str = "") -> int:
        kind = normalise_kind(kind)
        at_time = normalise_time(at_time)
        with self._lock:
            cur = self.db.execute(
                "INSERT INTO reminders(title, kind, at_time, days, note, created_at)"
                " VALUES (?,?,?,?,?,?)",
                (title.strip(), kind, at_time, days.strip().lower(), note.strip(), _now()))
            self.db.commit()
            return int(cur.lastrowid)

    def list_reminders(self, active_only: bool = True) -> list[Reminder]:
        q = "SELECT * FROM reminders"
        if active_only:
            q += " WHERE active=1"
        q += " ORDER BY at_time"
        with self._lock:
            rows = self.db.execute(q).fetchall()
        return [Reminder(r["id"], r["title"], r["kind"], r["at_time"], r["days"],
                         r["note"], bool(r["active"])) for r in rows]

    def set_reminder_active(self, reminder_id: int, active: bool) -> None:
        with self._lock:
            self.db.execute("UPDATE reminders SET active=? WHERE id=?",
                            (1 if active else 0, reminder_id))
            self.db.commit()

    def delete_reminder(self, reminder_id: int) -> None:
        with self._lock:
            self.db.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
            self.db.commit()

    # ------------------------------------------------------------------- events
    def materialise_day(self, day: date | None = None) -> int:
        """Create today's occurrences. Safe to call repeatedly."""
        day = day or date.today()
        made = 0
        for rem in self.list_reminders():
            if not rem.happens_on(day):
                continue
            due = rem.due_datetime(day)
            if due is None:
                continue
            with self._lock:
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO reminder_events(reminder_id, due_at)"
                    " VALUES (?,?)", (rem.id, due.replace(microsecond=0).isoformat(sep=" ")))
                self.db.commit()
                made += cur.rowcount
        return made

    def due_now(self, now: datetime | None = None, grace_minutes: int = 90,
                repeat_minutes: int = 10, max_offers: int = 3) -> list[DueEvent]:
        """Occurrences that should be offered right now.

        Gentle by design: a reminder is offered again only after
        repeat_minutes, at most max_offers times, and then quietly left alone
        rather than nagging.
        """
        now = now or datetime.now()
        window_start = (now - timedelta(minutes=grace_minutes)).isoformat(sep=" ")
        with self._lock:
            rows = self.db.execute(
                "SELECT e.id, e.reminder_id, e.due_at, e.offered, e.last_offered,"
                "       r.title, r.kind, r.note"
                "  FROM reminder_events e JOIN reminders r ON r.id = e.reminder_id"
                " WHERE e.status='pending' AND r.active=1"
                "   AND e.due_at <= ? AND e.due_at >= ?"
                " ORDER BY e.due_at",
                (now.isoformat(sep=" "), window_start)).fetchall()
        out: list[DueEvent] = []
        for r in rows:
            if r["offered"] >= max_offers:
                continue
            last = _parse(r["last_offered"])
            if last and (now - last) < timedelta(minutes=repeat_minutes):
                continue
            out.append(DueEvent(r["id"], r["reminder_id"], r["title"], r["kind"],
                                r["note"], _parse(r["due_at"]) or now,
                                int(r["offered"]), last))
        return out

    def mark_offered(self, event_id: int, now: datetime | None = None) -> None:
        """Record that we just mentioned it. `now` is injectable so the gentle
        repeat logic can be tested (and so a caller can replay a schedule)."""
        stamp = (now or datetime.now()).replace(microsecond=0).isoformat(sep=" ")
        with self._lock:
            self.db.execute(
                "UPDATE reminder_events SET offered = offered + 1, last_offered=?"
                " WHERE id=?", (stamp, event_id))
            self.db.commit()

    def resolve_event(self, event_id: int, status: str, note: str = "",
                      now: datetime | None = None) -> None:
        if status not in ("done", "declined", "missed", "pending"):
            status = "done"
        stamp = (now or datetime.now()).replace(microsecond=0).isoformat(sep=" ")
        with self._lock:
            self.db.execute(
                "UPDATE reminder_events SET status=?, responded_at=?, note=?"
                " WHERE id=?", (status, stamp, note, event_id))
            self.db.commit()

    def expire_old(self, now: datetime | None = None, after_minutes: int = 120) -> int:
        """Quietly mark long-past pending things as missed (for the log only)."""
        now = now or datetime.now()
        cutoff = (now - timedelta(minutes=after_minutes)).isoformat(sep=" ")
        with self._lock:
            cur = self.db.execute(
                "UPDATE reminder_events SET status='missed' "
                " WHERE status='pending' AND due_at < ?", (cutoff,))
            self.db.commit()
            return cur.rowcount

    # ------------------------------------------------------------------- people
    def add_person(self, name: str, relationship: str = "", note: str = "",
                   phone: str = "", photo_path: str = "") -> int:
        with self._lock:
            self.db.execute(
                "INSERT INTO people(name, relationship, note, phone, photo_path, created_at)"
                " VALUES (?,?,?,?,?,?)"
                " ON CONFLICT(name) DO UPDATE SET"
                "   relationship=COALESCE(NULLIF(excluded.relationship,''), relationship),"
                "   note=COALESCE(NULLIF(excluded.note,''), note),"
                "   phone=COALESCE(NULLIF(excluded.phone,''), phone),"
                "   photo_path=COALESCE(NULLIF(excluded.photo_path,''), photo_path)",
                (name.strip(), relationship.strip(), note.strip(), phone.strip(),
                 photo_path, _now()))
            self.db.commit()
            row = self.db.execute("SELECT id FROM people WHERE name=?",
                                  (name.strip(),)).fetchone()
            return int(row["id"]) if row else -1

    def list_people(self) -> list[dict]:
        with self._lock:
            rows = self.db.execute("SELECT * FROM people ORDER BY name").fetchall()
        return [dict(r) for r in rows]

    def saw_person(self, name: str) -> None:
        with self._lock:
            self.db.execute(
                "UPDATE people SET times_seen = times_seen + 1, last_seen=? WHERE name=?",
                (_now(), name.strip()))
            self.db.commit()

    def people_summary(self) -> str:
        bits = []
        for p in self.list_people():
            piece = p["name"]
            if p["relationship"]:
                piece += f" ({p['relationship']})"
            if p["note"]:
                piece += f" - {p['note']}"
            bits.append(piece)
        return "; ".join(bits)

    # ------------------------------------------------------------------ journal
    def log(self, kind: str, text: str, speaker: str = "",
            now: datetime | None = None) -> None:
        stamp = (now or datetime.now()).replace(microsecond=0).isoformat(sep=" ")
        with self._lock:
            self.db.execute(
                "INSERT INTO journal(ts, kind, speaker, text) VALUES (?,?,?,?)",
                (stamp, kind, speaker, text.strip()))
            self.db.commit()

    def journal_for(self, day: date | None = None, kinds: Sequence[str] | None = None
                    ) -> list[dict]:
        day = day or date.today()
        lo = datetime.combine(day, datetime.min.time()).isoformat(sep=" ")
        hi = datetime.combine(day, datetime.max.time()).isoformat(sep=" ")
        q = "SELECT * FROM journal WHERE ts BETWEEN ? AND ?"
        params: list = [lo, hi]
        if kinds:
            q += f" AND kind IN ({','.join('?' * len(kinds))})"
            params += list(kinds)
        q += " ORDER BY ts"
        with self._lock:
            rows = self.db.execute(q, params).fetchall()
        return [dict(r) for r in rows]

    # -------------------------------------------------------------------- facts
    def remember_fact(self, topic: str, text: str, source: str = "conversation") -> None:
        with self._lock:
            self.db.execute(
                "INSERT OR IGNORE INTO facts(topic, text, source, ts) VALUES (?,?,?,?)",
                (topic.strip().lower(), text.strip(), source, _now()))
            self.db.commit()

    def next_memory(self) -> dict | None:
        """The stored moment least recently brought up - never the same one
        twice in a row, so the memory lane wanders rather than loops."""
        with self._lock:
            row = self.db.execute(
                "SELECT id, topic, text FROM facts WHERE topic != 'dislikes' "
                "ORDER BY last_recalled IS NOT NULL, last_recalled, ts "
                "LIMIT 1").fetchone()
        return dict(row) if row else None

    def mark_recalled(self, fact_id: int, now: datetime | None = None) -> None:
        with self._lock:
            self.db.execute(
                "UPDATE facts SET recalled_count = recalled_count + 1, "
                "last_recalled = ? WHERE id = ?",
                ((now or datetime.now()).replace(microsecond=0)
                 .isoformat(sep=" "), fact_id))
            self.db.commit()

    def noticed_recently(self, now: datetime | None = None,
                         within_hours: int = 48) -> dict | None:
        """The newest thing learned in the last couple of days - what the
        companion "noticed last time", for the morning hello."""
        now = now or datetime.now()
        cutoff = (now - timedelta(hours=within_hours)).isoformat(sep=" ")
        with self._lock:
            row = self.db.execute(
                "SELECT id, topic, text FROM facts WHERE ts >= ? "
                "ORDER BY ts DESC LIMIT 1", (cutoff,)).fetchone()
        return dict(row) if row else None

    def facts_summary(self, limit: int = 25) -> str:
        with self._lock:
            rows = self.db.execute(
                "SELECT topic, text FROM facts ORDER BY id DESC LIMIT ?",
                (limit,)).fetchall()
        return "; ".join(f"{r['topic']}: {r['text']}" for r in rows)

    # ------------------------------------------------------------------ reports
    def day_report(self, day: date | None = None) -> dict:
        """What a caregiver wants to see: what was taken, what was missed."""
        day = day or date.today()
        lo = datetime.combine(day, datetime.min.time()).isoformat(sep=" ")
        hi = datetime.combine(day, datetime.max.time()).isoformat(sep=" ")
        with self._lock:
            events = self.db.execute(
                "SELECT e.*, r.title, r.kind FROM reminder_events e"
                " JOIN reminders r ON r.id=e.reminder_id"
                " WHERE e.due_at BETWEEN ? AND ? ORDER BY e.due_at",
                (lo, hi)).fetchall()
            talk = self.db.execute(
                "SELECT COUNT(*) c FROM journal WHERE ts BETWEEN ? AND ?"
                " AND kind IN ('said','heard')", (lo, hi)).fetchone()["c"]
            alerts = self.db.execute(
                "SELECT text, ts FROM journal WHERE ts BETWEEN ? AND ? AND kind='alert'"
                " ORDER BY ts", (lo, hi)).fetchall()
        rows = [dict(e) for e in events]
        counted = {s: sum(1 for e in rows if e["status"] == s)
                   for s in ("done", "declined", "missed", "pending")}
        return {
            "date": day.isoformat(),
            "reminders": rows,
            "counts": counted,
            "exchanges": int(talk),
            "alerts": [dict(a) for a in alerts],
        }

    def export_json(self, path: Path | str) -> Path:
        """One file with everything - for backups or moving to a new machine."""
        path = Path(path)
        with self._lock:
            data = {
                "exported_at": _now(),
                "reminders": [dict(r) for r in
                              self.db.execute("SELECT * FROM reminders").fetchall()],
                "reminder_events": [dict(r) for r in
                                    self.db.execute("SELECT * FROM reminder_events").fetchall()],
                "people": [dict(r) for r in
                           self.db.execute("SELECT * FROM people").fetchall()],
                "facts": [dict(r) for r in
                          self.db.execute("SELECT * FROM facts").fetchall()],
                "journal": [dict(r) for r in
                            self.db.execute("SELECT * FROM journal").fetchall()],
            }
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        return path


def normalise_time(value: str) -> str:
    """Accept '9', '9:5', '09:05', '9am', '7 pm', '8.30 p.m.', 'noon' -> 'HH:MM'."""
    raw = (value or "").strip().lower()
    if raw in ("noon", "midday", "12 noon"):
        return "12:00"
    if raw == "midnight":
        return "00:00"
    raw = re.sub(r"([ap])\.?\s?m\.?$", r"\1m", raw)      # "p.m." -> "pm"
    raw = raw.replace(".", ":")
    pm = raw.endswith("pm")
    am = raw.endswith("am")
    raw = raw.removesuffix("pm").removesuffix("am").strip()
    parts = [p for p in raw.split(":") if p != ""]
    if not parts:
        # A blank or unreadable time must never become midnight - nobody
        # wants a medicine reminder at 00:00. Fall back to a sensible morning.
        return "09:00"
    try:
        hh = int(parts[0])
        mm = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return "09:00"
    if pm and hh < 12:
        hh += 12
    if am and hh == 12:
        hh = 0
    hh = max(0, min(23, hh))
    mm = max(0, min(59, mm))
    return f"{hh:02d}:{mm:02d}"


_normalise_time = normalise_time
