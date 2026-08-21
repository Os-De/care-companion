"""A whole day, start to finish - the test that proves the parts fit together.

This reads like a story on purpose. If it ever fails, something that matters
to a real person has broken.
"""
from datetime import date, datetime, timedelta

from carecompanion.companion import Companion


def test_a_day_in_the_life(settings, store, failing_brain):
    """Mary's Wednesday, with no language model available at all."""
    settings.care.check_in_after_minutes = 45
    store.add_reminder("morning tablet", "08:00", "medication",
                       note="It's in the blue box.")
    store.add_reminder("lunch", "12:30", "meal")
    store.add_reminder("walk with Sarah", "15:00", "activity", days="mon,wed,fri")
    store.add_person("Sarah", "daughter", "visits on Wednesdays")
    care = Companion(settings, store, failing_brain, place="home")

    # --- morning -----------------------------------------------------------
    morning = datetime(2026, 8, 12, 7, 55)
    hello = care.greeting(morning)
    assert "Hello Mary" in hello
    assert "Wednesday" in hello and "morning tablet" in hello

    eight = datetime(2026, 8, 12, 8, 0)
    tablet = care.tick(eight)
    assert "tablet" in tablet and "blue box" in tablet

    # she doesn't answer; ten minutes later it asks once more, gently
    assert care.tick(datetime(2026, 8, 12, 8, 3)) == ""
    second = care.tick(datetime(2026, 8, 12, 8, 11))
    assert "tablet" in second and second.lower().startswith("when you're ready")

    took_it = care.hear("yes I've taken it", datetime(2026, 8, 12, 8, 12))
    assert took_it and "?" not in took_it
    assert store.day_report(date(2026, 8, 12))["counts"]["done"] == 1

    # --- the same question, again and again --------------------------------
    noon = datetime(2026, 8, 12, 11, 30)
    answers = [care.hear("what day is it?", noon) for _ in range(6)]
    assert len(set(answers)) == 1, "every asking must get the same calm answer"
    assert "Wednesday" in answers[0]

    # --- a frightened moment ------------------------------------------------
    scared = care.hear("I don't know where I am. I'm frightened.",
                       datetime(2026, 8, 12, 11, 40))
    assert "safe" in scared.lower()
    assert "home" in scared, "she asked where she is - she must be told"
    alerts = [j for j in store.journal_for(date(2026, 8, 12))
              if j["kind"] == "alert"]
    assert alerts, "the family should see that this happened"

    # --- lunch, declined ----------------------------------------------------
    lunch = care.tick(datetime(2026, 8, 12, 12, 30))
    assert "lunch" in lunch
    not_now = care.hear("not just now", datetime(2026, 8, 12, 12, 31))
    assert "hurry" in not_now.lower() or "fine" in not_now.lower() \
        or "wait" in not_now.lower()
    assert store.day_report(date(2026, 8, 12))["counts"]["declined"] == 1

    # --- an afternoon memory ------------------------------------------------
    care.hear("I used to grow roses, you know", datetime(2026, 8, 12, 14, 0))
    assert "roses" in store.facts_summary()

    # --- quiet at night -----------------------------------------------------
    night = datetime(2026, 8, 12, 22, 30)
    assert care.in_quiet_hours(night)
    assert care.tick(night) == "", "the night must stay quiet"

    # --- what the family sees ----------------------------------------------
    report = store.day_report(date(2026, 8, 12))
    assert report["counts"]["done"] == 1
    assert report["counts"]["declined"] == 1
    assert report["exchanges"] >= 10
    titles = [r["title"] for r in report["reminders"]]
    assert "morning tablet" in titles and "walk with Sarah" in titles


def test_the_companion_survives_a_brain_that_returns_rubbish(settings, store):
    """A model can return markdown, stage directions, or nothing at all."""
    class RubbishBrain:
        name = "rubbish"
        replies = ["**Hello** [smiling warmly]\n\n1. tea\n2. water", "", "   "]
        i = 0

        def healthy(self):
            return True

        def reply(self, system, messages):
            out = self.replies[self.i % len(self.replies)]
            self.i += 1
            return out

    care = Companion(settings, store, RubbishBrain(), place="home")
    now = datetime(2026, 8, 12, 9, 0)
    first = care.hear("hello", now)
    assert "*" not in first and "[" not in first and "\n" not in first
    # empty replies must still produce something kind, never silence
    for _ in range(2):
        assert care.hear("hello again", now).strip()


def test_switching_brains_does_not_change_the_reminders(settings, store,
                                                        failing_brain,
                                                        scripted_brain):
    """The important behaviour is in Python, not in the model."""
    store.add_reminder("morning tablet", "08:00", "medication")
    now = datetime(2026, 8, 12, 8, 0)

    a = Companion(settings, store, failing_brain, place="home")
    line_a = a.offer_due(now)
    assert "Mary" in line_a and "tablet" in line_a

    # the same reminder, offered again later by a companion with a working
    # model: the wording still comes from Python, not from the model
    b = Companion(settings, store, scripted_brain, place="home")
    line_b = b.offer_due(now + timedelta(minutes=12))
    assert "Mary" in line_b and "tablet" in line_b
    assert scripted_brain.seen_system == "", "a reminder must not need the model"
