"""
DE: Werkzeug "Textschicht uebertragen": den unsichtbaren Text eines
    OCR-Ergebnisses (z. B. ABBYY FineReader) auf die unveraenderten Seiten
    des Original-Scans legen -- fuer ein Dateipaar oder fuer zwei Ordner
    (Zuordnung ueber gleichen Dateinamen bzw. gleichen relativen Pfad).
    Logik in core/textschicht.py, der Lauf im Hintergrund ueber
    gui/widgets/stapel_lauf.py.

EN: "Transfer text layer" tool: put the invisible text of an OCR result
    (e.g. ABBYY FineReader) onto the unchanged pages of the original scan --
    for one pair of files or for two folders (pairing by the same file name
    resp. the same relative path). Logic in core/textschicht.py, the run
    happens in the background via gui/widgets/stapel_lauf.py.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox, QGridLayout, QGroupBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from pdfkrams.core import stapel
from pdfkrams.core.textschicht import textschicht_uebertragen
from pdfkrams.gui.widgets.datei_dialoge import einzeln_oeffnen_dialog, ordner_dialog
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden
from pdfkrams.gui.widgets.page_list import PageListWidget
from pdfkrams.gui.widgets.stapel_lauf import AusgabeWahl, StapelLauf


class TextschichtToolWidget(QWidget):
    """
    DE: GUI-Seite fuer die Textschicht-Uebertragung (Dateipaar + Ordnerpaar).
    EN: GUI page for the text layer transfer (file pair + folder pair).
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._original: Path | None = None
        self._ocr: Path | None = None
        self._original_ordner: Path | None = None
        self._ocr_ordner: Path | None = None

        hinweis = QLabel(self.tr(
            "Legt den unsichtbaren Text einer OCR-Fassung (z. B. aus ABBYY FineReader) auf die "
            "unveränderten Seiten des Original-Scans. Die Seitenbilder des Originals bleiben "
            "Byte für Byte erhalten -- OCR-Programme schreiben sie beim Speichern sonst oft neu "
            "und größer. Übernommen werden nur die Textobjekte (unsichtbar); die Schriftprogramme "
            "werden weggelassen. Seiten, die in der OCR-Fassung anders gedreht sind, werden "
            "übersprungen und gemeldet. Hat das Original schon Text, wird es nicht doppelt belegt."))
        hinweis.setWordWrap(True)

        # -- Dateipaar / file pair -----------------------------------------
        paar = QGroupBox(self.tr("Ein Dateipaar"))
        pl = QGridLayout(paar)
        btn_orig = QPushButton(self.tr("Original (Scan) …"))
        btn_orig.clicked.connect(self._original_waehlen)
        btn_ocr = QPushButton(self.tr("OCR-Fassung …"))
        btn_ocr.clicked.connect(self._ocr_waehlen)
        self._orig_anzeige = QLabel(self.tr("(keine Datei)"))
        self._ocr_anzeige = QLabel(self.tr("(keine Datei)"))
        for a in (self._orig_anzeige, self._ocr_anzeige):
            a.setWordWrap(True)
            a.setStyleSheet("color: gray;")
        self.btn_paar = QPushButton(self.tr("Text übertragen"))
        self.btn_paar.clicked.connect(self.paar_starten)
        pl.addWidget(btn_orig, 0, 0)
        pl.addWidget(self._orig_anzeige, 0, 1)
        pl.addWidget(btn_ocr, 1, 0)
        pl.addWidget(self._ocr_anzeige, 1, 1)
        pl.addWidget(self.btn_paar, 2, 0, 1, 2)
        pl.setColumnStretch(1, 1)

        # -- Ordnerpaar / folder pair --------------------------------------
        ordner = QGroupBox(self.tr("Zwei Ordner (Zuordnung über gleichen Dateinamen)"))
        ol = QGridLayout(ordner)
        btn_oo = QPushButton(self.tr("Ordner Originale …"))
        btn_oo.clicked.connect(self._original_ordner_waehlen)
        btn_oc = QPushButton(self.tr("Ordner OCR-Fassungen …"))
        btn_oc.clicked.connect(self._ocr_ordner_waehlen)
        self._oo_anzeige = QLabel(self.tr("(kein Ordner)"))
        self._oc_anzeige = QLabel(self.tr("(kein Ordner)"))
        for a in (self._oo_anzeige, self._oc_anzeige):
            a.setWordWrap(True)
            a.setStyleSheet("color: gray;")
        self.feld_unterordner = QCheckBox(self.tr("Unterordner einbeziehen"))
        self.feld_unterordner.setChecked(True)
        self.btn_ordner = QPushButton(self.tr("Ordner übertragen"))
        self.btn_ordner.clicked.connect(self.ordner_starten)
        ol.addWidget(btn_oo, 0, 0)
        ol.addWidget(self._oo_anzeige, 0, 1)
        ol.addWidget(btn_oc, 1, 0)
        ol.addWidget(self._oc_anzeige, 1, 1)
        ol.addWidget(self.feld_unterordner, 2, 0, 1, 2)
        ol.addWidget(self.btn_ordner, 3, 0, 1, 2)
        ol.setColumnStretch(1, 1)

        self.feld_auslassen = QCheckBox(self.tr(
            "Hat das Original schon Text: nur Seiten ohne eigenen Text belegen (statt Datei auszulassen)"))

        self.ausgabe_wahl = AusgabeWahl(self)
        self.lauf = StapelLauf(self)
        self.lauf.laeuftGeaendert.connect(self._laeuft_geaendert)
        self.lauf.laufBeendet.connect(self._lauf_beendet)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addWidget(paar)
        layout.addWidget(ordner)
        layout.addWidget(self.feld_auslassen)
        layout.addWidget(self.ausgabe_wahl)
        layout.addWidget(self.lauf, 1)

    # -- Auswahl / selection -------------------------------------------------

    def _original_waehlen(self) -> None:
        p = einzeln_oeffnen_dialog(self, self.tr("Original (Scan) wählen"), self.tr("PDF-Datei (*.pdf)"))
        if p is not None:
            self.paar_setzen(original=p)

    def _ocr_waehlen(self) -> None:
        p = einzeln_oeffnen_dialog(self, self.tr("OCR-Fassung wählen"), self.tr("PDF-Datei (*.pdf)"))
        if p is not None:
            self.paar_setzen(ocr=p)

    def paar_setzen(self, original: Path | None = None, ocr: Path | None = None) -> None:
        if original is not None:
            self._original = Path(original)
            self._orig_anzeige.setText(str(original))
        if ocr is not None:
            self._ocr = Path(ocr)
            self._ocr_anzeige.setText(str(ocr))

    def _original_ordner_waehlen(self) -> None:
        o = ordner_dialog(self, self.tr("Ordner mit den Originalen wählen"))
        if o is not None:
            self.ordner_setzen(original=o)

    def _ocr_ordner_waehlen(self) -> None:
        o = ordner_dialog(self, self.tr("Ordner mit den OCR-Fassungen wählen"))
        if o is not None:
            self.ordner_setzen(ocr=o)

    def ordner_setzen(self, original: Path | None = None, ocr: Path | None = None) -> None:
        if original is not None:
            self._original_ordner = Path(original)
            self._oo_anzeige.setText(str(original))
        if ocr is not None:
            self._ocr_ordner = Path(ocr)
            self._oc_anzeige.setText(str(ocr))

    # -- Ablauf / flow -------------------------------------------------------

    def _laeuft_geaendert(self, laeuft: bool) -> None:
        for w in (self.btn_paar, self.btn_ordner, self.ausgabe_wahl, self.feld_auslassen):
            w.setEnabled(not laeuft)

    def _lauf_beendet(self, abgebrochen: bool) -> None:
        einblenden(self, self.tr("Abgebrochen") if abgebrochen else self.tr("Fertig"),
                   self.lauf.zusammenfassung())

    def _ziel_pruefen(self, ausgabe: stapel.Ausgabe, quellordner: Path) -> bool:
        if ausgabe.zielordner is not None and ausgabe.zielordner.resolve() == quellordner.resolve():
            QMessageBox.warning(self, self.tr("Zielordner = Quellordner"), self.tr(
                "Der Zielordner ist der Ordner der Originale. Bitte einen anderen Zielordner wählen "
                "oder „Originale ersetzen (vorher Sicherungskopie)“."))
            return False
        if ausgabe.zielordner is None:
            antwort = QMessageBox.question(
                self, self.tr("Originale ersetzen"),
                self.tr("Die Originale werden durch die Fassung mit Textschicht ersetzt und vorher nach\n"
                        "{0}\ngesichert. Fortfahren?").format(ausgabe.sicherungsordner),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            return antwort == QMessageBox.StandardButton.Yes
        return True

    def paar_starten(self) -> bool:
        if self._original is None or self._ocr is None:
            einblenden(self, self.tr("Dateien fehlen"),
                       self.tr("Bitte Original und OCR-Fassung wählen."))
            return False
        if self._original.resolve() == self._ocr.resolve():
            einblenden(self, self.tr("Dieselbe Datei"),
                       self.tr("Original und OCR-Fassung sind dieselbe Datei."))
            return False
        ausgabe = self.ausgabe_wahl.ausgabe(self._original.parent)
        if ausgabe is None or not self._ziel_pruefen(ausgabe, self._original.parent):
            return False
        return self._starten([(self._original, self._ocr)], ausgabe)

    def ordner_starten(self) -> bool:
        if self._original_ordner is None or self._ocr_ordner is None:
            einblenden(self, self.tr("Ordner fehlen"),
                       self.tr("Bitte den Ordner der Originale und den der OCR-Fassungen wählen."))
            return False
        if self._original_ordner.resolve() == self._ocr_ordner.resolve():
            einblenden(self, self.tr("Derselbe Ordner"),
                       self.tr("Originale und OCR-Fassungen müssen in verschiedenen Ordnern liegen."))
            return False
        ausgabe = self.ausgabe_wahl.ausgabe(self._original_ordner)
        if ausgabe is None or not self._ziel_pruefen(ausgabe, self._original_ordner):
            return False
        rekursiv = self.feld_unterordner.isChecked()
        ausschluss = [p for p in (ausgabe.zielordner, ausgabe.sicherungsordner, self._ocr_ordner) if p is not None]
        originale = stapel.pdfs_sammeln(self._original_ordner, rekursiv, ausschluss)
        if not originale:
            einblenden(self, self.tr("Keine Dateien"), self.tr("Im Ordner der Originale liegen keine PDF-Dateien."))
            return False
        index = stapel.namensindex(stapel.pdfs_sammeln(self._ocr_ordner, rekursiv))
        paare = [(o, stapel.partner_finden(o, self._original_ordner, self._ocr_ordner, index)) for o in originale]
        return self._starten(paare, ausgabe)

    def _starten(self, paare: list[tuple[Path, Path | None]], ausgabe: stapel.Ausgabe) -> bool:
        auslassen = self.feld_auslassen.isChecked()

        def je_paar(paar, abbrechen, fortschritt):
            original, ocr = paar
            return textschicht_uebertragen(original, ocr, ausgabe, auslassen, abbrechen, fortschritt)

        return self.lauf.starten(paare, je_paar)
