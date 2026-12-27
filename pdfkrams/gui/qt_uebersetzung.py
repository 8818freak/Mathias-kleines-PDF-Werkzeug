"""
DE: Qt-eigene Uebersetzung (qtbase_<sprache>.qm) laden, damit Qt-Standardtexte
    -- vor allem die Dateidialoge unter Windows („Suchen in“, „Auswählen“,
    „Abbrechen“) -- in der Programmsprache erscheinen. Gesucht wird im
    Qt-Uebersetzungsordner (QLibraryInfo) und, fuer PyInstaller-Pakete, im
    mitgelieferten PySide6/Qt/translations. Englisch braucht nichts (Qt ist
    von Haus aus englisch).
EN: Load Qt's own translation (qtbase_<language>.qm) so Qt standard texts --
    above all the file dialogs on Windows ("Look in", "Choose", "Cancel") --
    appear in the program language. Looks in Qt's translations folder
    (QLibraryInfo) and, for PyInstaller bundles, in the bundled
    PySide6/Qt/translations. English needs nothing (Qt is English by default).
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QTranslator


def uebersetzungsordner() -> list[Path]:
    """DE: Moegliche Ordner mit qtbase_*.qm, in Suchreihenfolge.
    EN: possible folders containing qtbase_*.qm, in search order."""
    ordner = [Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))]
    basis = getattr(sys, "_MEIPASS", None)
    if basis:
        ordner.append(Path(basis) / "PySide6" / "Qt" / "translations")
        ordner.append(Path(basis) / "PySide6" / "translations")
    try:
        import PySide6
        ordner.append(Path(PySide6.__file__).parent / "Qt" / "translations")
    except Exception:  # noqa: BLE001
        pass
    return ordner


def qt_uebersetzung_laden(app: QCoreApplication, sprache: str) -> QTranslator | None:
    """DE: qtbase_<sprache> installieren; liefert den Uebersetzer oder None
        (Englisch oder nicht gefunden).
    EN: install qtbase_<language>; returns the translator or None (English or
        not found)."""
    if not sprache or sprache.startswith("en"):
        return None
    for ordner in uebersetzungsordner():
        uebersetzer = QTranslator(app)
        if uebersetzer.load(f"qtbase_{sprache}", str(ordner)):
            app.installTranslator(uebersetzer)
            return uebersetzer
    return None
