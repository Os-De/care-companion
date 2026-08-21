"""care - the command line for setting up and running the companion.

    care setup                    friendly first-time questions
    care remind add "tablet" 08:00 --kind medication --note "blue box"
    care remind list | remove 3
    care people add "Sarah" --relationship daughter
    care talk                     text conversation (works everywhere)
    care listen                   voice conversation (needs a speech server)
    care today                    what happened today, for the family
    care dashboard                a web page for the family (local only)
    care hardware --gpus 12 8     how much GPU memory this needs
    care doctor                   check everything is working
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime

from . import __version__
from .config import PROJECT_ROOT, Settings
from .storage import KINDS, Store, normalise_kind, normalise_time

# Answers to "anything to add?" that mean "nothing", not a note saying "no".
_NO_NOTES = {"no", "none", "nothing", "nope", "na", "n/a", "-", "nil",
             "no thanks", "no thank you"}


def _store(settings: Settings) -> Store:
    return Store(settings.db_path)


# --------------------------------------------------------------------- setup
def cmd_setup(args, settings: Settings) -> int:
    print("Care Companion - first time setup\n")
    person = input("Who is this companion for? (first name): ").strip() or "friend"
    caregiver = input("Your name (the family member or carer): ").strip()
    place = input("Where do they live? (e.g. home, Rosewood House): ").strip() or "home"

    print("\nWhich brain should do the talking?")
    print("  1. local     - a model server on this computer (private; see docs/HARDWARE.md)")
    print("  2. openai    - the OpenAI API (needs an API key)")
    print("  3. anthropic - the Anthropic API (needs an API key)")
    print("  4. offline   - no language model: reminders, orientation and")
    print("                 comfort still work, on any machine")
    raw = input("Choose 1-4 [1]: ").strip().lower()
    brain = {"1": "local", "2": "openai", "3": "anthropic", "4": "offline"}.get(
        raw, raw if raw in ("local", "openai", "anthropic", "offline") else "local")

    lines = [f"CARE_PERSON_NAME={person}", f"CARE_CAREGIVER_NAME={caregiver}",
             f"CARE_PLACE={place}", f"CARE_BRAIN={brain}"]
    if brain == "local":
        lines.append("CARE_BRAIN_URL=http://127.0.0.1:8080/v1")
    elif brain in ("openai", "anthropic"):
        key_name = "OPENAI_API_KEY" if brain == "openai" else "ANTHROPIC_API_KEY"
        key = input(f"Paste the {key_name} (or press Enter to add it to "
                    ".env later): ").strip()
        if key:
            lines.append(f"{key_name}={key}")
        else:
            print(f"  (fine - open .env later and add:  {key_name}=your-key)")

    env = PROJECT_ROOT / ".env"
    # Replace exactly the keys we are writing (plus a stale CARE_BRAIN_URL if
    # the brain changed) and keep every other line the family added by hand.
    drop = {k.split("=", 1)[0] for k in lines} | {"CARE_BRAIN_URL"}
    existing = env.read_text(encoding="utf-8") if env.exists() else ""
    keep = [ln for ln in existing.splitlines()
            if ln.strip() and ln.split("=", 1)[0].strip() not in drop]
    env.parent.mkdir(parents=True, exist_ok=True)
    env.write_text("\n".join(keep + lines) + "\n", encoding="utf-8")
    print(f"\nSaved to {env}")

    store = _store(settings)
    print("\nLet's add the first reminders. Press Enter on an empty line to stop.")
    while True:
        title = input("  what to remind (e.g. morning tablet): ").strip()
        if not title:
            break
        when = input("  at what time (e.g. 8:00 or 7pm): ").strip() or "09:00"
        kind = normalise_kind(input(
            "  what kind (medication, meal, drink, appointment, activity, "
            "rest): ").strip())
        note = input("  anything to add (e.g. it's in the blue box): ").strip()
        if note.lower().strip(".!? ") in _NO_NOTES:
            note = ""
        store.add_reminder(title, when, kind, "daily", note)
        print(f"  added - {title} at {normalise_time(when)}, kind: {kind}.\n")
    print("Done. Start talking with:   care talk")
    print("  (or, with no install:     python care.py talk)")
    store.close()
    return 0


# ------------------------------------------------------------------ reminders
def cmd_remind(args, settings: Settings) -> int:
    store = _store(settings)
    try:
        if args.action == "add":
            kind = normalise_kind(args.kind)
            rid = store.add_reminder(args.title, args.at, kind, args.days,
                                     args.note or "")
            print(f"added reminder {rid}: {args.title} at "
                  f"{normalise_time(args.at)} ({kind}, {args.days})")
        elif args.action == "list":
            rows = store.list_reminders(active_only=False)
            if not rows:
                print("no reminders yet - add one with:  care remind add \"tablet\" 08:00")
            for r in rows:
                mark = " " if r.active else "(off) "
                note = f"  - {r.note}" if r.note else ""
                print(f"  {r.id:>3} {mark}{r.at_time}  {r.title:<28} "
                      f"{r.kind:<12}{r.days}{note}")
        elif args.action == "remove":
            store.delete_reminder(int(args.title))
            print(f"removed reminder {args.title}")
        elif args.action in ("on", "off"):
            store.set_reminder_active(int(args.title), args.action == "on")
            print(f"reminder {args.title} turned {args.action}")
    finally:
        store.close()
    return 0


def cmd_people(args, settings: Settings) -> int:
    store = _store(settings)
    try:
        if args.action == "add":
            store.add_person(args.name, args.relationship or "", args.note or "",
                             args.phone or "")
            print(f"added {args.name}")
        else:
            people = store.list_people()
            if not people:
                print("nobody added yet - try:  care people add Sarah "
                      "--relationship daughter")
            for p in people:
                print(f"  {p['name']:<18}{p['relationship']:<14}{p['note']}")
    finally:
        store.close()
    return 0


# ----------------------------------------------------------------- talk/listen
def cmd_talk(args, settings: Settings) -> int:
    from .companion import Companion

    store = _store(settings)
    companion = Companion(settings, store, place=args.place)
    print(f"({companion.brain.name}; type 'bye' to finish)\n")
    print("companion:", companion.greeting())
    try:
        while True:
            try:
                said = input("\n" + settings.care.person_name + ": ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if said.lower() in ("bye", "goodbye", "quit", "exit"):
                print("\ncompanion: Goodbye for now. I am here whenever you need me.")
                break
            reply = companion.hear(said)
            print("\ncompanion:", reply)
            nudge = companion.tick()
            if nudge:
                print("\ncompanion:", nudge)
    finally:
        store.close()
    return 0


def cmd_listen(args, settings: Settings) -> int:
    import asyncio

    from .companion import Companion
    from .voice.client import VoiceLoop, voice_available

    ok, why = voice_available()
    if not ok:
        print(f"Voice is not available: {why}")
        print("You can still use:  care talk")
        return 2
    store = _store(settings)
    companion = Companion(settings, store, place=args.place)

    def show(who, text):
        stamp = datetime.now().strftime("%H:%M")
        print(f"[{stamp}] {who:>9}: {text}")

    loop = VoiceLoop(companion, settings.voice.host, settings.voice.port,
                     settings.voice.speaker, on_text=show)
    print(f"Listening. Speak normally. Ctrl+C to stop.\n"
          f"(voice server {settings.voice.host}:{settings.voice.port}, "
          f"brain {companion.brain.name})\n")
    try:
        asyncio.run(loop.run(settings.voice.input_device, settings.voice.output_device))
    except KeyboardInterrupt:
        loop.stop()
    finally:
        store.close()
    return 0


# --------------------------------------------------------------------- report
def cmd_today(args, settings: Settings) -> int:
    store = _store(settings)
    try:
        day = date.fromisoformat(args.date) if args.date else date.today()
        rep = store.day_report(day)
        print(f"\n{settings.care.person_name}'s day - {rep['date']}")
        print("=" * 46)
        if not rep["reminders"]:
            print("  no reminders were scheduled")
        for e in rep["reminders"]:
            when = e["due_at"][11:16]
            mark = {"done": "[done]", "declined": "[left]", "missed": "[missed]",
                    "pending": "[waiting]"}.get(e["status"], "[?]")
            print(f"  {when}  {mark:<10}{e['title']}")
        c = rep["counts"]
        print(f"\n  taken {c['done']}   left for later {c['declined']}   "
              f"missed {c['missed']}")
        print(f"  conversations: {rep['exchanges']} exchanges")
        if rep["alerts"]:
            print("\n  worth a look:")
            for a in rep["alerts"]:
                print(f"    {a['ts'][11:16]}  {a['text']}")
        print()
    finally:
        store.close()
    return 0


def cmd_dashboard(args, settings: Settings) -> int:
    from .web.dashboard import serve

    if args.host not in ("127.0.0.1", "localhost") and not args.i_understand:
        print("Refusing to listen on", args.host, "without --i-understand.")
        print("This page shows private health information and has no password.")
        print("Only open it beyond this computer on a network you trust.")
        return 2
    serve(args.host, args.port, settings)
    return 0


def cmd_hardware(args, settings: Settings) -> int:
    from .hardware import report

    gpus = [float(g) for g in (args.gpus or [])]
    print(report(gpus, args.preset, args.quant, args.ctx))
    return 0


def cmd_doctor(args, settings: Settings) -> int:
    """Check every part, and say plainly what to do about anything broken."""
    from .brains import make_brain
    from .voice.client import voice_available

    ok = True
    print("Care Companion check\n" + "=" * 30)
    print(f"version      {__version__}")
    print(f"data folder  {settings.data_dir}", end="")
    print("  [ok]" if settings.data_dir.exists() else "  [missing]")

    store = _store(settings)
    n_rem = len(store.list_reminders(active_only=False))
    n_ppl = len(store.list_people())
    print(f"database     {settings.db_path.name}  "
          f"({n_rem} reminders, {n_ppl} people)  [ok]")
    store.close()

    brain = make_brain(settings)
    healthy = brain.healthy()
    print(f"brain        {brain.name}  " + ("[ok]" if healthy else "[not reachable]"))
    if not healthy:
        ok = False
        if settings.brain.provider == "local":
            print("             -> start a local model server, or set "
                  "CARE_BRAIN=openai / anthropic in .env")
        else:
            print("             -> check the API key in .env")
        print("             -> reminders and orientation still work without it")

    vok, why = voice_available()
    print("voice        " + ("[ok]" if vok else f"[text only] {why}"))
    if settings.voice.enabled:
        import socket
        target = (settings.voice.host, settings.voice.port)
        try:
            with socket.create_connection(target, timeout=2):
                print(f"voice server {target[0]}:{target[1]}  [reachable]")
        except OSError:
            print(f"voice server {target[0]}:{target[1]}  [not running]")
            print("             -> start it: scripts/start_voice_server.sh "
                  "(WSL/Linux) or .ps1 (Windows)")
            print("             -> text mode needs no server:  care talk")
    print("\n" + ("Everything essential is working." if ok else
                  "The companion will still run - see the notes above."))
    return 0


# ----------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="care", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"care {__version__}")
    sub = p.add_subparsers(dest="command")

    sub.add_parser("setup", help="friendly first-time setup")

    r = sub.add_parser("remind", help="add or list reminders")
    r.add_argument("action", choices=["add", "list", "remove", "on", "off"])
    r.add_argument("title", nargs="?", default="", help="text, or id for remove/on/off")
    r.add_argument("at", nargs="?", default="09:00", help="time, e.g. 08:00 or 7pm")
    r.add_argument("--kind", default="other",
                   help=", ".join(KINDS) + " - or any close word "
                        "(pill, lunch, tea, walk, nap...)")
    r.add_argument("--days", default="daily", help="'daily' or 'mon,wed,fri'")
    r.add_argument("--note", default="", help="a helpful detail, e.g. 'blue box'")

    pe = sub.add_parser("people", help="who is in their life")
    pe.add_argument("action", choices=["add", "list"])
    pe.add_argument("name", nargs="?", default="")
    pe.add_argument("--relationship", default="")
    pe.add_argument("--note", default="")
    pe.add_argument("--phone", default="")

    t = sub.add_parser("talk", help="text conversation")
    t.add_argument("--place", default=None,
                   help="where they are (default: the place saved at setup)")
    ln = sub.add_parser("listen", help="voice conversation")
    ln.add_argument("--place", default=None,
                    help="where they are (default: the place saved at setup)")

    d = sub.add_parser("today", help="what happened today")
    d.add_argument("--date", default="", help="YYYY-MM-DD (default: today)")

    w = sub.add_parser("dashboard", help="web page for the family")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8770)
    w.add_argument("--i-understand", action="store_true",
                   help="allow a non-local host (shows private information)")

    h = sub.add_parser("hardware", help="how much GPU memory is needed")
    h.add_argument("--gpus", nargs="*", help="GB of each card, e.g. --gpus 12 8")
    h.add_argument("--preset", default="balanced",
                   choices=["text-only", "light", "balanced", "best-voice"])
    h.add_argument("--quant", default="Q4_K_M")
    h.add_argument("--ctx", type=int, default=8192)

    sub.add_parser("doctor", help="check that everything works")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    settings = Settings.load()
    handlers = {"setup": cmd_setup, "remind": cmd_remind, "people": cmd_people,
                "talk": cmd_talk, "listen": cmd_listen, "today": cmd_today,
                "dashboard": cmd_dashboard, "hardware": cmd_hardware,
                "doctor": cmd_doctor}
    return handlers[args.command](args, settings)


if __name__ == "__main__":
    sys.exit(main())
