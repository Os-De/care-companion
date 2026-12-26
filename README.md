# Care Companion

[![tests](https://github.com/Os-De/care-companion/actions/workflows/tests.yml/badge.svg)](https://github.com/Os-De/care-companion/actions/workflows/tests.yml)

A calm voice that remembers, for someone whose memory is fading.

Care Companion sits quietly on a computer at home and helps with the ordinary
shape of a day: the tablet at eight, lunch at half past twelve, the fact that
it is Tuesday and you are at home, and the daughter who is coming on Wednesday.
It answers the same question for the tenth time as warmly as the first, because
to the person asking, it *is* the first time.

It runs entirely on your own machine if you want it to. Nothing has to leave
the house.

> **Care Companion is not a medical device.** It does not give medical advice
> and must never be relied on as the only way someone takes their medicine.
> Please read [docs/SAFETY.md](docs/SAFETY.md) before using it with a real person.

---

## What it does

**Gentle reminders.** Medicines, meals, drinks, appointments, a walk. Said once,
kindly, with no pressure. If there is no answer it waits ten minutes and offers
again — at most three times, then it lets the matter go. It never nags.

**Patient answers.** "What day is it?" "Where am I?" "When is Sarah coming?"
Answered plainly, every time, with no hint that the question has been asked
before. No quizzes, no "don't you remember", no correcting.

**Comfort when it is needed.** If someone sounds frightened or lost, the
companion slows down, says they are safe, and — if they asked where they are —
tells them, gently, before anything else.

**It remembers FOR them, and brings it back warmly.** Things the person
mentions — the roses they grew, a daughter's name, the trade they worked —
are kept, and offered back a few times a day: *"You told me you used to grow
roses. I would love to hear about that again."* The memory is said for them,
never demanded from them. That is the difference between refreshing a memory
and testing one.

**A quiet record for the family.** A local web page shows what was taken, what
was left for later, and anything worth a look. No cloud account, no app.

**It keeps working when things break.** If the language model is down or the
internet is out, reminders, orientation and reassurance still work. Someone
depending on this must never be met with silence.

---

## Install

The quickest way needs nothing but Python (3.10 or newer):

```bash
git clone https://github.com/Os-De/care-companion
cd care-companion
python care.py setup
python care.py talk
```

`care.py` runs straight from the folder - no pip, no PATH, nothing to build.
(Downloaded a ZIP instead? Unzip it and run the same commands inside the
folder. On Linux and Mac, write `python3`.)

That is enough to use it as text. Setup asks a few friendly questions and
helps you add the first reminders.

If you would like the short `care` command as well:

```bash
pip install -e .
care setup
```

**If `care` is "not recognized" (common on Windows):** pip installed it into a
Scripts folder that is not on your PATH. You do not need to fix anything —
every command also works like this:

```bash
python -m carecompanion setup
python -m carecompanion talk
```

Use whichever works on your machine; they are the same program.

For a speaking companion you also need a voice server and a language model —
see [docs/SETUP.md](docs/SETUP.md), or the single-GPU walkthrough in
[docs/Start_12gb_vram.md](docs/Start_12gb_vram.md) if you have one 12 GB card.

---

## Using it

(Anywhere below, `care X` can be written `python -m carecompanion X`.)

```bash
care talk                  # a conversation you type
care listen                # a conversation you speak (needs a voice server)
care dashboard             # the family's page at http://127.0.0.1:8770
care today                 # what happened today
care doctor                # check every part and say what is wrong

care remind add "morning tablet" 08:00 --kind medication --note "in the blue box"
care remind add "walk with Sarah" 3pm --kind activity --days mon,wed,fri
care remind list
care people add Sarah --relationship daughter --note "visits on Wednesdays"
```

---

## Where it runs

You have three choices, and you can change your mind later by editing one line
in `.env`.

| | what you need | privacy | cost |
|---|---|---|---|
| **fully local** | a GPU (or a patient CPU) | nothing leaves the house | free |
| **API brain** | an OpenAI or Anthropic key | conversations go to that company | pennies a day |
| **no model at all** | nothing | complete | free |

The third is real, not a joke: with no language model, the companion still
gives reminders, tells the day and time, and reassures. It simply cannot chat.

Ask your own machine what it can do:

```bash
care hardware --gpus 12 6
```

It will tell you which model size fits, how much memory the listening and
speaking take, and how to split the work across two computers if you have them.
See [docs/HARDWARE.md](docs/HARDWARE.md) for the arithmetic.

---

## How it is put together

```
you speak  ->  voice server (listening + speaking)  ->  companion  ->  language model
                                                          |
                                                     care.db  (reminders, people,
                                                               the day's journal)
```

The companion decides *what* to say; the voice server only turns it into sound.
That is why the wording is identical whether the person is speaking or typing,
and why the whole thing can be tested without a microphone.

Full description: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## A note on the voice

The voice is deliberately plain: clear, unhurried, ordinary. It is not a
character and it does not imitate anyone. A familiar voice coming from a
machine can be distressing or misleading for someone who is confused, so the
companion always sounds like what it is — a kind, patient helper.

---

## Demo

A short video walkthrough is coming with the first release — see
[docs/DEMO.md](docs/DEMO.md) for the exact tour it follows, which is also the
quickest way to try every feature yourself. Every release ships with its full
test run captured in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Contributing

Two rules matter more than code quality here:

1. **Never punish repetition.** No feature may ever cause the companion to
   suggest a question has already been asked.
2. **Never guess about health.** No medical advice, no dosage talk, no symptom
   interpretation — always point at a real human.

Tests that protect these live in `tests/test_persona.py`. Please keep them
passing.

```bash
pip install -e ".[dev]"
pytest
```

---

## Licence

MIT — see [LICENSE](LICENSE). Please use it for someone who needs it.
