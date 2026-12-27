"""
DE: Kurze, nicht-modale Einblendungen ("Toasts") statt Meldungsfenstern zum
    Wegklicken (seit 2.0). Reine Erfolgs- und Infomeldungen (nach Anwenden,
    Speichern, Export ...) erscheinen unten im Programmfenster, verschwinden
    nach einigen Sekunden von selbst und lassen sich per Klick schliessen.
    Mehrere Meldungen stapeln sich (die neueste unten, hoechstens vier).
    Zusaetzlich landet jede Meldung kurz in der Statusleiste des
    Hauptfensters, falls vorhanden.

    Klickbare Dialoge (QMessageBox) bleiben NUR fuer Entscheidungsfragen,
    ungesicherte Aenderungen, Ueberschreiben/Loeschen, Aktionen direkt auf
    Originalen und echte Fehler.

    `hinweis(parent, titel, text, art=None)` hat bewusst dieselbe
    Reihenfolge wie QMessageBox.information(parent, titel, text), damit
    Aufrufstellen einfach umgestellt werden koennen.

EN: Short, non-modal overlays ("toasts") instead of message boxes that must
    be clicked away (since 2.0). Plain success and info messages (after
    apply, save, export ...) appear at the bottom of the program window,
    disappear on their own after a few seconds and can be closed by a
    click. Several messages stack (newest at the bottom, at most four).
    Each message is also shown briefly in the main window's status bar, if
    there is one.

    Clickable dialogs (QMessageBox) remain ONLY for decisions, unsaved
    changes, overwriting/deleting, actions directly on originals and real
    errors.

    `hinweis(parent, titel, text, art=None)` deliberately has the same
    argument order as QMessageBox.information(parent, title, text), so call
    sites can be switched over easily.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

# DE: Arten: Erfolg (gruen, Haken), Hinweis (blau, i), Warnung (orange, !).
#     Neben der Farbe immer ein Symbol -- nicht nur ueber Farbe erkennbar.
# EN: Kinds: success (green, tick), info (blue, i), warning (orange, !).
#     Besides the colour always a symbol -- not recognisable by colour alone.
ERFOLG = "erfolg"
HINWEIS = "hinweis"
WARNUNG = "warnung"

_STIL = {
    ERFOLG: ("✓", "#2e7d32"),
    HINWEIS: ("i", "#1565c0"),
    WARNUNG: ("!", "#e65100"),
}

# DE: Titel, die eine Erfolgsmeldung kennzeichnen (DE und EN, da die Titel
#     bereits uebersetzt ankommen).
# EN: Titles marking a success message (DE and EN, since titles arrive
#     already translated).
_ERFOLGS_TITEL = {
    "fertig", "gespeichert", "erledigt", "exportiert", "übernommen", "erfolgreich", "geschützt",
    "done", "saved", "finished", "exported", "applied", "success", "successful", "protected",
}

_MAX_GLEICHZEITIG = 4

# DE: Rueckrufe (titel, text, art) fuer Tests, die Meldungen mitschneiden.
# EN: Callbacks (title, text, kind) for tests recording messages.
BEOBACHTER: list = []


def _art_aus_titel(titel: str) -> str:
    return ERFOLG if titel.strip().rstrip(".!").lower() in _ERFOLGS_TITEL else HINWEIS


def _zielfenster(parent: QWidget | None) -> QWidget | None:
    """DE: Fenster, in dem eingeblendet wird: das Hauptfenster, nicht ein
        Dialog, der sich womoeglich gleich schliesst (z. B. Umbenennen).
    EN: Window to show the overlay in: the main window, not a dialog that
        may be about to close (e.g. rename)."""
    if parent is None:
        return None
    fenster = parent.window()
    while isinstance(fenster, QDialog) and fenster.parentWidget() is not None:
        fenster = fenster.parentWidget().window()
    return fenster


class _Einblendung(QFrame):
    """DE: Eine einzelne Einblendung; schliesst sich per Zeitgeber oder Klick.
    EN: A single overlay; closes via timer or click."""

    def __init__(self, fenster: QWidget, text: str, art: str, dauer_ms: int,
                 titel: str = "") -> None:
        super().__init__(fenster)
        symbol, farbe = _STIL.get(art, _STIL[HINWEIS])
        self.setObjectName("pdfwzEinblendung")
        self.setStyleSheet(
            f"#pdfwzEinblendung {{ background: rgba(32, 32, 32, 235); border: 2px solid {farbe};"
            f" border-radius: 8px; }} QLabel {{ color: white; background: transparent; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.tr("Klicken zum Schließen"))
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(10, 6, 12, 6)
        marke = QLabel(symbol)
        marke.setAlignment(Qt.AlignmentFlag.AlignCenter)
        marke.setFixedSize(22, 22)
        marke.setStyleSheet(f"background: {farbe}; color: white; border-radius: 11px; font-weight: bold;")
        zeile.addWidget(marke)
        # DE: Optional eine fette Ueberschrift ueber dem Text (z. B. Warnungen).
        # EN: optionally a bold heading above the text (e.g. warnings).
        spalte = QVBoxLayout()
        spalte.setSpacing(2)
        self.titel_label = None
        if titel:
            self.titel_label = QLabel(titel)
            self.titel_label.setTextFormat(Qt.TextFormat.PlainText)
            self.titel_label.setStyleSheet("font-weight: bold;")
            self.titel_label.setWordWrap(True)
            self.titel_label.setMaximumWidth(560)
            spalte.addWidget(self.titel_label)
        self.text_label = QLabel(text)
        self.text_label.setWordWrap(True)
        self.text_label.setMaximumWidth(560)
        spalte.addWidget(self.text_label)
        zeile.addLayout(spalte)
        self.art = art
        self._zeitgeber = QTimer(self)
        self._zeitgeber.setSingleShot(True)
        self._zeitgeber.timeout.connect(self.schliessen)
        self._zeitgeber.start(dauer_ms)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.schliessen()

    def schliessen(self) -> None:
        stapel = _Stapel.fuer(self.parentWidget())
        self.hide()
        self.deleteLater()
        if stapel is not None:
            stapel.entfernen(self)


class _Stapel(QObject):
    """DE: Verwaltet die Einblendungen eines Fensters und ordnet sie unten
        mittig an (auch nach Groessenaenderung des Fensters).
    EN: Manages a window's overlays and arranges them at the bottom centre
        (also after the window is resized)."""

    def __init__(self, fenster: QWidget) -> None:
        super().__init__(fenster)
        self.setObjectName("pdfwzEinblendungsStapel")
        self.fenster = fenster
        self.eintraege: list[_Einblendung] = []
        fenster.installEventFilter(self)

    @staticmethod
    def fuer(fenster: QWidget | None, anlegen: bool = False) -> "_Stapel | None":
        if fenster is None:
            return None
        stapel = fenster.findChild(_Stapel, "pdfwzEinblendungsStapel", Qt.FindChildOption.FindDirectChildrenOnly)
        if stapel is None and anlegen:
            stapel = _Stapel(fenster)
        return stapel

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.fenster and event.type() == QEvent.Type.Resize:
            self.anordnen()
        return False

    def hinzufuegen(self, eintrag: _Einblendung) -> None:
        # DE: Gleiche Meldung nicht doppelt stapeln -- alte ersetzen.
        # EN: Don't stack the same message twice -- replace the old one.
        for alt in list(self.eintraege):
            if alt.text_label.text() == eintrag.text_label.text():
                alt.schliessen()
        self.eintraege.append(eintrag)
        while len(self.eintraege) > _MAX_GLEICHZEITIG:
            self.eintraege[0].schliessen()
        eintrag.show()
        eintrag.raise_()
        self.anordnen()

    def entfernen(self, eintrag: _Einblendung) -> None:
        if eintrag in self.eintraege:
            self.eintraege.remove(eintrag)
        self.anordnen()

    def anordnen(self) -> None:
        unten = self.fenster.height() - 16
        if isinstance(self.fenster, QMainWindow) and self.fenster.statusBar().isVisible():
            unten -= self.fenster.statusBar().height()
        for eintrag in reversed(self.eintraege):
            eintrag.adjustSize()
            breite, hoehe = eintrag.width(), eintrag.height()
            eintrag.move(max(8, (self.fenster.width() - breite) // 2), unten - hoehe)
            unten -= hoehe + 8


def hinweis(parent: QWidget | None, titel: str, text: str = "", art: str | None = None,
            dauer_ms: int | None = None, titel_zeigen: bool = False) -> None:
    """DE: Meldung kurz im Programmfenster einblenden (nicht-modal). `art`:
        ERFOLG/HINWEIS/WARNUNG; ohne Angabe aus dem Titel abgeleitet
        ("Fertig", "Gespeichert" ... = Erfolg, sonst Hinweis). Anzeigedauer
        richtet sich nach der Textlaenge (4-12 s).
    EN: Briefly show a message in the program window (non-modal). `art`:
        ERFOLG/HINWEIS/WARNUNG; derived from the title if not given ("Done",
        "Saved" ... = success, otherwise info). Display time depends on the
        text length (4-12 s).
    DE: `titel_zeigen`: Titel als fette Ueberschrift mit einblenden (sonst nur der Text).
    EN: `titel_zeigen`: also show the title as a bold heading (otherwise only the text)."""
    art = art or _art_aus_titel(titel)
    inhalt = text.strip() or titel
    for beobachter in list(BEOBACHTER):
        beobachter(titel, inhalt, art)
    if os.environ.get("PDFKRAMS_MELDUNGEN_ALS_DIALOG"):
        # DE: Nur fuer die aelteren Pruefskripte (sie fangen
        #     QMessageBox.information ab): Meldung wie bis 1.15 als Dialog.
        # EN: Only for the older test scripts (they intercept
        #     QMessageBox.information): message as a dialog like up to 1.15.
        from PySide6.QtWidgets import QMessageBox
        (QMessageBox.warning if art == WARNUNG else QMessageBox.information)(parent, titel, inhalt)
        return
    fenster = _zielfenster(parent)
    if dauer_ms is None:
        dauer_ms = max(4000, min(12000, 2500 + 45 * len(inhalt)))
    if isinstance(fenster, QMainWindow):
        fenster.statusBar().showMessage(" ".join(inhalt.split()), max(dauer_ms, 10000))
    if fenster is None:
        return
    stapel = _Stapel.fuer(fenster, anlegen=True)
    stapel.hinzufuegen(_Einblendung(fenster, inhalt, art, dauer_ms,
                                    titel if (titel_zeigen and text.strip()) else ""))


def warnhinweis(parent: QWidget | None, titel: str, text: str = "") -> None:
    """DE: Wie hinweis(), aber als Warnung (orange, "!").
    EN: Like hinweis(), but as a warning (orange, "!")."""
    hinweis(parent, titel, text, WARNUNG)
