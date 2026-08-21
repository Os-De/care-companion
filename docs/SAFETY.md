# Safety — please read this first

Care Companion is a **helper**, not a carer and not a medical device. It has
not been tested clinically, it is not certified anywhere, and it must never be
the only thing standing between a person and a missed medicine.

## What it must never be used for

- **As the only medication system.** Use it alongside a pill organiser, a
  pharmacy blister pack, or a person. A computer can crash, a speaker can be
  unplugged, a power cut can happen at eight in the morning.
- **As a substitute for supervision** of anyone who cannot safely be alone.
- **For medical questions.** The companion is instructed to refuse them and to
  point at the family or the doctor. Do not try to make it do otherwise.
- **In an emergency.** It cannot call for help. Keep a real alarm, a phone, or
  a neighbour.

## What we deliberately built in

**It never diagnoses or advises.** The system prompt forbids medical advice,
dose talk and symptom interpretation, and redirects to a named human. There is
a test for this (`test_prompt_refuses_medical_advice`).

**It never says a medicine was taken when it does not know.** "Taken" is
recorded only when the person says so. The family's page shows *what the person
said*, not what happened. A reminder marked "taken" means "they told the
companion they had taken it".

**It never nags.** Three gentle offers, spaced ten minutes apart, then it stops
and records the reminder as missed for the family to see. Pestering someone with
dementia causes distress and can cause a double dose.

**It goes quiet at night.** Quiet hours (default 21:00–07:00) stop reminders
and check-ins. Set them in `.env`.

**It keeps working when the model does not.** Reminders, time, date, place and
reassurance never depend on a language model being reachable.

## About truth and gentleness

The companion is instructed not to argue with someone about small inaccuracies,
and not to announce a death to a person asking for someone who has died. This
is ordinary practice in dementia care: correcting causes fresh grief, over and
over, with no lasting learning. **It is not instructed to invent things.** It
answers the feeling and hands the moment to a human.

Different families take different views on this. If you want the companion to
be strictly literal, edit the two lines in `src/carecompanion/persona.py` under
`NEVER TEST OR CORRECT`. It is your decision to make, not ours.

## Privacy

Everything lives in one file, `data/care.db`, on your machine. Conversations,
reminders, names and the day's journal never leave the computer **unless** you
set `CARE_BRAIN=openai` or `CARE_BRAIN=anthropic`, in which case what is said is
sent to that company for the reply. Choose deliberately, and tell the family.

The dashboard binds to `127.0.0.1` and refuses any other address without an
explicit `--i-understand` flag, because it shows private health information and
has no password.

Recordings are not kept. Audio is turned into text and the audio is discarded.

## Consent

Tell the person that the companion is there, in words they can take in, more
than once. If they ask you to switch it off, switch it off.

## If you find a safety problem

Please open an issue marked **safety** — those come first.
