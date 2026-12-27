"""
DE: Gemeinsame Oberflaechen-Bausteine fuer Stapelverarbeitungen
    ("Verlustfrei verkleinern", "Textschicht uebertragen"):

    - `AusgabeWahl`: Ausgabe in einen Zielordner (gleiche Unterordner-
      Struktur) ODER Originale ersetzen mit Sicherungskopie.
    - `StapelLauf`: fuehrt eine Kernfunktion je Datei in einem echten
      Hintergrund-Thread aus (die Oberflaeche bleibt bedienbar, siehe
      CLAUDE.md Lektion 2), zeigt Fortschritt, hat einen Abbrechen-Knopf und
      zeigt am Ende den Abschlussbericht als Tabelle (Datei, vorher,
      nachher, Ersparnis, Status, Grund), speicherbar als TSV.

EN: Shared GUI building blocks for batch processing ("Lossless shrink",
    "Transfer text layer"):

    - `AusgabeWahl`: output into a target folder (same subfolder structure)
      OR replace the originals with a backup copy.
    - `StapelLauf`: runs a core function per file in a real background
      thread (the GUI stays usable, see CLAUDE.md lesson 2), shows
      progress, has a cancel button and finally shows the report as a table
      (file, before, after, saving, status, reason), savable as TSV.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QProgressBar, QPushButton, QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from pdfkrams.core import stapel
from pdfkrams.core.stapel import Ausgabe, Ergebnis, LaufAbgebrochen
from pdfkrams.gui.widgets.datei_dialoge import ordner_dialog, speichern_dialog


def lesbare_groesse(bytes_anzahl: int | None) -> str:
    """DE: 1234567 -> "1.2 MB". EN: 1234567 -> "1.2 MB"."""
    if bytes_anzahl is None:
        return ""
    vorzeichen = "-" if bytes_anzahl < 0 else ""
    b = abs(bytes_anzahl)
    if b >= 1_000_000:
        return f"{vorzeichen}{b / 1_000_000:.1f} MB"
    return f"{vorzeichen}{b / 1_000:.0f} KB"


class AusgabeWahl(QGroupBox):
    """
    DE: Auswahl, wohin die Ergebnisse geschrieben werden. `ausgabe(wurzel)`
        liefert die fertige `Ausgabe` (oder None, wenn noch ein Ordner fehlt
        bzw. der Nutzer abbricht).
    EN: Choice of where the results are written. `ausgabe(wurzel)` returns
        the finished `Ausgabe` (or None if a folder is still missing resp.
        the user cancels).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle(self.tr("Ausgabe"))
        self._zielordner: Path | None = None
        self._sicherungsbasis: Path = stapel.standard_sicherungsordner().parent

        self.feld_zielordner = QRadioButton(self.tr("In einen Zielordner schreiben (Unterordner bleiben erhalten)"))
        self.feld_zielordner.setChecked(True)
        self._ziel_anzeige = QLabel(self.tr("(noch keiner gewählt)"))
        self._ziel_anzeige.setTextFormat(Qt.TextFormat.PlainText)
        self._ziel_anzeige.setWordWrap(True)
        self._ziel_anzeige.setStyleSheet("color: gray;")
        btn_ziel = QPushButton(self.tr("Zielordner wählen …"))
        btn_ziel.clicked.connect(self._ziel_waehlen)
        self.feld_unveraendert = QCheckBox(self.tr("Nicht verbesserte Dateien trotzdem in den Zielordner kopieren"))

        self.feld_ersetzen = QRadioButton(self.tr("Originale ersetzen (vorher Sicherungskopie)"))
        self._sicherung_anzeige = QLabel()
        # DE: Klartext -- "<Datum Uhrzeit>" sonst als HTML-Tag verschluckt.
        # EN: plain text -- otherwise "<date time>" is swallowed as an HTML tag.
        self._sicherung_anzeige.setTextFormat(Qt.TextFormat.PlainText)
        self._sicherung_anzeige.setWordWrap(True)
        self._sicherung_anzeige.setStyleSheet("color: gray;")
        btn_sicherung = QPushButton(self.tr("Sicherungsordner wählen …"))
        btn_sicherung.clicked.connect(self._sicherung_waehlen)
        self._sicherung_anzeige_setzen()

        layout = QVBoxLayout(self)
        layout.addWidget(self.feld_zielordner)
        zeile = QHBoxLayout()
        zeile.addWidget(btn_ziel)
        zeile.addWidget(self._ziel_anzeige, 1)
        layout.addLayout(zeile)
        layout.addWidget(self.feld_unveraendert)
        layout.addWidget(self.feld_ersetzen)
        zeile2 = QHBoxLayout()
        zeile2.addWidget(btn_sicherung)
        zeile2.addWidget(self._sicherung_anzeige, 1)
        layout.addLayout(zeile2)

    def _sicherung_anzeige_setzen(self) -> None:
        self._sicherung_anzeige.setText(
            self.tr("Sicherungen nach: {0}/<Datum Uhrzeit>/").format(self._sicherungsbasis))

    def _ziel_waehlen(self) -> None:
        ordner = ordner_dialog(self, self.tr("Zielordner wählen"))
        if ordner is not None:
            self.zielordner_setzen(ordner)

    def zielordner_setzen(self, ordner: Path) -> None:
        self._zielordner = Path(ordner)
        self._ziel_anzeige.setText(str(ordner))
        self.feld_zielordner.setChecked(True)

    def _sicherung_waehlen(self) -> None:
        ordner = ordner_dialog(self, self.tr("Ordner für Sicherungskopien wählen"))
        if ordner is not None:
            self.sicherungsbasis_setzen(ordner)

    def sicherungsbasis_setzen(self, ordner: Path) -> None:
        self._sicherungsbasis = Path(ordner)
        self._sicherung_anzeige_setzen()

    def ersetzen_gewaehlt(self) -> bool:
        return self.feld_ersetzen.isChecked()

    def zielordner(self) -> Path | None:
        return self._zielordner

    def ausgabe(self, quellwurzel: Path) -> Ausgabe | None:
        """DE: Fertige Ausgabe fuer einen Lauf (Sicherungsordner mit Zeitstempel).
        EN: finished output for one run (backup folder with timestamp)."""
        if self.ersetzen_gewaehlt():
            unter = stapel.standard_sicherungsordner().name
            return Ausgabe(quellwurzel=Path(quellwurzel), sicherungsordner=self._sicherungsbasis / unter)
        if self._zielordner is None:
            self._ziel_waehlen()
            if self._zielordner is None:
                return None
        return Ausgabe(quellwurzel=Path(quellwurzel), zielordner=self._zielordner,
                       unveraendert_kopieren=self.feld_unveraendert.isChecked())


