"""
DE: Einziger Weg zu mitgelieferten Dateien (Uebersetzungen, Logos, Hilfe).
    Im PyInstaller-Paket ist `__file__` des Startskripts `_MEIPASS/main.py`
    (nicht `_MEIPASS/pdfkrams/main.py`) -- `Path(__file__).parent` zeigte
    dort ins Leere: englische Oberflaeche und Fenstersymbol fehlten (Windows-
    exe und Mac-.app). Die Daten liegen per --add-data unter
    `_MEIPASS/pdfkrams/...`.
EN: Single way to bundled files (translations, logos, help). In a
    PyInstaller bundle the start script's `__file__` is `_MEIPASS/main.py`
    (not `_MEIPASS/pdfkrams/main.py`) -- `Path(__file__).parent` pointed
    nowhere there: English UI and window icon were missing (Windows exe and
    Mac .app). The data lives under `_MEIPASS/pdfkrams/...` via --add-data.
"""
from __future__ import annotations

import sys
from pathlib import Path


def paket_ordner() -> Path:
    """DE: Ordner des Pakets `pdfkrams` (Quellcode oder PyInstaller-Paket).
    EN: folder of the `pdfkrams` package (source or PyInstaller bundle)."""
    basis = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and basis:
        return Path(basis) / "pdfkrams"
    return Path(__file__).resolve().parent


def ressource(*teile: str) -> Path:
    """DE: Pfad einer mitgelieferten Datei, z. B. ressource("logo", "x.png").
    EN: path of a bundled file, e.g. ressource("logo", "x.png")."""
    return paket_ordner().joinpath(*teile)
