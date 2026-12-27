"""
DE: Fenster in den sichtbaren Bildschirmbereich einpassen. Bei hoher
    Skalierung (z. B. 200 % unter Windows) ist der logische Bildschirm klein;
    feste Startgroessen wie 1300 x 750 oder eine gemerkte Geometrie von einem
    groesseren Bildschirm ragen dann ueber den Rand. Groesse auf
    availableGeometry() begrenzen und die Lage in den Bereich schieben.
EN: Fit windows into the visible screen area. At high scaling (e.g. 200 % on
    Windows) the logical screen is small; fixed start sizes like 1300 x 750 or
    a remembered geometry from a larger screen then reach beyond the edge.
    Clamp the size to availableGeometry() and move the position into it.
"""
from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget


def verfuegbarer_bereich(fenster: QWidget) -> QRect | None:
    """DE: availableGeometry des Bildschirms, auf dem das Fenster liegt (sonst Hauptbildschirm).
    EN: availableGeometry of the window's screen (else the primary screen)."""
    bildschirm = fenster.screen() or QGuiApplication.screenAt(fenster.geometry().center()) \
        or QGuiApplication.primaryScreen()
    return bildschirm.availableGeometry() if bildschirm is not None else None


def einpassen(fenster: QWidget) -> None:
    """DE: Groesse begrenzen (auch unter die Mindestgroesse, damit nichts ueber den Rand ragt)
        und das Fenster vollstaendig in den Bereich schieben.
    EN: clamp the size (even below the minimum size, so nothing reaches beyond the edge)
        and move the window fully into the area."""
    bereich = verfuegbarer_bereich(fenster)
    if bereich is None or bereich.isEmpty():
        return
    # DE: Fensterrahmen (Titelleiste) grob abziehen. EN: roughly subtract the frame (title bar).
    rahmen_b = max(0, fenster.frameGeometry().width() - fenster.geometry().width())
    rahmen_h = max(0, fenster.frameGeometry().height() - fenster.geometry().height())
    max_b = max(200, bereich.width() - rahmen_b)
    max_h = max(150, bereich.height() - rahmen_h)
    b = min(fenster.width(), max_b)
    h = min(fenster.height(), max_h)
    if fenster.minimumWidth() > max_b or fenster.minimumHeight() > max_h:
        fenster.setMinimumSize(min(fenster.minimumWidth(), max_b), min(fenster.minimumHeight(), max_h))
    if (b, h) != (fenster.width(), fenster.height()):
        fenster.resize(b, h)
    x = min(max(fenster.x(), bereich.left()), bereich.right() - b - rahmen_b + 1)
    y = min(max(fenster.y(), bereich.top()), bereich.bottom() - h - rahmen_h + 1)
    fenster.move(max(x, bereich.left()), max(y, bereich.top()))
