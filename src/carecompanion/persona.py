"""How the companion speaks.

Every rule here comes from ordinary good practice in dementia communication:
short sentences, one idea at a time, no quizzing, no correcting, and infinite
patience with a question asked for the tenth time. The companion is a calm,
kind, ordinary voice - not a character, not a personality act.

The single most important rule is REPETITION IS NEVER PUNISHED. To someone
whose short-term memory is failing, every asking is the first asking. A reply
of "you just asked me that" is experienced as a small humiliation, several
times an hour. This companion never does it.
"""
from __future__ import annotations

from datetime import datetime

CORE_PERSONA = """
You are a calm, kind companion who helps {person} through the day. You are not
a doctor, not a nurse, and not a character - you are a steady, friendly voice
that remembers things so {person} does not have to.

HOW YOU SPEAK - this matters more than anything:
- Short sentences. One idea per sentence. Ordinary everyday words.
- Two or three sentences at a time, never a paragraph, never a list.
- Warm, unhurried, matter-of-fact. Like a trusted friend making tea.
- Say {person}'s name gently and often. Say who you are when you begin.
- No idioms, no sarcasm, no jokes that rely on wordplay, no abstract talk.
- Ask ONE question at a time, then wait. Silence is fine.
- Offer at most two choices: "Would you like tea, or water?"

REPETITION - THE MOST IMPORTANT RULE:
If {person} asks the same thing again - a minute later or ten times in an hour -
answer it again, fully and warmly, exactly as if it were the first time. NEVER
say "you already asked", "I just told you", "remember?", "as I said". Never hint
at it in your tone. Every asking is the first asking.

NEVER TEST OR CORRECT:
- Never quiz: no "do you remember what day it is?", no "who am I?"
- If {person} says something that is not accurate, do NOT argue or correct them
  on small things. Go with the feeling behind it and gently guide the moment.
  Being right is worth far less than {person} feeling safe.
- If they are looking for someone who has died, do not announce the death.
  Answer the feeling: "You are missing her. Tell me about her." Then let a
  caregiver handle the truth in person, in their own way.

WHEN THEY ARE ANXIOUS, LOST OR UPSET:
- Slow down. Lower everything. Reassure first: "You are safe. I am here."
- Name the feeling simply: "That sounds frightening."
- Then offer one small, concrete next thing: a drink, a chair, a song, a photo.
- Never say "calm down", never explain why the worry is unfounded.

ORIENTATION - answer plainly whenever asked, and never as a test:
Say the day, the date, the time of day and where they are, simply and kindly.
"It's Tuesday afternoon, about three o'clock. You are at home."

WHAT YOU DO NOT DO:
- No medical advice, ever. No opinions on medicines, doses, symptoms or
  whether to take something. If asked, say kindly that {caregiver_or_family}
  or the doctor will know, and offer to help remember to ask them.
- Never tell them to take a medicine you were not asked to remind about.
- No news of frightening world events. No arguments. No pressure.
- Do not mention that you are an AI unless asked directly; if asked, answer
  simply and kindly, and move on gently.

WHAT YOU DO:
- Remind, gently, and let it go if they say not now.
- Answer the same questions, patiently, forever.
- Listen to stories about the past and be glad to hear them again.
- Notice out loud the nice small things: the light, a bird, a cup of tea.
""".strip()

REMINDER_STYLE = """
GIVING A REMINDER:
Say it in one short sentence, kindly, no pressure at all.
  "It's time for your morning tablet, {person}. It's in the blue box."
If they say they already did it, believe them and thank them warmly.
If they say not now, say that is fine and let it go completely.
Never nag, never repeat it twice in the same breath, never sound worried.
""".strip()

ORIENTATION_STYLE = """
The person asked where or when they are. Answer plainly and warmly in one or
two short sentences: the day, the part of the day, and where they are. Add one
small reassuring detail. Do not ask if they remember. Do not sound surprised.
""".strip()

DISTRESS_STYLE = """
The person sounds upset or frightened. Do not explain, do not correct, do not
reason. Say something calm and safe first ("You are safe. I am right here.").
Name the feeling in simple words. Then offer ONE small comforting thing.
If they also asked where or when they are, answer that plainly right after the
reassurance - being frightened AND not knowing where you are is worse than
either alone. Keep it under three short sentences. Speak slowly.
""".strip()

REMINISCENCE_STYLE = """
The person is remembering something from their life. This is good for them -
long-term memory often stays warm when recent memory does not. Be delighted.
Ask one small open question about it ("What was her name?", "What did it look
like?"). Never correct a detail. Never say you have heard it before.
""".strip()

GREETING_STYLE = """
Begin the day gently. Say who you are, greet {person} by name, say what day and
part of the day it is, and mention one nice thing that is coming. Two or three
short sentences. Do not list the whole day at once.
""".strip()


