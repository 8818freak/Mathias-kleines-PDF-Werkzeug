"""
DE: Sicherheit (Passwortschutz) beim normalen "Speichern" -- Bindeglied
    zwischen dem Reiter "Sicherheit" der Dokumenteigenschaften
    (`Dokumenteigenschaften.sicherheit`) und MainWindow._pdf_schreiben.
    Ablauf: `vorbereiten()` VOR dem Export (Rueckfragen, Pruefung, keine
    Fortschrittsanzeige offen -- Lektion 1), `exportziel()` liefert eine
    Zwischenfassung im Arbeitsordner, in die export_pdf unverschluesselt
    schreibt, `abschliessen()` verschluesselt sie ins eigentliche Ziel und
    fuehrt das Passwort-Log. Die Zwischenfassung bleibt liegen: aus ihr
    wird die Seitenliste neu aufgebaut (die verschluesselte Datei liesse
    sich mit Oeffnungspasswort gar nicht wieder laden).

EN: Security (password protection) on normal "Save" -- glue between the
    document properties' "Security" tab (`Dokumenteigenschaften.
    sicherheit`) and MainWindow._pdf_schreiben. Flow: `vorbereiten()`
    BEFORE exporting (questions, checks, no progress dialog open --
    lesson 1), `exportziel()` returns an intermediate file in the working
    folder that export_pdf writes unencrypted, `abschliessen()` encrypts
    it into the actual target and keeps the password log. The
    intermediate file stays: the page list is rebuilt from it (the
    encrypted file couldn't be reloaded at all with an open password).
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QMessageBox, QWidget

from pdfkrams.core import arbeitsordner
from pdfkrams.core.passwort_log import LogEintrag, dicts_zu_log, log_zu_dicts
from pdfkrams.core.passwortschutz import SicherheitsEinstellung, verschluesselt_speichern
from pdfkrams.einstellungen import einstellungen


def _tr(text: str) -> str:
    return QCoreApplication.translate("SicherheitSpeichern", text)


def aktiv(s: SicherheitsEinstellung | None) -> bool:
    """DE: True, wenn beim Speichern verschluesselt werden soll.
    EN: True if the save should encrypt."""
    return s is not None and s.verschluesseln


def beibehalten_fragen(parent: QWidget, s: SicherheitsEinstellung) -> str | None:
    """DE: Fragt bei einer geoeffneten geschuetzten Datei (Rechte-Passwort
        unbekannt), was beim Speichern passieren soll. "behalten" /
        "entfernen" / None (Abbrechen). Eigene Funktion, damit Tests sie
        ersetzen koennen.
    EN: Asks, for an opened protected file (permissions password unknown),
        what should happen on saving. "behalten" / "entfernen" / None
        (cancel). Own function so tests can replace it."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(_tr("Geschützte Datei speichern"))
    box.setText(_tr("Die geöffnete Datei ist mit einem Rechte-Passwort geschützt, das dieses "
                    "Programm nicht kennt.\n\nOhne Schutz speichern (Vorgabe) oder Schutz "
                    "beibehalten (gleiches Verfahren, gleiche Rechte, NEUES zufälliges "
                    "Rechte-Passwort -- steht danach im Passwort-Log)?"))
    # DE: Vorgabe-Knopf = Schutz entfernen (Entscheidung 25.12.2026: Rechte-
    #     Schutz wird praktisch nie gebraucht, ein Zufallspasswort nur auf
    #     ausdruecklichen Wunsch).
    # EN: Default button = remove protection (decision 2026-12-25:
    #     permissions protection is practically never needed, a random
    #     password only on explicit request).
    entfernen = box.addButton(_tr("Ohne Schutz speichern"), QMessageBox.ButtonRole.AcceptRole)
    behalten = box.addButton(_tr("Schutz beibehalten"), QMessageBox.ButtonRole.ActionRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(entfernen)
    box.exec()
    if box.clickedButton() is behalten:
        return "behalten"
    if box.clickedButton() is entfernen:
        return "entfernen"
    return None


def vorbereiten(parent: QWidget, s: SicherheitsEinstellung | None) -> bool:
    """DE: Vor dem Export: Rueckfrage bei uebernommenem Schutz, Eingabe-
        fehler und wirkungslosen Schutz abfangen. False = nicht speichern.
    EN: Before exporting: question for taken-over protection, catch input
        errors and pointless protection. False = don't save."""
    if not aktiv(s):
        return True
    if s.eingabe_fehler:
        QMessageBox.warning(parent, _tr("Sicherheit unvollständig"),
                            _tr("Nicht gespeichert -- Reiter „Sicherheit“ der Dokumenteigenschaften:\n{0}")
                            .format(s.eingabe_fehler))
        return False
    if s.aus_datei:
        antwort = beibehalten_fragen(parent, s)
        if antwort is None:
            return False
        s.aus_datei = False
        if antwort == "entfernen":
            s.verschluesseln = False
            return True
    if s.wirkungslos():
        QMessageBox.warning(parent, _tr("Schutz ohne Wirkung"),
                            _tr("Nicht gespeichert: Verschlüsselung ohne Öffnungspasswort und ohne jede "
                                "Einschränkung hätte keine Wirkung. Bitte im Reiter „Sicherheit“ ein "
                                "Passwort oder eine Einschränkung setzen, oder die Verschlüsselung "
                                "entfernen."))
        return False
    return True


def exportziel(s: SicherheitsEinstellung | None, ziel: Path) -> Path:
    """DE: Wohin export_pdf schreiben soll: bei Verschluesselung eine neue,
        eindeutige Zwischenfassung im Arbeitsordner, sonst `ziel` selbst.
    EN: Where export_pdf should write: with encryption a new, unique
        intermediate file in the working folder, otherwise `ziel` itself."""
    if not aktiv(s):
        return ziel
    handle, name = tempfile.mkstemp(prefix=ziel.stem[:40] + "_", suffix=".pdf", dir=arbeitsordner.pfad())
    os.close(handle)
    return Path(name)


def abschliessen(s: SicherheitsEinstellung | None, zwischen: Path, ziel: Path) -> None:
    """DE: Verschluesselt `zwischen` nach `ziel` und ergaenzt das Passwort-
        Log (doppelte, identische Eintraege fuer dieselbe Datei werden
        nicht wiederholt). Ausnahmen gehen an den Aufrufer.
    EN: Encrypts `zwischen` into `ziel` and extends the password log
        (duplicate identical entries for the same file aren't repeated).
        Exceptions go to the caller."""
    if not aktiv(s) or zwischen == ziel:
        return
    s.rechte_passwort_festlegen()
    verschluesselt_speichern(zwischen, ziel, s)
    eintraege = dicts_zu_log(einstellungen.passwort_log())
    neu = LogEintrag.jetzt(ziel, s.nutzer_passwort, s.rechte_passwort, s.verfahren)
    gleich = [e for e in eintraege if e.dateipfad == neu.dateipfad]
    if gleich and (gleich[-1].nutzerpasswort, gleich[-1].eigentuemerpasswort, gleich[-1].verfahren) == \
            (neu.nutzerpasswort, neu.eigentuemerpasswort, neu.verfahren):
        return
    einstellungen.passwort_log_setzen(log_zu_dicts(eintraege + [neu]))
