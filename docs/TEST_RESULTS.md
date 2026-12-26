# Test results

Latest full run: **21 August 2026**, Linux, Python 3.11 — after the Windows
first-run fixes and the memory-lane feature.

```
$ python -m pytest tests/
121 passed in 5.49s

$ python -m ruff check src tests care.py
All checks passed!
```

| File | Tests | What it protects |
|---|---|---|
| tests/test_storage.py | 21 | reminders, events, kind & time normalising, journal, migration |
| tests/test_companion.py | 19 | gentle repetition, yes/no reading, quiet hours, offline fallback |
| tests/test_first_run.py | 14 | the real first-run transcripts: Windows date crash, "meal and rest", note "no", CARE_PLACE, zero-install `care.py` |
| tests/test_persona.py | 11 | the dignity rules: never quiz, never "you already asked" |
| tests/test_brains.py | 10 | local / OpenAI / Anthropic / offline brains and their fallbacks |
| tests/test_hardware.py | 10 | VRAM arithmetic and multi-GPU splitting |
| tests/test_memory_lane.py | 10 | memories offered back warmly, a few times a day, never as a test |
| tests/test_cli.py | 9 | every command runs; dashboard refuses non-local hosts |
| tests/test_dashboard.py | 7 | the family page, HTML-escaped |
| tests/test_voice_and_config.py | 7 | settings loading; voice degrades to text, never to silence |
| tests/test_integration.py | 3 | a full simulated day, morning to night |

## Verified installs

Each of these was run in a clean environment before release:

```
pip install -e .            -> care 1.1.0          (editable / source checkout)
pip install .               -> care 1.1.0          (site-packages; data goes to ~/.care-companion, never into Python's folders)
python care.py --version    -> care 1.1.0          (no install at all - no pip, no PATH)
```

Also covered by tests: the Ubuntu 22.04 / WSL first run (old pip, and the
misleading `apt install care` suggestion - see docs/SETUP.md), and the
Windows Python 3.14 first run that crashed v1.0.0 (`%-d` strftime), now
impossible by regression test.

## A real first run, captured

`python care.py setup`, answered exactly as a family member typed them in
testing - including the answers that used to be mishandled:

```
Who is this companion for? (first name): Oscar
Your name (the family member or carer): Mona
Where do they live? (e.g. home, Rosewood House): 12 example street
Which brain should do the talking?  [4 = offline]
  what to remind: morning tablet
  at what time: 8                       ->  added - morning tablet at 08:00,
  what kind: pill                           kind: medication.
  anything to add: its in the blue box
```

`python care.py talk`, same evening (offline brain - no model running):

```
companion: Hello Oscar. It is the middle of the night, early on Friday the
           21st of August, about 3:56. You are at 12 example street. Later on,
           there's morning tablet at 8:00.

Oscar: what day is it
companion: It is the middle of the night, early on Friday the 21st of August,
           about 3:56. You are at 12 example street.

Oscar: I used to grow roses in the garden
companion: It's nice to talk with you. Tell me more about that.

Oscar: i dont know where i am
companion: You are safe, and I am here with you. Take your time. It is the
           middle of the night, early on Friday the 21st of August, about
           3:56. You are at 12 example street.
```

And the next conversation opened with the memory lane doing its work:

```
companion: Hello Oscar. It is the middle of the night, early on Friday the
           21st of August, about 3:56. You are at 12 example street.
           Last time we spoke, you told me you used to grow roses in the
           garden - I have not forgotten. Later on, there's morning tablet
           at 8:00.
```

## Not covered by automated tests

Spoken conversation end-to-end (microphone -> speech server -> companion ->
speaker) needs real audio hardware and a GPU, so it is exercised manually:
the protocol client is unit-tested, and the live path is verified on an
RTX 3080 Ti before each release with `scripts/start_voice_server.sh` +
`care listen`.