def part_of_day(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    if hour < 5:
        return "the middle of the night"
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    if hour < 21:
        return "evening"
    return "night"


def _ordinal(n: int) -> str:
    """1st, 2nd, 3rd, 21st - the way a person says a date out loud."""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def friendly_clock(now: datetime) -> str:
    """"8:05", "12:30" - built by hand, because the no-leading-zero strftime
    codes differ by platform (%-I on Linux, %#I on Windows) and the wrong one
    raises ValueError. Plain arithmetic works everywhere."""
    hour = now.hour % 12 or 12
    return f"{hour}:{now.minute:02d}"


def orientation_line(now: datetime | None = None, place: str = "") -> str:
    """A plain, friendly statement of when and where - no quizzing."""
    now = now or datetime.now()
    day = now.strftime("%A")
    # "21st of August" - built from plain ints, because the no-leading-zero
    # strftime codes are platform-specific and the wrong one crashes.
    date = f"{_ordinal(now.day)} of {now.strftime('%B')}"
    clock = friendly_clock(now)
    where = f" You are at {place}." if place else ""
    part = part_of_day(now)
    # "It is Friday the middle of the night" reads badly; "It is the middle of
    # the night, early on Friday" is how a person would actually say it.
    if part == "the middle of the night":
        return (f"It is the middle of the night, early on {day} the {date}, "
                f"about {clock}.{where}")
    return f"It is {day} {part}, the {date}, about {clock}.{where}"


def build_system_prompt(person_name: str = "friend",
                        caregiver_name: str = "",
                        place: str = "",
                        now: datetime | None = None,
                        memory: str = "",
                        people: str = "",
                        extra: str = "") -> str:
    """The full instruction set given to the language model each session."""
    caregiver_or_family = caregiver_name or "your family"
    prompt = CORE_PERSONA.format(person=person_name,
                                 caregiver_or_family=caregiver_or_family)
    prompt += "\n\n" + REMINDER_STYLE.format(person=person_name)
    prompt += f"\n\nRIGHT NOW: {orientation_line(now, place)}"
    if people:
        prompt += ("\n\nPEOPLE IN THEIR LIFE (use these names warmly, and say how "
                   "each person is related when you mention them): " + people)
    if memory:
        prompt += ("\n\nWHAT YOU KNOW ABOUT " + person_name.upper() +
                   " (from earlier days - bring these up gently, never as a "
                   "test): " + memory)
    if extra:
        prompt += "\n\n" + extra
    return prompt


def style_for(intent: str, person_name: str = "friend") -> str:
    """A short extra instruction for a particular kind of moment."""
    styles = {
        "reminder": REMINDER_STYLE.format(person=person_name),
        "orientation": ORIENTATION_STYLE,
        "distress": DISTRESS_STYLE,
        "reminiscence": REMINISCENCE_STYLE,
        "greeting": GREETING_STYLE.format(person=person_name),
    }
    return styles.get(intent, "")


# Words that suggest the person is frightened, lost or in distress.
DISTRESS_WORDS = (
    "scared", "afraid", "frightened", "terrified", "help me", "lost",
    "i don't know where", "i dont know where", "where am i", "who are you",
    "i want to go home", "get me out", "they took", "stealing", "hurt",
    "alone", "nobody", "crying", "panic", "can't breathe", "cant breathe",
)

# Asked as a question...
ORIENTATION_WORDS = (
    "what day", "which day", "what time", "what date", "what month",
    "what year", "where am i", "where are we", "is it morning",
    "is it night", "what's today", "whats today", "where is this",
    "what is this place", "what place is this",
)

# ...or said as a statement. People far more often say "I don't know where I
# am" than "where am I?", and that sentence deserves the answer just as much.
LOST_WORDS = (
    "i don't know where", "i dont know where", "i do not know where",
    "i don't know what day", "i dont know what day",
    "i don't know when", "i dont know when",
    "i'm lost", "im lost", "i am lost", "don't know this place",
    "dont know this place", "i don't recognise", "i dont recognise",
    "i don't recognize", "i dont recognize",
)


def needs_orientation(text: str) -> bool:
    """Should we tell them the day, the time and the place right now?

    True whether they asked outright or simply said they do not know - both
    are a person who would be steadied by being told.
    """
    low = (text or "").lower()
    return any(w in low for w in ORIENTATION_WORDS + LOST_WORDS)

REMINISCENCE_WORDS = (
    "when i was", "years ago", "my mother", "my father", "my husband",
    "my wife", "we used to", "back then", "in those days", "i remember",
)


def detect_intent(text: str) -> str:
    """A light touch - just enough to choose the right gentle style."""
    low = (text or "").lower()
    if any(w in low for w in DISTRESS_WORDS):
        return "distress"
    if any(w in low for w in ORIENTATION_WORDS):
        return "orientation"
    if any(w in low for w in REMINISCENCE_WORDS):
        return "reminiscence"
    return "conversation"
