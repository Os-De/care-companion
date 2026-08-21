# How it is put together

```
   the person
       |  speaks / types
       v
  +----------------------+        +--------------------------+
  |  interface           |        |  voice server (optional) |
  |  care talk / listen  |<------>|  listening + speaking     |
  |  dashboard           |        |  port 8765                |
  +----------+-----------+        +--------------------------+
             |
             v
  +----------------------+        +--------------------------+
  |  Companion           |------->|  brain                    |
  |  what to say, when   |        |  local / OpenAI /         |
  +----------+-----------+        |  Anthropic / offline      |
             |                    +--------------------------+
             v
  +----------------------+
  |  Store (SQLite)      |   reminders, people, journal, facts
  |  data/care.db        |
  +----------------------+
```

## The pieces

**`persona.py`** — every word about tone lives here: short sentences, no
quizzing, no correcting, and the rule that repetition is never punished. It is
the most important file in the project and the one to read first.

**`storage.py`** — one SQLite file. Reminders are recurring rules; each day
they are turned into *events*, so the record shows what actually happened
rather than what was supposed to. Also holds people, life facts and the day's
journal.

**`companion.py`** — the decision-maker. It has no audio and no interface,
which is why it can be tested completely. It:
- chooses a gentle style for the moment (distress, orientation, reminiscence),
- falls back to the offline brain the instant the model misbehaves,
- keeps the conversation history deliberately short so the model never notices
  a repeated question,
- reads "yes I took it" / "not now" and records it without pressing.

**`brains/`** — four interchangeable adapters behind one small interface.
`offline.py` needs no model at all and exists so the companion can never go
silent on someone who depends on it.

**`voice/client.py`** — moves audio to and from the speech server. It never
decides *what* to say; it asks the Companion. That is why speaking and typing
produce identical wording.

**`web/dashboard.py`** — one page from the standard library. Local by default,
escapes everything, no account, no cloud.

**`hardware.py`** — the VRAM arithmetic behind `care hardware`.

## Two design rules

**1. The important things must not depend on the model.**
Reminders, the date, the place and reassurance are computed in Python. If the
GPU is out of memory or the API key expired, they still work.

**2. Decisions live in one place.**
The Companion decides; the interfaces only carry sound and pixels. A new
interface (a tablet, a smart speaker, a phone) needs no new behaviour — and no
new opportunity to get the tone wrong.

## Adding an interface

```python
from carecompanion.companion import Companion

c = Companion()                 # settings come from .env
print(c.greeting())             # says hello, the day, what is coming

while True:
    said = get_input_somehow()
    print(c.hear(said))         # the reply
    nudge = c.tick()            # a reminder or check-in, or ""
    if nudge:
        print(nudge)
```

That is the entire API.
