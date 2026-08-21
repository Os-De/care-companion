#!/usr/bin/env python3
"""Run Care Companion straight from this folder - nothing to install.

    python care.py setup
    python care.py talk

Every `care ...` command in the documentation works as `python care.py ...`.
This exists because pip, PATH and build tools are exactly the kind of hurdle
a family setting this up for someone should never have to clear.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from carecompanion.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
