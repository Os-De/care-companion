"""The companion's behaviour - especially when everything else is broken."""
from datetime import date, datetime, timedelta

from carecompanion.companion import Companion, _tidy


def make(settings, store, brain, place="home"):
    return Companion(settings, store, brain, place=place)


# ---------------------------------------------------------------- reliability
def test_orientation_works_with_no_model_at_all(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    out = c.hear("what day is it?", datetime(2026, 8, 12, 9, 0))
    assert "Wednesday" in out and "home" in out


def test_comfort_works_with_no_model_at_all(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    out = c.hear("I am frightened", datetime(2026, 8, 12, 9, 0))
    assert "safe" in out.lower()


def test_a_broken_brain_is_logged_not_raised(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    c.hear("hello there", datetime(2026, 8, 12, 9, 0))
    notes = [j["text"] for j in store.journal_for(date(2026, 8, 12))
             if j["kind"] == "note"]
    assert any("brain unavailable" in n or "brain error" in n for n in notes)


def test_distress_is_flagged_for_the_caregiver(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    c.hear("I am scared, where am I", datetime(2026, 8, 12, 9, 0))
    assert any(j["kind"] == "alert" for j in store.journal_for(date(2026, 8, 12)))


# ------------------------------------------------------------------- dignity
def test_the_same_question_gets_the_same_calm_answer(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    when = datetime(2026, 8, 12, 9, 0)
    first = c.hear("what day is it?", when)
    for _ in range(5):
        assert c.hear("what day is it?", when) == first


def test_history_stays_short_so_repetition_is_not_noticed(settings, store,
                                                          scripted_brain):
    c = make(settings, store, scripted_brain)
    for i in range(20):
        c.hear(f"message {i}", datetime(2026, 8, 12, 9, 0))
    assert len(c.history) <= 8


def test_nothing_spoken_contains_markdown(settings, store, scripted_brain):
    scripted_brain.answer = "**Hello** [smiles] Mary.\n- tea\n- water"
    c = make(settings, store, scripted_brain)
    out = c.hear("hello", datetime(2026, 8, 12, 9, 0))
    for junk in ("*", "[", "]", "#", "\n"):
        assert junk not in out


def test_tidy_keeps_clock_times_intact():
    assert "2:53" in _tidy("It is about 2:53. You are at home.")
    assert _tidy("**Hi** - 1. tea") == "Hi - tea"


# ----------------------------------------------------------------- reminders
def test_reminder_is_gentle_and_named(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication", note="In the blue box.")
    c = make(settings, store, failing_brain)
    line = c.offer_due(datetime(2026, 8, 12, 9, 0))
    assert "Mary" in line and "tablet" in line and "blue box" in line
    assert "!" not in line          # never urgent, never alarming


def test_saying_it_is_done_is_believed(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication")
    c = make(settings, store, failing_brain)
    now = datetime(2026, 8, 12, 9, 0)
    c.offer_due(now)
    reply = c.hear("I already took it", now)
    assert store.day_report(now.date())["counts"]["done"] == 1
    assert "?" not in reply         # no interrogation


def test_saying_not_now_is_accepted(settings, store, failing_brain):
    store.add_reminder("a walk", "09:00", "activity")
    c = make(settings, store, failing_brain)
    now = datetime(2026, 8, 12, 9, 0)
    c.offer_due(now)
    reply = c.hear("not now", now)
    assert store.day_report(now.date())["counts"]["declined"] == 1
    assert "hurry" in reply.lower() or "fine" in reply.lower() or "wait" in reply.lower()


def test_quiet_hours_are_respected(settings, store, failing_brain):
    store.add_reminder("night pill", "23:30", "medication")
    c = make(settings, store, failing_brain)
    assert c.in_quiet_hours(datetime(2026, 8, 12, 23, 30))
    assert not c.in_quiet_hours(datetime(2026, 8, 12, 9, 0))
    assert c.offer_due(datetime(2026, 8, 12, 23, 30)) == ""


def test_quiet_hours_window_crossing_midnight(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    assert c.in_quiet_hours(datetime(2026, 8, 12, 22, 0))
    assert c.in_quiet_hours(datetime(2026, 8, 13, 3, 0))
    assert not c.in_quiet_hours(datetime(2026, 8, 13, 8, 0))


def test_check_in_only_after_a_long_silence(settings, store, failing_brain):
    c = make(settings, store, failing_brain)
    now = datetime(2026, 8, 12, 9, 0)
    c.last_exchange = now
    assert c.check_in(now) == ""
    c.last_exchange = now - timedelta(hours=2)
    assert c.check_in(now)


def test_greeting_mentions_what_is_coming(settings, store, failing_brain):
    store.add_reminder("lunch", "12:30", "meal")
    c = make(settings, store, failing_brain)
    out = c.greeting(datetime(2026, 8, 12, 9, 0))
    assert "Hello Mary" in out and "lunch" in out


# --------------------------------------------------------------------- memory
def test_life_facts_are_learned_quietly(settings, store, scripted_brain):
    c = make(settings, store, scripted_brain)
    now = datetime(2026, 8, 12, 9, 0)
    c.hear("I used to grow roses in the garden", now)
    c.hear("my daughter Sarah lives nearby", now)
    facts = store.facts_summary()
    assert "roses" in facts and "daughter" in facts


def test_known_people_reach_the_prompt(settings, store, scripted_brain):
    store.add_person("Sarah", "daughter", "visits Wednesdays")
    c = make(settings, store, scripted_brain)
    c.hear("hello", datetime(2026, 8, 12, 9, 0))
    assert "Sarah" in scripted_brain.seen_system


def test_everything_is_written_to_the_journal(settings, store, scripted_brain):
    c = make(settings, store, scripted_brain)
    c.hear("hello", datetime(2026, 8, 12, 9, 0))
    kinds = {j["kind"] for j in store.journal_for(date(2026, 8, 12))}
    assert "heard" in kinds and "said" in kinds


def test_a_repeated_reminder_never_lowercases_the_persons_name(settings, store,
                                                               failing_brain):
    """Small discourtesies are exactly what this project exists to avoid."""
    store.add_reminder("morning tablet", "09:00", "medication")
    c = make(settings, store, failing_brain)
    now = datetime(2026, 8, 12, 9, 0)
    c.offer_due(now)                                   # first, gentle offer
    again = c.offer_due(now + timedelta(minutes=11))   # the second one
    assert "Mary" in again and "mary" not in again
    assert again.startswith("When you're ready")
