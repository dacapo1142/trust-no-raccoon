#!/usr/bin/env python3
"""Check the host board with KiCad DRC, including parity with the schematic.

Run with any Python 3. It reads the current .kicad_pcb, so it stays valid after edits in KiCad:
    python3 tools/check_board.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
from check_lib import check_board  # noqa: E402

sys.exit(check_board(ROOT, "host"))
