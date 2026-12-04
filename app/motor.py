"""Puente hacia el motor de revisión (prototipo/revisar_docx.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "prototipo"))

import revisar_docx as rv  # noqa: E402,F401