class _Arbeiter(QObject):
    """DE: Laeuft im Hintergrund-Thread; fasst KEINE Widgets an.
    EN: Runs in the background thread; does NOT touch widgets."""
    dateiBegonnen = Signal(int, int, str)
    teilFortschritt = Signal(int, int)
    ergebnis = Signal(object)
    fertig = Signal(bool)

    def __init__(self, aufgaben: list, funktion: Callable, abbruch: threading.Event) -> None:
        super().__init__()
        self._aufgaben = aufgaben
        self._funktion = funktion
        self._abbruch = abbruch

    @Slot()
    def start(self) -> None:
        abgebrochen = False
        n = len(self._aufgaben)
        for i, aufgabe in enumerate(self._aufgaben):
            if self._abbruch.is_set():
                abgebrochen = True
                break
            name = Path(aufgabe[0] if isinstance(aufgabe, tuple) else aufgabe).name
            self.dateiBegonnen.emit(i, n, name)
            try:
                erg = self._funktion(aufgabe, self._abbruch.is_set,
                                     lambda e, g: self.teilFortschritt.emit(e, g))
            except LaufAbgebrochen:
                abgebrochen = True
                break
            except Exception as exc:  # noqa: BLE001 -- je Datei melden, weitermachen
                pfad = Path(aufgabe[0] if isinstance(aufgabe, tuple) else aufgabe)
                erg = Ergebnis(datei=pfad, status=stapel.FEHLER,
                               vorher=pfad.stat().st_size if pfad.exists() else 0,
                               gruende=[stapel.Grund("fehler", {"fehler": str(exc)[:200]})])
            self.ergebnis.emit(erg)
        self.fertig.emit(abgebrochen)


