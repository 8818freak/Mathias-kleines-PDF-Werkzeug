"""
DE: Werkzeug "Verlustfrei verkleinern (JBIG2)": eine PDF-Datei oder einen
    ganzen Ordner (wahlweise mit Unterordnern) ohne jeden Qualitaetsverlust
    verkleinern -- 1-Bit-Scans (CCITT, Flate/LZW) werden bitgenau nach
    JBIG2 umgepackt (nur "generic region", nie Symbolmodus), dazu
    verlustfreie Struktur-Komprimierung. Logik in core/verlustfrei.py, der
    Lauf im Hintergrund ueber gui/widgets/stapel_lauf.py.

    Arbeitet bewusst auf DATEIEN, nicht auf der gemeinsamen Seitenliste:
    der Sinn ist gerade, die vorhandene Datei Byte-genau weiterzuverwenden
    und nur die Kodierung zu tauschen.

EN: "Lossless shrink (JBIG2)" tool: make a PDF file or a whole folder
    (optionally with subfolders) smaller without any loss of quality --
    1-bit scans (CCITT, Flate/LZW) are repacked bit-exactly to JBIG2 (only
    "generic region", never symbol mode), plus lossless structural
    compression. Logic in core/verlustfrei.py, the run happens in the
    background via gui/widgets/stapel_lauf.py.

    Deliberately works on FILES, not on the shared page list: the point is
    exactly to reuse the existing file byte for byte and only swap the
    encoding.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from pdfkrams.core import jbig2, stapel
from pdfkrams.core.verlustfrei import verlustfrei_verkleinern
from pdfkrams.gui.widgets.datei_dialoge import einzeln_oeffnen_dialog, ordner_dialog
from pdfkrams.gui.widgets.hinweis import WARNUNG
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden
from pdfkrams.gui.widgets.page_list import PageListWidget
from pdfkrams.gui.widgets.stapel_lauf import AusgabeWahl, StapelLauf


class VerlustfreiToolWidget(QWidget):
    """
    DE: GUI-Seite fuer verlustfreies Verkleinern (Einzeldatei + Ordner).
    EN: GUI page for lossless shrinking (single file + folder).
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._programm: Path | None = jbig2.programm_finden()

        hinweis = QLabel(self.tr(
            "Verkleinert vorhandene PDF-Dateien ohne jeden Qualitätsverlust: Schwarzweiß-Scans "
            "(1 Bit je Pixel, z. B. CCITT-Fax-Kodierung) werden bitgenau nach JBIG2 umgepackt -- "
            "ausschließlich im verlustfreien Verfahren „generic region“, nie mit Zeichen-"
            "Mustererkennung (die Ziffern vertauschen kann). Jedes umgepackte Bild wird "
            "nachgeprüft; ein Bild wird nur ersetzt, wenn es kleiner wird und Pixel für Pixel "
            "gleich bleibt. Dazu werden unbenutzte Objekte entfernt und Datenströme dichter "
            "gepackt. JPEG-, Farb- und Graustufenbilder werden nicht angefasst. Ergebnis wird nur "
            "übernommen, wenn die Datei kleiner wird; Seitenzahl, Text und Änderungsdatum "
            "bleiben erhalten. Digital signierte Dateien werden übersprungen."))
        hinweis.setWordWrap(True)

        self._programm_info = QLabel()
        self._programm_info.setWordWrap(True)
        self._programm_info_setzen()

        self.feld_unterordner = QCheckBox(self.tr("Unterordner einbeziehen"))
        self.feld_unterordner.setChecked(True)
        self.btn_datei = QPushButton(self.tr("Eine Datei verkleinern …"))
        self.btn_datei.clicked.connect(self._datei_waehlen)
        self.btn_ordner = QPushButton(self.tr("Ordner verkleinern …"))
        self.btn_ordner.clicked.connect(self._ordner_waehlen)

        self.ausgabe_wahl = AusgabeWahl(self)
        self.lauf = StapelLauf(self)
        self.lauf.laeuftGeaendert.connect(self._laeuft_geaendert)
        self.lauf.laufBeendet.connect(self._lauf_beendet)

        start = QGroupBox(self.tr("Starten"))
        sl = QVBoxLayout(start)
        zeile = QHBoxLayout()
        zeile.addWidget(self.btn_datei)
        zeile.addWidget(self.btn_ordner)
        sl.addLayout(zeile)
        sl.addWidget(self.feld_unterordner)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addWidget(self._programm_info)
        layout.addWidget(self.ausgabe_wahl)
        layout.addWidget(start)
        layout.addWidget(self.lauf, 1)

    def _programm_info_setzen(self) -> None:
        if self._programm is not None:
            v = jbig2.version(self._programm)
            self._programm_info.setText(self.tr("JBIG2-Kodierer: {0} ({1})").format(
                v or "jbig2enc", self._programm))
            self._programm_info.setStyleSheet("color: gray;")
        else:
            self._programm_info.setText(self.tr(
                "jbig2enc wurde nicht gefunden -- Schwarzweiß-Bilder können nicht nach JBIG2 umgepackt "
                "werden, es bleibt bei der verlustfreien Struktur-Komprimierung. macOS: im Terminal "
                "„brew install jbig2enc“ (Homebrew), danach das Programm neu starten. Windows: "
                "jbig2.exe (jbig2enc) in den Ordner des Programms legen."))
            self._programm_info.setStyleSheet("color: #b05000;")

    def _laeuft_geaendert(self, laeuft: bool) -> None:
        self.btn_datei.setEnabled(not laeuft)
        self.btn_ordner.setEnabled(not laeuft)
        self.ausgabe_wahl.setEnabled(not laeuft)

    def _lauf_beendet(self, abgebrochen: bool) -> None:
        # DE: jbig2enc im Betrieb ausgefallen -> deutliche Warnung statt "Fertig".
        # EN: jbig2enc failed at run time -> clear warning instead of "Done".
        ausfaelle = [e for e in self.lauf.ergebnisse if e.status == stapel.WARNUNG
                     and any(g.schluessel == "jbig2_fehler" for g in e.gruende)]
        if ausfaelle:
            einblenden(self, self.tr("jbig2enc ausgefallen"),
                       self.tr("Bei {0} Datei(en) ist der JBIG2-Kodierer jbig2enc während der Arbeit "
                               "ausgefallen; diese Bilder wurden nicht umgepackt (siehe Spalte „Grund“). "
                               "jbig2enc bzw. jbig2.exe prüfen oder neu installieren.").format(len(ausfaelle))
                       + "\n" + self.lauf.zusammenfassung(), art=WARNUNG, titel_zeigen=True)
            return
        einblenden(self, self.tr("Abgebrochen") if abgebrochen else self.tr("Fertig"),
                   self.lauf.zusammenfassung())

    def _ersetzen_bestaetigen(self, anzahl: int, ausgabe: stapel.Ausgabe) -> bool:
        """DE: Vor dem Ersetzen von Originalen nachfragen. EN: ask before replacing originals."""
        antwort = QMessageBox.question(
            self, self.tr("Originale ersetzen"),
            self.tr("{0} Datei(en) werden, wo sie kleiner werden, durch die verkleinerte Fassung "
                    "ersetzt. Die Originale werden vorher nach\n{1}\ngesichert. Fortfahren?").format(
                anzahl, ausgabe.sicherungsordner),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        return antwort == QMessageBox.StandardButton.Yes

    def _ziel_pruefen(self, ausgabe: stapel.Ausgabe, quellordner: Path) -> bool:
        """DE: Zielordner darf nicht der Quellordner sein (sonst ueberschriebe
            es Originale ohne Sicherung). EN: target folder must not be the
            source folder (it would overwrite originals without backup)."""
        if ausgabe.zielordner is not None and ausgabe.zielordner.resolve() == quellordner.resolve():
            QMessageBox.warning(self, self.tr("Zielordner = Quellordner"), self.tr(
                "Der Zielordner ist der Quellordner selbst. Bitte einen anderen Zielordner wählen "
                "oder „Originale ersetzen (vorher Sicherungskopie)“."))
            return False
        return True

    def _datei_waehlen(self) -> None:
        pfad = einzeln_oeffnen_dialog(self, self.tr("PDF-Datei wählen"), self.tr("PDF-Datei (*.pdf)"))
        if pfad is not None:
            self.dateien_starten([pfad], pfad.parent)

    def _ordner_waehlen(self) -> None:
        ordner = ordner_dialog(self, self.tr("Ordner mit PDF-Dateien wählen"))
        if ordner is not None:
            self.ordner_starten(ordner)

    def ordner_starten(self, ordner: Path) -> bool:
        """DE: Ganzen Ordner verarbeiten (auch fuer Tests). EN: process a whole folder (also for tests)."""
        ausgabe = self.ausgabe_wahl.ausgabe(ordner)
        if ausgabe is None or not self._ziel_pruefen(ausgabe, ordner):
            return False
        ausschluss = [p for p in (ausgabe.zielordner, ausgabe.sicherungsordner) if p is not None]
        dateien = stapel.pdfs_sammeln(ordner, self.feld_unterordner.isChecked(), ausschluss)
        if not dateien:
            einblenden(self, self.tr("Keine Dateien"), self.tr("Im gewählten Ordner liegen keine PDF-Dateien."))
            return False
        return self._starten(dateien, ausgabe)

    def dateien_starten(self, dateien: list[Path], wurzel: Path) -> bool:
        """DE: Einzelne Datei(en) verarbeiten. EN: process single file(s)."""
        ausgabe = self.ausgabe_wahl.ausgabe(wurzel)
        if ausgabe is None or not self._ziel_pruefen(ausgabe, wurzel):
            return False
        return self._starten(dateien, ausgabe)

    def _starten(self, dateien: list[Path], ausgabe: stapel.Ausgabe) -> bool:
        if ausgabe.zielordner is None and not self._ersetzen_bestaetigen(len(dateien), ausgabe):
            return False
        programm = self._programm

        def je_datei(pfad, abbrechen, fortschritt):
            return verlustfrei_verkleinern(Path(pfad), ausgabe, programm, abbrechen, fortschritt)

        return self.lauf.starten(dateien, je_datei)
