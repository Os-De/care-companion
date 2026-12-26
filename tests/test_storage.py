"""The database: reminders, gentle repeats, people, the family's day report."""
from datetime import date, datetime, timedelta

import pytest

from carecompanion.storage import Store, _normalise_time


@pytest.mark.parametrize("raw,want", [
    ("9", "09:00"), ("9:5", "09:05"), ("08:30", "08:30"), ("7pm", "19:00"),
    ("7 pm", "19:00"), ("12am", "00:00"), ("12pm", "12:00"), ("23:59", "23:59"),
    ("nonsense", "09:00"), ("", "09:00"), ("25:99", "23:59"),
])
def test_time_parsing_is_forgiving(raw, want):
    assert _normalise_time(raw) == want


def test_day_is_built_once_only(store):
    store.add_reminder("tablet", "08:00", "medication")
    day = date(2026, 8, 12)
    assert store.materialise_day(day) == 1
    assert store.materialise_day(day) == 0


def test_weekday_reminders(store):
    store.add_reminder("walk", "15:00", "activity", days="mon,wed,fri")
    rem = store.list_reminders()[0]
    assert rem.happens_on(date(2026, 8, 12))       # Wednesday
    assert not rem.happens_on(date(2026, 8, 13))   # Thursday


def test_reminder_is_offered_then_waits_then_stops(store):
    """Gentle repetition: never nag, never more than a few times."""
    store.add_reminder("tablet", "08:00", "medication")
    store.materialise_day(date(2026, 8, 12))
    now = datetime(2026, 8, 12, 8, 1)

    due = store.due_now(now)
    assert len(due) == 1
    event = due[0].event_id
    store.mark_offered(event, now)

    assert store.due_now(now + timedelta(minutes=5)) == []      # too soon
    assert len(store.due_now(now + timedelta(minutes=11))) == 1  # gently again

    store.mark_offered(event, now + timedelta(minutes=11))
    store.mark_offered(event, now + timedelta(minutes=22))
    assert store.due_now(now + timedelta(minutes=40)) == []      # then let it be


def test_reminder_outside_the_grace_window_is_not_raised(store):
    store.add_reminder("tablet", "08:00", "medication")
    store.materialise_day(date(2026, 8, 12))
    late = datetime(2026, 8, 12, 14, 0)      # six hours later
    assert store.due_now(late) == []


def test_day_report_counts_for_the_family(store):
    store.add_reminder("tablet", "08:00", "medication")
    store.add_reminder("lunch", "12:30", "meal")
    day = date(2026, 8, 12)
    store.materialise_day(day)
    event = store.due_now(datetime(2026, 8, 12, 8, 1))[0].event_id
    store.resolve_event(event, "done", now=datetime(2026, 8, 12, 8, 2))
    report = store.day_report(day)
    assert report["counts"]["done"] == 1
    assert report["counts"]["pending"] == 1


def test_old_pending_becomes_missed(store):
    store.add_reminder("tablet", "08:00", "medication")
    store.materialise_day(date(2026, 8, 12))
    assert store.expire_old(datetime(2026, 8, 12, 23, 0)) == 1
    assert store.day_report(date(2026, 8, 12))["counts"]["missed"] == 1


def test_people_upsert_keeps_details(store):
    store.add_person("Sarah", "daughter", "visits on Wednesdays", "0700")
    store.add_person("Sarah", "daughter")          # a second, emptier add
    assert "visits on Wednesdays" in store.people_summary()
    store.saw_person("Sarah")
    assert store.list_people()[0]["times_seen"] == 1


def test_facts_are_deduplicated(store):
    store.remember_fact("garden", "grew roses")
    store.remember_fact("garden", "grew roses")
    assert store.facts_summary().count("roses") == 1


def test_export_round_trip(store, tmp_path):
    import json
    store.add_reminder("tablet", "08:00", "medication")
    store.add_person("Sarah", "daughter")
    path = store.export_json(tmp_path / "backup.json")
    data = json.loads(path.read_text())
    assert data["reminders"][0]["title"] == "tablet"
    assert data["people"][0]["name"] == "Sarah"


def test_store_survives_reopening(tmp_path):
    path = tmp_path / "care.db"
    a = Store(path)
    a.add_reminder("tablet", "08:00", "medication")
    a.close()
    b = Store(path)
    assert len(b.list_reminders()) == 1
    b.close()


def test_evening_times_never_slip_to_the_morning():
    for said, meant in (("8.30 p.m.", "20:30"), ("8:30 p.m.", "20:30"), ("8p.m.", "20:00"),
                        ("8 p.m", "20:00"), ("7 a.m.", "07:00"), ("noon", "12:00"),
                        ("Midday", "12:00"), ("8.30", "08:30")):
        assert _normalise_time(said) == meant, said
