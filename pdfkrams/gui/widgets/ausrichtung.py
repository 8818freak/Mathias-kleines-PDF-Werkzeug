"""
DE: "Ausrichtung erkennen" (seit 2.0): prueft per Texterkennung der
    Bordmittel, ob Seiten auf dem Kopf oder quer liegen, und SCHLAEGT eine
    Drehung vor -- gedreht wird erst nach Rueckfrage. Genutzt vom Werkzeug
    "Seiten drehen" und vom Ausschiessen-Dialog (Seiten zerteilen).
EN: "Detect orientation" (since 2.0): checks via the system's text
    recognition whether pages are upside down or sideways and SUGGESTS a
    rotation -- pages are only rotated after asking. Used by the "Rotate
    pages" tool and the imposition dialog (Split pages).
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QListWidgetItem, QMessageBox, QWidget

from pdfkrams.core import ocr
from pdfkrams.core.ausrichtung import Vorschlag, zusammenfuehren
from pdfkrams.core.rotate import normalisiert
from pdfkrams.core.textebene import ausrichtung_vorschlag
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

# DE: Hoechstens so viele Zeilen in der Rueckfrage. EN: At most this many lines in the question.
_MAX_ZEILEN = 15


def _tr(text: str) -> str:
    return QCoreApplication.translate("Ausrichtung", text)


def vorschlaege_ermitteln(parent: QWidget, items: list[QListWidgetItem]) -> list[tuple[QListWidgetItem, Vorschlag]] | None:
    """DE: Fuer jeden Eintrag den Drehvorschlag ermitteln (mit Fortschritt,
        Erkennung im Thread -- Lektion 2); Seiten ohne Text bekommen ihn aus
        den Nachbarseiten (core/ausrichtung.zusammenfuehren). Liefert
        [(Eintrag, Vorschlag mit Grad != 0)] bzw. None bei Abbruch/fehlender
        Texterkennung.
    EN: Determine the rotation suggestion for every entry (with progress,
        recognition in a thread -- lesson 2); pages without text get it from
        the neighbouring pages (core/ausrichtung.zusammenfuehren). Returns
        [(entry, suggestion with degrees != 0)] or None on cancel/missing
        text recognition."""
    ok, info = ocr.verfuegbar()
    if not ok:
        QMessageBox.warning(parent, _tr("Texterkennung nicht verfügbar"), info)
        return None
    sprachen = einstellungen.ocr_sprachen()
    anzeige = Fortschrittsanzeige(parent, _tr("Ausrichtung wird erkannt …"), len(items))
    erledigt = 0

    def im_hintergrund(funktion):
        ergebnis: dict = {}

        def lauf() -> None:
            try:
                ergebnis["wert"] = funktion()
            except BaseException as exc:  # noqa: BLE001
                ergebnis["fehler"] = exc

        faden = threading.Thread(target=lauf, daemon=True)
        faden.start()
        while faden.is_alive():
            anzeige.callback(erledigt, len(items))  # DE: wirft Abgebrochen / EN: raises Abgebrochen
            faden.join(0.05)
        if "fehler" in ergebnis:
            raise ergebnis["fehler"]
        return ergebnis.get("wert")

    einzeln: list[int | None] = []
    try:
        for item in items:
            wp = item.data(Qt.ItemDataRole.UserRole)
            einzeln.append(ausrichtung_vorschlag(wp, sprachen, ausfuehren=im_hintergrund))
            erledigt += 1
            anzeige.callback(erledigt, len(items))
    except Abgebrochen:
        return None
    finally:
        anzeige.schliessen()
    return [(item, v) for item, v in zip(items, zusammenfuehren(einzeln)) if v.grad]


def _grund_text(v: Vorschlag) -> str:
    if v.quelle == "text":
        return _tr("Text")
    return _tr("ohne Text; Nachbarseiten {0} von {1} gleich, Sicherheit {2} %").format(
        v.gleich, v.beurteilt, round(v.sicherheit * 100))


def _grad_text(grad: int) -> str:
    if grad == 180:
        return _tr("auf dem Kopf -- 180° drehen")
    if grad == 90:
        return _tr("quer -- 90° im Uhrzeigersinn drehen")
    return _tr("quer -- 90° gegen den Uhrzeigersinn drehen")


def ausrichtung_pruefen(parent: QWidget, liste, items: list[QListWidgetItem],
                        beschriftung=None) -> int:
    """DE: Vorschlaege ermitteln, als Liste mit Begruendung zeigen und nach Rueckfrage
        anwenden (ein Rueckgaengig-Schritt). `beschriftung(item)` liefert
        den Namen je Zeile (Vorgabe: "Seite N"). Liefert die Anzahl
        gedrehter Seiten.
    EN: Determine suggestions, show them as a list and apply after asking
        (one undo step). `beschriftung(item)` returns the label per line
        (default: "Page N"). Returns the number of rotated pages."""
    if not items:
        einblenden(parent, _tr("Keine Seiten"), _tr("Bitte zuerst Seiten auswählen."))
        return 0
    # DE: In Listenreihenfolge -- die Nachbarschaft zaehlt.
    # EN: In list order -- the neighbourhood matters.
    items = sorted(items, key=liste.row)
    vorschlaege = vorschlaege_ermitteln(parent, items)
    if vorschlaege is None:
        return 0
    if not vorschlaege:
        einblenden(parent, _tr("Ausrichtung in Ordnung"),
                   _tr("Keine der {0} Seite(n) liegt erkennbar auf dem Kopf oder quer "
                       "(Seiten ohne lesbaren Text werden nach den umliegenden Seiten beurteilt).").format(len(items)), "erfolg")
        return 0
    if beschriftung is None:
        def beschriftung(item):
            return _tr("Seite {0}").format(liste.row(item) + 1)
    zeilen = [f"{beschriftung(item)}: {_grad_text(v.grad)} ({_grund_text(v)})" for item, v in vorschlaege[:_MAX_ZEILEN]]
    if len(vorschlaege) > _MAX_ZEILEN:
        zeilen.append(_tr("… und {0} weitere").format(len(vorschlaege) - _MAX_ZEILEN))
    antwort = QMessageBox.question(
        parent, _tr("Ausrichtung korrigieren?"),
        _tr("Vorschlag für {0} von {1} Seite(n):").format(len(vorschlaege), len(items))
        + "\n\n" + "\n".join(zeilen) + "\n\n" + _tr("Jetzt so drehen?"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes)
    if antwort != QMessageBox.StandardButton.Yes:
        return 0
    liste.vor_aenderung_sichern()
    for item, v in vorschlaege:
        wp = item.data(Qt.ItemDataRole.UserRole)
        wp.rotation = normalisiert(wp.rotation + v.grad)
        liste.item_aktualisieren(item)
    einblenden(parent, _tr("Gedreht"), _tr("{0} Seite(n) gedreht.").format(len(vorschlaege)), "erfolg")
    return len(vorschlaege)
