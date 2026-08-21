# For the family

This page has no computing in it. It is about using the companion well.

## What to expect in the first week

The companion will feel repetitive to *you*. That is deliberate. It says the
same things in the same calm way because predictability is comforting when
memory is not reliable.

Start with **two or three reminders only**. Too many is worse than too few: it
becomes noise, and noise gets ignored. Add more once the first ones are working.

## Choosing reminders that work

Good reminders are **specific and physical**:

- "morning tablet — it's in the blue box on the kitchen table" ✓
- "take your medication" ✗ (which one? where?)

Good times are **anchored to the day's shape** — after breakfast, before the
news — rather than exact clock times, where you can choose.

Put the *where* in the note. Finding the thing is usually harder than
remembering to look for it.

## What the dashboard tells you, and what it doesn't

"Taken" means **the person told the companion they had taken it**. It is not
proof. Use it as a conversation-starter, not a record:

> "It looked like Tuesday was a bit muddled — how did it seem to you?"

"Missed" means nobody answered after three gentle offers. That might mean they
were out, asleep, or busy. It is a nudge to check, not an alarm.

The **worth a look** section shows moments where the person sounded frightened
or lost. If those cluster at a particular time of day — late afternoon is
common — that is worth mentioning to their doctor.

## Adding people

Add the people who visit, with the relationship and one detail:

```bash
care people add Sarah --relationship daughter --note "visits on Wednesdays"
```

The companion can then say "Sarah is your daughter — she usually comes on
Wednesdays", which settles a very common and very upsetting kind of worry.

## Things it will do that may surprise you

**It will not correct them.** If they say their husband is coming home, the
companion answers the feeling rather than the fact. This is ordinary dementia
care practice: correcting causes the grief to be discovered afresh, over and
over. If you would rather it were strictly literal, see the note in
[SAFETY.md](SAFETY.md) — it is one edit.

**It will not tell them someone has died.** It will hand that moment back to
you. Do it in person, in your own way, as often as it is needed.

**It will not quiz them.** No "do you remember what day it is?" — it simply
tells them.

**It brings memories back, gently.** A few times a day it offers back
something the person once said — "You told me you used to grow roses. I would
love to hear about that again." Notice the shape: the companion does the
remembering and hands the memory over; the person is never asked to produce
it. If it comes up too often or not often enough, `CARE_MEMORY_MINUTES` in
`.env` sets the pace (0 turns it off).

## When it is not going well

- **They find the voice startling.** Turn the volume down and use the `light`
  speech preset; the smaller voice is flatter and less attention-grabbing.
- **They talk to it constantly and it worries you.** That is usually a sign of
  loneliness rather than a problem with the companion. It is worth noticing.
- **They ignore it entirely.** Reduce to one reminder, at the time of day they
  are most alert. Try again in a fortnight.
- **They become distressed by it.** Turn it off. It is not for everyone, and
  that is a perfectly good outcome.

## Keep a backup

Copy `data/care.db` somewhere safe now and then. It is one file and contains
everything.

```bash
care today > ~/care-notes-$(date +%F).txt    # a plain daily note
```
