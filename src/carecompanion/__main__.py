"""Lets the companion run as `python -m carecompanion ...`.

This matters on Windows, where pip often installs `care.exe` into a Scripts
folder that is not on PATH. Rather than asking a tired family member to edit
environment variables, every command also works as:

    python -m carecompanion setup
"""
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
