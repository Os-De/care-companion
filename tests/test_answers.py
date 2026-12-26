"""What counts as "taken". A wrong "done" hides a missed medicine from the family."""
from datetime import datetime, timedelta

import pytest

from carecompanion.answers import read_answer
from carecompanion.companion import Companion

NOW = datetime(2026, 8, 12, 9, 0)


def tablet(text, **kw):
    return read_answer(text, "morning tablet", "medication", **kw)


@pytest.mark.parametrize("text", [
    "yes", "Yes.", "okay", "yes I've taken it", "I already took it", "I did", "done",
    "I took my tablet", "I've had my pills", "No, I already took it", "it's done",
    "I have taken them", "Yes, thank you", "I have"])
def test_clearly_done(text):
    assert tablet(text) == "done"


@pytest.mark.parametrize("text", [
    "I haven't taken it", "I haven\u2019t taken it yet", "I have not taken my tablet",
    "I didn't take it", "no", "No thanks", "not yet", "not now", "not just now",
    "later", "in a minute", "yes, in a minute", "I don't want it", "I haven't",
    "I'll take it later"])
def test_clearly_not_now(text):
    assert tablet(text) == "declined"


@pytest.mark.parametrize("text", [
    "Did I take it?", "did i take it", "have I already taken it", "I don't know",
    "I don't remember if I took it", "I think I took it", "I took it yesterday",
    "I have a headache", "yesterday was lovely", "I was looking at the garden",
    "I know that song", "tell me a joke", "I took my dog for a walk",
    "yes I will", "yes but I feel sick", "what day is it?", "there is snow outside"])
def test_anything_unclear_is_never_an_answer(text):
    assert tablet(text) == ""


def test_not_taken_is_not_recorded_as_taken(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication")
    c = Companion(settings, store, failing_brain)
    c.offer_due(NOW)
    c.hear("I haven't taken it", NOW)
    counts = store.day_report(NOW.date())["counts"]
    assert counts["done"] == 0 and counts["declined"] == 1


def test_yes_to_something_else_is_not_yes_to_the_tablet(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication")
    c = Companion(settings, store, failing_brain)
    c.offer_due(NOW)
    c.hear("the garden looks nice", NOW)
    c.hear("yes", NOW)
    assert store.day_report(NOW.date())["counts"]["done"] == 0
    c.hear("I took my tablet", NOW)          # said outright still counts
    assert store.day_report(NOW.date())["counts"]["done"] == 1


def test_an_unclear_answer_means_it_is_offered_again(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication")
    c = Companion(settings, store, failing_brain)
    c.offer_due(NOW)
    c.hear("I don't remember", NOW)
    assert "tablet" in c.offer_due(NOW + timedelta(minutes=11))


def test_a_reply_hours_later_does_not_rewrite_the_record(settings, store, failing_brain):
    store.add_reminder("morning tablet", "09:00", "medication")
    c = Companion(settings, store, failing_brain)
    c.offer_due(NOW)
    c.hear("yes", NOW + timedelta(hours=3))
    assert store.day_report(NOW.date())["counts"]["done"] == 0
