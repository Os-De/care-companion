"""The memory lane: reminding the person of what the companion noticed,
so THEY do not have to do the remembering.

The rules under test are the project's heart: a memory is said FOR the
person ("you told me you used to grow roses"), never demanded from them
("do you remember...?"). It arrives a few times a day, cycles through
different memories, and never punishes repetition.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from carecompanion.companion import Companion, _second_person
from carecompanion.config import Settings
from carecompanion.storage import Store

BANNED = ("do you remember", "you already", "i just told you", "as i said",
          "remember?", "try to remember")


def _companion(tmp_path, monkeypatch, **env):
    monkeypatch.setenv("CARE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CARE_BRAIN", "offline")
    monkeypatch.setenv("CARE_PERSON_NAME", "Oscar")
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    settings = Settings.load()
    return Companion(settings, Store(tmp_path / "care.db"))


def test_pronouns_flip_to_second_person():
    assert _second_person("i used to grow roses") == "you used to grow roses"
    assert _second_person("my daughter Sarah lives nearby") == \
        "your daughter Sarah lives nearby"
    assert _second_person("I'm fond of tea, me and my dog") == \
        "you're fond of tea, you and your dog"


def test_memory_lane_offers_back_what_it_noticed(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    now = datetime(2026, 8, 21, 10, 0)
    comp.hear("I used to grow roses in the garden", now=now)
    line = comp.memory_lane(now + timedelta(hours=1))
    assert "you used to grow roses" in line.lower()
    assert "you told me" in line.lower()
    low = line.lower()
    assert not any(b in low for b in BANNED)
    comp.store.close()


def test_memory_lane_is_a_few_times_a_day_not_constant(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    now = datetime(2026, 8, 21, 10, 0)
    comp.store.remember_fact("past", "I used to grow roses")
    comp.store.remember_fact("likes", "i love porridge")
    assert comp.memory_lane(now) != ""
    # ten minutes later: nothing - the gap (default 180 min) has not passed
    assert comp.memory_lane(now + timedelta(minutes=10)) == ""
    # four hours later: the OTHER memory comes up - it wanders, not loops
    second = comp.memory_lane(now + timedelta(hours=4))
    assert second != ""
    assert "roses" not in second.lower()
    comp.store.close()


def test_memory_lane_can_be_turned_off(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch, CARE_MEMORY_MINUTES=0)
    comp.store.remember_fact("past", "I used to grow roses")
    assert comp.memory_lane(datetime(2026, 8, 21, 10, 0)) == ""
    comp.store.close()


def test_memory_lane_with_nothing_noticed_stays_quiet(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    assert comp.memory_lane(datetime(2026, 8, 21, 10, 0)) == ""
    comp.store.close()


def test_dislikes_are_never_brought_back_up(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    comp.store.remember_fact("dislikes", "i can't stand loud television")
    assert comp.memory_lane(datetime(2026, 8, 21, 10, 0)) == ""
    comp.store.close()


def test_check_in_uses_the_memory_lane(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    comp.store.remember_fact("past", "I used to grow roses")
    comp.last_exchange = datetime(2026, 8, 21, 9, 0)
    line = comp.check_in(datetime(2026, 8, 21, 10, 0))     # 60 min idle
    assert "roses" in line.lower()
    comp.store.close()


def test_greeting_recalls_what_it_noticed_last_time(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    yesterday = datetime(2026, 8, 20, 15, 0)
    comp.hear("I used to keep bees, you know", now=yesterday)
    hello = comp.greeting(datetime(2026, 8, 21, 9, 0))
    assert "you told me" in hello.lower()
    assert "bees" in hello.lower()
    assert "i have not forgotten" in hello.lower()
    comp.store.close()


def test_greeting_without_recent_notices_is_just_a_greeting(tmp_path, monkeypatch):
    comp = _companion(tmp_path, monkeypatch)
    hello = comp.greeting(datetime(2026, 8, 21, 9, 0))
    assert "Hello Oscar" in hello
    assert "you told me" not in hello.lower()
    comp.store.close()


def test_old_databases_gain_the_new_columns(tmp_path):
    """A family upgrading from 1.0 must keep every memory already stored."""
    db_path = tmp_path / "care.db"
    db = sqlite3.connect(db_path)
    db.execute("""CREATE TABLE facts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic TEXT NOT NULL, text TEXT NOT NULL,
        source TEXT DEFAULT 'conversation', ts TEXT NOT NULL,
        UNIQUE(topic, text))""")
    db.execute("INSERT INTO facts(topic, text, ts) VALUES "
               "('past', 'I used to grow roses', '2026-08-01 10:00:00')")
    db.commit()
    db.close()
    store = Store(db_path)                     # migrates on open
    fact = store.next_memory()
    assert fact is not None and "roses" in fact["text"]
    store.mark_recalled(fact["id"])            # the new columns work
    store.close()