class StapelLauf(QWidget):
    """
    DE: Fortschritt + Abbrechen + Ergebnistabelle + TSV-Speichern.
        `starten(aufgaben, funktion)`: `funktion(aufgabe, abbrechen,
        fortschritt) -> Ergebnis` wird je Aufgabe im Hintergrund aufgerufen.
    EN: Progress + cancel + result table + TSV saving.
        `starten(aufgaben, funktion)`: `funktion(aufgabe, abbrechen,
        fortschritt) -> Ergebnis` is called per task in the background.
    """

    laeuftGeaendert = Signal(bool)
    # DE: Wird nach dem Ende eines Laufs gesendet (abgebrochen ja/nein).
    # EN: Emitted after a run ends (cancelled yes/no).
    laufBeendet = Signal(bool)

    SPALTEN = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ergebnisse: list[Ergebnis] = []
        self._thread: QThread | None = None
        self._arbeiter: _Arbeiter | None = None
        self._abbruch = threading.Event()
        self._gesamt = 0

        self._status = QLabel(self.tr("Bereit."))
        self._status.setWordWrap(True)
        self._balken = QProgressBar()
        self._balken.setRange(0, 1)
        self._balken.setValue(0)
        self._datei_balken = QProgressBar()
        self._datei_balken.setRange(0, 1)
        self._datei_balken.setValue(0)
        self._datei_balken.setFormat(self.tr("aktuelle Datei %p %"))
        self.btn_abbrechen = QPushButton(self.tr("Abbrechen"))
        self.btn_abbrechen.setEnabled(False)
        self.btn_abbrechen.clicked.connect(self.abbrechen)

        self.tabelle = QTableWidget(0, self.SPALTEN)
        self.tabelle.setHorizontalHeaderLabels([
            self.tr("Datei"), self.tr("vorher"), self.tr("nachher"), self.tr("Ersparnis"),
            self.tr("Status"), self.tr("Grund")])
        self.tabelle.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        kopf = self.tabelle.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        kopf.setStretchLastSection(True)
        self.tabelle.setColumnWidth(0, 220)
        self.tabelle.setMinimumHeight(160)

        self._summe = QLabel()
        self._summe.setWordWrap(True)
        self.btn_tsv = QPushButton(self.tr("Bericht als TSV speichern …"))
        self.btn_tsv.setEnabled(False)
        self.btn_tsv.clicked.connect(self._tsv_speichern)

        zeile = QHBoxLayout()
        zeile.addWidget(self._balken, 1)
        zeile.addWidget(self.btn_abbrechen)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._status)
        layout.addLayout(zeile)
        layout.addWidget(self._datei_balken)
        layout.addWidget(self.tabelle, 1)
        layout.addWidget(self._summe)
        layout.addWidget(self.btn_tsv)

        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._beim_beenden)

    # -- Texte / texts ------------------------------------------------------

    def status_text(self, status: str) -> str:
        return {
            stapel.OK: self.tr("erledigt"),
            stapel.UNVERAENDERT: self.tr("Original behalten"),
            stapel.UEBERSPRUNGEN: self.tr("übersprungen"),
            stapel.FEHLER: self.tr("Fehler"),
            stapel.WARNUNG: self.tr("mit Warnung"),
        }.get(status, status)

    def _grund_vorlagen(self) -> dict[str, str]:
        return {
            "jbig2": self.tr("{bilder} von {kandidaten} 1-Bit-Bild(ern) als JBIG2 (verlustfrei)"),
            "nur_struktur": self.tr("nur Struktur verlustfrei komprimiert"),
            "nicht_kleiner": self.tr("Ergebnis nicht kleiner -- Original behalten"),
            "jbig2_fehlt": self.tr("jbig2enc nicht gefunden -- 1-Bit-Bilder nicht umgepackt"),
            "jbig2_fehler": self.tr("WARNUNG: jbig2enc ist bei {anzahl} von {kandidaten} Bild(ern) ausgefallen "
                                    "({fehler}) -- diese nicht umgepackt"),
            "verschluesselt": self.tr("verschlüsselt (Passwort nötig)"),
            "signiert": self.tr("digital signiert -- Signatur würde ungültig"),
            "nicht_lesbar": self.tr("nicht lesbar: {fehler}"),
            "pruefung": self.tr("Nachprüfung fehlgeschlagen ({was}) -- Original behalten"),
            "fehler": "{fehler}",
            "abgebrochen": self.tr("abgebrochen"),
            "text_ok": self.tr("Text auf {seiten} Seite(n) übertragen"),
            "text_gedreht": self.tr("Seiten {seiten} übersprungen (gedreht/Lage verschieden)"),
            "text_vorhanden": self.tr("Original hat bereits Text (Seiten {seiten}) -- nicht gedoppelt"),
            "text_vorhanden_seiten": self.tr("Seiten mit eigenem Text ausgelassen: {seiten}"),
            "kein_partner": self.tr("keine OCR-Datei gleichen Namens gefunden"),
            "seitenzahl": self.tr("Seitenzahl verschieden ({a} / {b})"),
            "kein_ocr_text": self.tr("OCR-Datei enthält keinen Text"),
            "nichts_uebertragen": self.tr("keine Seite übertragen"),
            "kopiert": self.tr("unverändert in den Zielordner kopiert"),
        }

    def grund_zeile(self, erg: Ergebnis) -> str:
        vorlagen = self._grund_vorlagen()
        teile = []
        for g in erg.gruende:
            vorlage = vorlagen.get(g.schluessel)
            if vorlage is None:
                teile.append(g.text())
                continue
            try:
                teile.append(vorlage.format(**g.daten))
            except (KeyError, IndexError):
                teile.append(vorlage)
        return "; ".join(teile)

    def ersparnis_text(self, erg: Ergebnis) -> str:
        """DE: "150 KB (53.0 %)" bzw. bei Wachstum "Zuwachs 17 KB (0.8 %)".
        EN: "150 KB (53.0 %)" resp. on growth "growth 17 KB (0.8 %)"."""
        if erg.nachher is None:
            return ""
        if erg.ersparnis < 0:
            return self.tr("Zuwachs {0} ({1:.1f} %)").format(lesbare_groesse(-erg.ersparnis), -erg.ersparnis_prozent)
        return f"{lesbare_groesse(erg.ersparnis)} ({erg.ersparnis_prozent:.1f} %)"

    # -- Ablauf / flow ------------------------------------------------------

    def laeuft(self) -> bool:
        return self._thread is not None

    def leeren(self) -> None:
        self.ergebnisse = []
        self.tabelle.setRowCount(0)
        self._summe.setText("")
        self.btn_tsv.setEnabled(False)

    def starten(self, aufgaben: list, funktion: Callable) -> bool:
        """DE: Lauf im Hintergrund starten; False, wenn schon einer laeuft.
        EN: start a run in the background; False if one is already running."""
        if self.laeuft():
            return False
        self.leeren()
        self._gesamt = len(aufgaben)
        self._abbruch.clear()
        self._balken.setRange(0, max(1, self._gesamt))
        self._balken.setValue(0)
        self._datei_balken.setRange(0, 1)
        self._datei_balken.setValue(0)
        self._status.setText(self.tr("{0} Datei(en) werden verarbeitet …").format(self._gesamt))
        self.btn_abbrechen.setEnabled(True)

        self._thread = QThread(self)
        self._arbeiter = _Arbeiter(list(aufgaben), funktion, self._abbruch)
        self._arbeiter.moveToThread(self._thread)
        self._thread.started.connect(self._arbeiter.start)
        self._arbeiter.dateiBegonnen.connect(self._datei_begonnen)
        self._arbeiter.teilFortschritt.connect(self._teil_fortschritt)
        self._arbeiter.ergebnis.connect(self._ergebnis_eintragen)
        self._arbeiter.fertig.connect(self._fertig)
        self.laeuftGeaendert.emit(True)
        self._thread.start()
        return True

    def abbrechen(self) -> None:
        """DE: Abbruch anfordern (wirkt zwischen Bildern/Seiten/Dateien).
        EN: request cancellation (takes effect between images/pages/files)."""
        self._abbruch.set()
        self.btn_abbrechen.setEnabled(False)
        self._status.setText(self.tr("Wird abgebrochen …"))

    def warten(self, ms: int = 600000) -> None:
        """DE: Fuer Tests: bis zum Ende des Laufs Ereignisse verarbeiten.
        EN: for tests: process events until the run has ended."""
        import time
        ende = time.monotonic() + ms / 1000
        while self.laeuft() and time.monotonic() < ende:
            QApplication.processEvents()
            time.sleep(0.01)
        QApplication.processEvents()

    def _beim_beenden(self) -> None:
        if self._thread is not None:
            self._abbruch.set()
            self._thread.quit()
            self._thread.wait(30000)

    @Slot(int, int, str)
    def _datei_begonnen(self, i: int, n: int, name: str) -> None:
        self._balken.setValue(i)
        self._datei_balken.setRange(0, 1)
        self._datei_balken.setValue(0)
        self._status.setText(self.tr("Datei {0} von {1}: {2}").format(i + 1, n, name))

    @Slot(int, int)
    def _teil_fortschritt(self, erledigt: int, gesamt: int) -> None:
        self._datei_balken.setRange(0, max(1, gesamt))
        self._datei_balken.setValue(min(erledigt, max(1, gesamt)))

    @Slot(object)
    def _ergebnis_eintragen(self, erg: Ergebnis) -> None:
        self.ergebnisse.append(erg)
        z = self.tabelle.rowCount()
        self.tabelle.insertRow(z)
        werte = [
            erg.datei.name,
            lesbare_groesse(erg.vorher),
            lesbare_groesse(erg.nachher),
            self.ersparnis_text(erg),
            self.status_text(erg.status),
            self.grund_zeile(erg),
        ]
        for s, w in enumerate(werte):
            item = QTableWidgetItem(w)
            if s == 0:
                item.setToolTip(str(erg.datei) + (f"\n→ {erg.ausgabe}" if erg.ausgabe else ""))
            if s in (1, 2, 3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if s == 5:
                item.setToolTip(w)
            self.tabelle.setItem(z, s, item)
        self.tabelle.scrollToBottom()
        self._balken.setValue(len(self.ergebnisse))

    @Slot(bool)
    def _fertig(self, abgebrochen: bool) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
            self._thread.deleteLater()
        self._thread = None
        self._arbeiter = None
        self.btn_abbrechen.setEnabled(False)
        self.btn_tsv.setEnabled(bool(self.ergebnisse))
        self._summe.setText(self.zusammenfassung())
        if abgebrochen:
            self._status.setText(self.tr("Abgebrochen nach {0} von {1} Datei(en).").format(
                len(self.ergebnisse), self._gesamt))
        else:
            self._status.setText(self.tr("Fertig: {0} Datei(en).").format(len(self.ergebnisse)))
            self._balken.setValue(self._balken.maximum())
            self._datei_balken.setRange(0, 1)
            self._datei_balken.setValue(1)
        self.laeuftGeaendert.emit(False)
        self.laufBeendet.emit(abgebrochen)

    def zusammenfassung(self) -> str:
        """DE: Eine Zeile Summen fuer den Abschluss. EN: one line of totals."""
        e = self.ergebnisse
        anzahl = {s: sum(1 for x in e if x.status == s) for s in
                  (stapel.OK, stapel.UNVERAENDERT, stapel.UEBERSPRUNGEN, stapel.FEHLER, stapel.WARNUNG)}
        geschrieben = [x for x in e if x.nachher is not None]
        vorher = sum(x.vorher for x in geschrieben)
        nachher = sum(x.nachher for x in geschrieben)
        text = self.tr("{0} erledigt, {1} Original behalten, {2} übersprungen, {3} Fehler.").format(
            anzahl[stapel.OK], anzahl[stapel.UNVERAENDERT], anzahl[stapel.UEBERSPRUNGEN], anzahl[stapel.FEHLER])
        if anzahl[stapel.WARNUNG]:
            text += " " + self.tr("{0} mit Warnung.").format(anzahl[stapel.WARNUNG])
        if geschrieben:
            prozent = (vorher - nachher) / vorher * 100 if vorher else 0.0
            if nachher <= vorher:
                text += " " + self.tr("Geschriebene Dateien: {0} → {1} (Ersparnis {2}, {3:.1f} %).").format(
                    lesbare_groesse(vorher), lesbare_groesse(nachher), lesbare_groesse(vorher - nachher), prozent)
            else:
                text += " " + self.tr("Geschriebene Dateien: {0} → {1} (Zuwachs {2}, {3:.1f} %).").format(
                    lesbare_groesse(vorher), lesbare_groesse(nachher), lesbare_groesse(nachher - vorher), -prozent)
        return text

    def tsv_schreiben(self, pfad: Path) -> None:
        kopf = [self.tr("Datei"), self.tr("vorher (Bytes)"), self.tr("nachher (Bytes)"),
                self.tr("Ersparnis (Bytes)"), self.tr("Ersparnis (%)"), self.tr("Status"), self.tr("Grund")]
        stapel.tsv_schreiben(pfad, self.ergebnisse, kopf, self.status_text, self.grund_zeile)

    def _tsv_speichern(self) -> None:
        pfad = speichern_dialog(self, self.tr("Bericht speichern"), self.tr("Bericht.tsv"),
                                self.tr("Tabulator-getrennte Werte (*.tsv)"))
        if pfad is None:
            return
        self.tsv_schreiben(pfad)
