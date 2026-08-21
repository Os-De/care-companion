# The two-minute tour

This is the walkthrough the demo video follows. It is also the fastest way
to feel what the project is for - each stop shows one rule of dementia care,
working.

Before filming/starting, from the project folder:

```
python care.py setup        # answer the friendly questions, add one reminder
python care.py talk
```

(`python3` on Linux/Mac. With voice running, `python care.py listen` makes
this same tour spoken aloud.)

## Stop 1 - it answers, it never quizzes

Type: `what day is it`

> It is Friday morning, the 21st of August, about 9:00. You are at home.

Plain, warm, no "don't you remember?".

## Stop 2 - asking again is always safe

Type the same question again, twice.

Every answer comes back whole and kind, with no "you already asked me that".
For someone whose short-term memory is failing, every asking is the first
asking - this is the single most important behaviour in the project.

## Stop 3 - being lost gets an answer AND comfort

Type: `i don't know where i am`

> You are safe. I am right here with you. It is Friday morning... You are at home.

Reassurance first, then the facts - because being frightened and disoriented
at once is worse than either alone.

## Stop 4 - it notices, and it remembers FOR them

Type: `I used to grow roses in the garden`

Carry on talking. In a later quiet moment (or the next greeting) the
companion offers it back:

> Oscar, you told me you used to grow roses in the garden. I would love to
> hear about that again.

The companion does the remembering and hands the memory over - the person is
never asked to produce it.

## Stop 5 - a reminder, and "no" is respected

When the reminder you added comes due:

> Oscar, it's time for your morning tablet. It's in the blue box.

Type: `not now`

> That's all right. No hurry at all.

It offers again after ten minutes, at most three times, then lets it go.

## Stop 6 - the family's page

```
python care.py dashboard
```

Open http://127.0.0.1:8770 - what was taken, what was left, anything worth a
look. Local only; no cloud, no account.

## Stop 7 - nothing essential ever goes silent

```
python care.py doctor
```

Stop the model server mid-conversation if you like: reminders, orientation
and comfort keep working from the built-in offline voice.
