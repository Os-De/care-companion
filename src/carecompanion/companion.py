"""The companion itself: brain + memory + reminders, tied together gently.

This is the piece every interface (console, voice, web) talks to. It has no
audio and no UI of its own, which keeps it easy to test and easy to reuse.

Two things happen here that matter for someone with dementia:

1. If the language model fails, the companion does NOT go quiet. It falls back
   to the offline brain so reminders, orientation and reassurance keep working.
2. Repetition is never punished. The conversation history handed to the model
   is deliberately short, and the prompt forbids "you already asked me that".
"""
from __future__ import annotations

import random
import re
from collections.abc import Callable
from datetime import date, datetime, timedelta
from datetime import time as dtime

from .answers import DECLINED, DONE, read_answer
from .brains import Brain, BrainError, Message, OfflineBrain, make_brain
from .config import Settings
from .persona import (
    build_system_prompt,
    detect_intent,
    needs_orientation,
    orientation_line,
    style_for,
)
from .storage import DueEvent, Store

# Short by design: a long history invites the model to notice repetition.
HISTORY_TURNS = 8

# Past this, a reminder is logged as missed and no longer waiting on a reply.
ANSWER_WINDOW = timedelta(minutes=120)

# How a stored first-person moment is said back. Chosen so that any captured
# fragment stays grammatical after the pronoun flip: "i used to grow roses"
# -> "you told me you used to grow roses".
_PRONOUNS = {"i": "you", "i'm": "you're", "im": "you're", "my": "your",
             "me": "you", "mine": "yours", "myself": "yourself",
             "we": "you", "our": "your", "ours": "yours"}

_MEMORY_FOLLOWS = {
    "past": ["I would love to hear about that again.",
             "Tell me about those days, if you like."],
    "family": ["I always like hearing about them.",
               "I would love to hear more about them."],
    "likes": ["Shall we talk about that for a little while?",
              "What do you like best about it?"],
    "work": ["What was that like?",
             "I would love to hear about it again."],
    "default": ["I have not forgotten. I would love to hear more."],
}


def _second_person(text: str) -> str:
    """"i used to grow roses" -> "you used to grow roses"."""
    out = []
    for word in (text or "").split():
        bare = word.strip(",.!?;:").lower()
        if bare in _PRONOUNS:
            tail = word[len(bare):]
            out.append(_PRONOUNS[bare] + tail)
        else:
            out.append(word)
    return " ".join(out)


def _spoken_time(when: datetime) -> str:
    # Plain arithmetic, not strftime: Windows and Linux disagree on the
    # no-leading-zero codes (%#I vs %-I) and the wrong one crashes.
    hour = when.hour % 12 or 12
    return f"{hour}:{when.minute:02d}"


