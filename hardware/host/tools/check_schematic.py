#!/usr/bin/env python3
"""Check the schematic against generator intent and footprints.

Run with any Python 3 after generate_schematic.py:
    python3 tools/check_schematic.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
from check_lib import check  # noqa: E402

sys.exit(check(ROOT, "host", os.path.join(HERE, "schematic_intent.json"), []))
