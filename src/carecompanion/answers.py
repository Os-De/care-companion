"""Did they say they did it, or not now - or neither?

This decides what the family's page says about medicine, so it is careful in
one direction: "taken" is recorded only when it was clearly said. Anything
unsure returns "" and the reminder is simply offered again later.
"""
from __future__ import annotations

import re

from .storage import KIND_ALIASES

DONE, DECLINED, UNCLEAR = "done", "declined", ""

_LEAD = r"^(?:(?:oh|um|uh|er|well|ah)\s+)*"
_VERB = r"(?:taken|took|take|done|did|do|finished|eaten|ate|eat|drunk|drank|drink|had|have)"
_THING = r"(?:it|them|that|those|mine|one|everything)\b"

# Asking, or not sure: never an answer.
_QUESTION = re.compile(
    r"^(?:did|do|does|have|has|had|should|shall|what|when|where|which|why|who|how"
    r"|is|are|was|were|can|could|would)\b|\b(?:did|have|had)n't i\b")
_UNSURE = re.compile(
    r"\b(?:don't|do not|can't|cannot|can not|not)\s+(?:know|remember|recall|think|sure)\b"
    r"|\b(?:maybe|perhaps|might have|must have|i think|i forgot|i forget)\b"
    r"|\b(?:yesterday|last night)\b")

_NOT_DONE = re.compile(
    r"\b(?:haven't|have not|hasn't|didn't|did not|not)\s+(?:\w+\s+){0,2}?"
    r"(?:taken|took|take|done|finished|eaten|eat|drunk|drink|had it|had them|had that)\b"
    r"|\b(?:i haven't|i have not|i didn't|i did not)(?: yet)?$")
_REFUSED = re.compile(
    _LEAD + r"(?:no|nope|nah)\b(?! (?:problem|worries))"
    r"|\bnot (?:\w+ )?(?:now|yet|today)\b|\bin a (?:minute|moment|bit|while)\b"
    r"|\b(?:don't|do not) want\b|\bleave me\b|\bwon't\b"
    r"|(?:^|\b(?:it|them|that|one|maybe|bit|little) )later\b")

_FUTURE = re.compile(r"\b(?:will|i'll|we'll|going to|gonna|about to|soon)\b")
_SAID_DONE = re.compile(
    r"\b(?:i|we)(?:'ve| have)?(?: \w+)?? (?:already |just )*"
    r"(?:taken|took|done|did|finished|eaten|ate|drunk|drank|had) (?:all of )?" + _THING +
    r"|\bi (?:did|have)(?: already)?$"
    r"|\b(?:already|all|it's|that's|just) (?:taken|took|done|did|finished|had|eaten)\b"
    r"|" + _LEAD + r"(?:yes )?(?:taken|done|finished)(?: it| them| that)?$")
_BARE_YES = re.compile(
    _LEAD + r"(?:yes|yeah|yep|yup|ok|okay|sure|alright|all right|of course|certainly)\b")


def _normalise(text: str) -> str:
    low = (text or "").lower().replace("\u2019", "'")
    low = re.sub(r"[^\w\s'?]", " ", low)
    return re.sub(r"\s+", " ", low).strip()


def _names_it(low: str, title: str, kind: str) -> bool:
    """"I took my tablet" - but not "I took my dog for a walk"."""
    m = re.search(r"\b(?:i|we)(?:'ve| have)?(?: already| just)* " + _VERB +
                  r" (?:my|the|all my|all the) ((?:\w+ ?){1,3})", low)
    if not m:
        return False
    said = set(m.group(1).split())
    names = {w for w in re.findall(r"\w+", title.lower()) if len(w) > 3}
    names |= {kind, *KIND_ALIASES.get(kind, ())}
    return bool(said & names)


def read_answer(text: str, title: str = "", kind: str = "other",
                just_asked: bool = True) -> str:
    """"done", "declined", or "" when it was not clearly an answer.

    just_asked is False once the conversation has moved on: a bare "yes" then
    belongs to whatever was said last, not to the reminder.
    """
    low = _normalise(text)
    if not low or "?" in low or _QUESTION.search(low) or _UNSURE.search(low):
        return UNCLEAR
    if _NOT_DONE.search(low):
        return DECLINED
    if not _FUTURE.search(low) and (_SAID_DONE.search(low) or _names_it(low, title, kind)):
        return DONE
    if _REFUSED.search(low):
        # "Sarah comes a little later" in passing is not about the reminder.
        return DECLINED if just_asked or len(low.split()) <= 4 else UNCLEAR
    if (just_asked and _BARE_YES.search(low) and not _FUTURE.search(low)
            and "but" not in low.split() and len(low.split()) <= 4):
        return DONE
    return UNCLEAR