class Companion:
    def __init__(self, settings: Settings | None = None, store: Store | None = None,
                 brain: Brain | None = None, place: str | None = None,
                 speak: Callable[[str], None] | None = None):
        self.settings = settings or Settings.load()
        self.store = store or Store(self.settings.db_path)
        self.brain = brain or make_brain(self.settings)
        # Where they are: an explicit argument wins, then the place saved at
        # setup (CARE_PLACE), then simply "home".
        self.place = place or self.settings.care.place or "home"
        self.offline = OfflineBrain(self.settings.care.person_name,
                                    self.settings.care.caregiver_name, self.place)
        self.speak = speak or (lambda text: None)
        self.history: list[Message] = []
        self.pending_event: DueEvent | None = None
        self._just_asked = False      # is the reminder the last thing we said?
        self.last_exchange = datetime.now()
        self._last_memory_lane: datetime | None = None
        self._prompt_day: date | None = None
        self._system = ""

    # ------------------------------------------------------------------ prompt
    def system_prompt(self, now: datetime | None = None, extra: str = "") -> str:
        now = now or datetime.now()
        if self._system and self._prompt_day == now.date() and not extra:
            return self._system
        prompt = build_system_prompt(
            person_name=self.settings.care.person_name,
            caregiver_name=self.settings.care.caregiver_name,
            place=self.place, now=now,
            memory=self.store.facts_summary(),
            people=self.store.people_summary(),
            extra=extra)
        if not extra:
            self._system, self._prompt_day = prompt, now.date()
        return prompt

    # ------------------------------------------------------------- conversation
    def hear(self, text: str, now: datetime | None = None) -> str:
        """The person said something. Returns what the companion says back."""
        now = now or datetime.now()
        text = (text or "").strip()
        if not text:
            return ""
        self.last_exchange = now
        self.store.log("heard", text, self.settings.care.person_name, now=now)

        # If a reminder is waiting on an answer, honour it first.
        answered = self._answer_pending(text, now)
        if answered:
            self._remember(answered, now)
            return answered
        self._just_asked = False      # the conversation has moved on

        intent = detect_intent(text)
        # Orientation never depends on a model being up - it must always be
        # right, and it is needed whether they asked outright or just said
        # they do not know where they are.
        if intent == "orientation" and needs_orientation(text) and not self._model_healthy():
            reply = orientation_line(now, self.place)
            self._remember(reply, now)
            return reply

        extra = style_for(intent, self.settings.care.person_name)
        self.history.append(Message("user", text))
        self.history = self.history[-HISTORY_TURNS:]
        reply = self._ask_brain(self.system_prompt(now, extra), now)
        self._learn_from(text)
        self._remember(reply, now)
        if intent == "distress":
            self.store.log("alert", f"sounded distressed: {text!r}", now=now)
        return reply

    def _ask_brain(self, system: str, now: datetime) -> str:
        try:
            reply = self.brain.reply(system, self.history)
            if reply.strip():
                return _tidy(reply)
        except BrainError as exc:
            self.store.log("note", f"brain unavailable ({exc}); used offline voice",
                           now=now)
        except Exception as exc:  # noqa: BLE001
            self.store.log("note",
                           f"brain error ({type(exc).__name__}); used offline voice",
                           now=now)
        return _tidy(self.offline.reply(system, self.history))

    def _model_healthy(self) -> bool:
        try:
            return bool(self.brain.healthy())
        except Exception:  # noqa: BLE001
            return False

    def _remember(self, reply: str, now: datetime | None = None) -> None:
        if not reply:
            return
        self.history.append(Message("assistant", reply))
        self.history = self.history[-HISTORY_TURNS:]
        self.store.log("said", reply, now=now)

    # --------------------------------------------------------------- reminders
    def offer_due(self, now: datetime | None = None) -> str:
        """One gentle reminder, if anything is due. Empty string if not."""
        now = now or datetime.now()
        if self.in_quiet_hours(now):
            return ""
        self.store.materialise_day(now.date())
        due = self.store.due_now(
            now,
            repeat_minutes=self.settings.care.reminder_repeat_minutes,
            max_offers=self.settings.care.reminder_max_repeats)
        if not due:
            return ""
        event = due[0]
        self.store.mark_offered(event.event_id, now)
        self.pending_event = event
        self._just_asked = True
        line = self._phrase_reminder(event, now)
        self.store.log("reminder", f"offered: {event.title}", now=now)
        self._remember(line, now)
        return line

    def _phrase_reminder(self, event: DueEvent, now: datetime) -> str:
        name = self.settings.care.person_name
        gentle_again = event.offered > 0
        note = f" {event.note.strip()}" if event.note.strip() else ""
        openers = {
            "medication": [f"{name}, it's time for your {event.title}.",
                           f"Time for your {event.title}, {name}."],
            "meal": [f"It's time for {event.title}, {name}.",
                     f"{name}, {event.title} is ready when you are."],
            "drink": [f"A little drink now, {name}? {event.title}.",
                      f"Time for {event.title}, {name}."],
            "appointment": [f"{name}, you have {event.title} at "
                            f"{_spoken_time(event.due_at)}."],
            "activity": [f"It's time for {event.title}, {name}.",
                         f"{name}, shall we do {event.title} now?"],
            "rest": [f"Time for a rest now, {name}. {event.title}."],
        }
        line = random.choice(openers.get(event.kind,
                                         [f"{name}, it's time for {event.title}."]))
        if gentle_again:
            # Lower-case the first letter so the sentence flows - but NEVER if
            # it is the person's own name. "when you're ready, mary" is a small
            # discourtesy, and small discourtesies are what this project exists
            # to avoid.
            if line.startswith(name):
                line = f"When you're ready, {line}"
            else:
                line = f"When you're ready, {line[0].lower()}{line[1:]}"
        return _tidy(line + note)

    def _answer_pending(self, text: str, now: datetime) -> str:
        """If a reminder is waiting, read a yes/no kindly - and never push."""
        event = self.pending_event
        if event is None:
            return ""
        if now - event.due_at > ANSWER_WINDOW:
            self.pending_event = None
            return ""
        answer = read_answer(text, event.title, event.kind, self._just_asked)
        if answer == DONE:
            self.store.resolve_event(event.event_id, "done", now=now)
            self.pending_event = None
            self.store.log("reminder", f"done: {event.title}", now=now)
            return _tidy(random.choice([
                "That's good. Thank you.",
                "Lovely, thank you.",
                "Good. Well done.",
            ]))
        if answer == DECLINED:
            self.store.resolve_event(event.event_id, "declined", now=now)
            self.pending_event = None
            self.store.log("reminder", f"declined: {event.title}", now=now)
            return _tidy(random.choice([
                "That's all right. No hurry at all.",
                "That's fine. We can leave it for now.",
                "Of course. It can wait.",
            ]))
        return ""

    # ------------------------------------------------------------- quiet & idle
    def in_quiet_hours(self, now: datetime | None = None) -> bool:
        now = now or datetime.now()
        window = (self.settings.care.quiet_hours or "").strip()
        if not window or "-" not in window:
            return False
        try:
            start_s, end_s = window.split("-", 1)
            sh, sm = (int(x) for x in start_s.strip().split(":"))
            eh, em = (int(x) for x in end_s.strip().split(":"))
        except ValueError:
            return False
        start, end, cur = dtime(sh, sm), dtime(eh, em), now.time()
        if start <= end:
            return start <= cur < end
        return cur >= start or cur < end        # window crosses midnight

    def check_in(self, now: datetime | None = None) -> str:
        """A warm word after a long silence. Never a question that demands work."""
        now = now or datetime.now()
        if self.in_quiet_hours(now):
            return ""
        idle = (now - self.last_exchange).total_seconds() / 60
        if idle < self.settings.care.check_in_after_minutes:
            return ""
        self.last_exchange = now
        self._just_asked = False      # "yes" to a cup of tea is not a tablet
        name = self.settings.care.person_name
        line = self.memory_lane(now) or random.choice([
            f"I'm still here, {name}. It's a quiet {_part(now)}.",
            f"Everything is all right, {name}. I'm here if you'd like some company.",
            f"{name}, would you like a cup of tea?",
        ])
        self._remember(line, now)
        return line

    def memory_lane(self, now: datetime | None = None) -> str:
        """A detail the companion noticed earlier, offered back warmly.

        This is reminiscence, never a test: "you told me you used to grow
        roses - I would love to hear about that again." It says the memory
        FOR the person instead of asking them to produce it, which is the
        whole difference between refreshing a memory and quizzing one. At
        most one of these per memory_lane_minutes, so it stays a small warm
        surprise a few times a day.
        """
        now = now or datetime.now()
        gap = self.settings.care.memory_lane_minutes
        if gap <= 0:
            return ""
        if (self._last_memory_lane is not None
                and (now - self._last_memory_lane).total_seconds() < gap * 60):
            return ""
        fact = self.store.next_memory()
        if not fact:
            return ""
        self._last_memory_lane = now
        self.store.mark_recalled(fact["id"], now)
        frag = _second_person(fact["text"])
        follow = random.choice(_MEMORY_FOLLOWS.get(fact["topic"],
                                                   _MEMORY_FOLLOWS["default"]))
        name = self.settings.care.person_name
        return _tidy(f"{name}, you told me {frag}. {follow}")

    def greeting(self, now: datetime | None = None) -> str:
        now = now or datetime.now()
        name = self.settings.care.person_name
        self.store.materialise_day(now.date())
        line = f"Hello {name}. {orientation_line(now, self.place)}"
        noticed = self.store.noticed_recently(now)
        if noticed:
            frag = _second_person(noticed["text"])
            line += (f" Last time we spoke, you told me {frag} - "
                     "I have not forgotten.")
            self.store.mark_recalled(noticed["id"], now)
        nxt = self.next_reminder(now)
        if nxt:
            line += f" Later on, there's {nxt}."
        self._remember(line, now)
        return _tidy(line)

    def next_reminder(self, now: datetime | None = None) -> str:
        now = now or datetime.now()
        today = now.date()
        best: tuple[datetime, str] | None = None
        for rem in self.store.list_reminders():
            if not rem.happens_on(today):
                continue
            due = rem.due_datetime(today)
            if due and due > now and (best is None or due < best[0]):
                best = (due, rem.title)
        return f"{best[1]} at {_spoken_time(best[0])}" if best else ""

    # ------------------------------------------------------------------ facts
    _FACT_PATTERNS = (
        (re.compile(r"\bi (?:used to|used ta) ([^.!?]{4,80})", re.I), "past"),
        (re.compile(r"\bmy (husband|wife|son|daughter|mother|father|dog|cat)\b"
                    r"[^.!?]{0,60}", re.I), "family"),
        (re.compile(r"\bi (?:love|like|enjoy) ([^.!?]{3,60})", re.I), "likes"),
        (re.compile(r"\bi (?:don'?t like|hate|can'?t stand) ([^.!?]{3,60})", re.I),
         "dislikes"),
        (re.compile(r"\bi worked (?:as|at|in) ([^.!?]{3,60})", re.I), "work"),
    )

    def _learn_from(self, text: str) -> None:
        for pattern, topic in self._FACT_PATTERNS:
            m = pattern.search(text)
            if m:
                self.store.remember_fact(topic, m.group(0).strip()[:160])

    # ------------------------------------------------------------------- tick
    def tick(self, now: datetime | None = None) -> str:
        """Call this every few seconds from any interface.

        Returns something to say, or "". Reminders come first, then a warm
        check-in after a long silence.
        """
        now = now or datetime.now()
        self.store.expire_old(now)
        line = self.offer_due(now)
        if line:
            return line
        return self.check_in(now)


def _part(now: datetime) -> str:
    h = now.hour
    return "morning" if h < 12 else ("afternoon" if h < 17 else "evening")


_BRACKETS = re.compile(r"[\[\(\*][^\]\)\*]{0,80}[\]\)\*]")


def _tidy(text: str) -> str:
    """Everything spoken must be plain words: no markdown, no stage directions,
    no lists. A screen reader voice saying 'asterisk' is confusing and unkind."""
    text = _BRACKETS.sub(" ", text or "")
    text = re.sub(r"[*_#`]+", "", text)
    # list markers at the start of a line, or after a dash/colon mid-line:
    # a voice reading "1." aloud says "one dot", which only confuses.
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\d+[.)]\s+", "", text, flags=re.M)
    # only after a dash - NOT after a colon, or "about 2:53. You are home"
    # would lose its minutes and the companion would say the wrong time.
    text = re.sub(r"([-–—])\s*\d+[.)]\s+", r"\1 ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
