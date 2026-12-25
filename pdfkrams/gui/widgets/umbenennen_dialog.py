"""
DE: Dialog zum Umbenennen von Dateien in einem Ordner auf der Festplatte --
    unabhaengig von der gemeinsamen Dateiliste der App. Zeigt immer erst
    eine Vorschau (alter Name -> neuer Name), bevor tatsaechlich etwas auf
    der Platte veraendert wird, und prueft vorher auf Namenskollisionen mit
    bereits vorhandenen Dateien.

EN: Dialog for renaming files in a folder on disk -- independent of the
    app's shared file list. Always shows a preview first (old name -> new
    name) before actually changing anything on disk, and checks beforehand
    for name collisions with files that already exist.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.gui.widgets.datei_dialoge import ordner_dialog
from pdfkrams.core.datei_umbenennen import (
    DATUM_AELTESTES,
    DATUM_ERSTELLT,
    DATUM_GEAENDERT,
    DATUM_KEINS,
    NACH_DATUM,
    NACH_NAME,
    dateien_sammeln,
    kollisionen,
    plan_ausfuehren,
    sortieren,
    baukasten_plan,
    umbenennungsplan,
)
from pdfkrams.einstellungen import DATUMSFORMATE, einstellungen
from pdfkrams.gui.widgets.namensbaukasten_dialog import NamensbaukastenWidget
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

# DE: Sortierart -> (unuebersetzter) Anzeigename -- Auswahl per
#     currentData() statt currentText(), damit sie sprachunabhaengig funktioniert.
# EN: Sort kind -> (untranslated) display name -- selected via
#     currentData() instead of currentText(), so it's language-independent.
_SORTIERUNG_ANZEIGE = {
    NACH_DATUM: "Datum (Aufnahme-/Erstellungszeit)",
    NACH_NAME: "Name (natürliche Sortierung)",
}

# DE: Datumsquelle fuer den Anhang " JJ-MM" -> Anzeigename.
# EN: Date source for the " YY-MM" suffix -> display name.
_DATUM_ANZEIGE = {
    DATUM_KEINS: "kein Datum anhängen",
    DATUM_ERSTELLT: "Erstellungs-/Aufnahmedatum anhängen",
    DATUM_AELTESTES: "ältestes Erstellungsdatum der PDF anhängen (auch aus Teilen)",
    DATUM_GEAENDERT: "Änderungsdatum anhängen",
}

# DE: Benennungsart (seit 2.0): klassisch nummerieren oder Namensbaukasten.
# EN: Naming mode (since 2.0): classic numbering or name builder.
_ART_NUMMER = "nummer"
_ART_BAUKASTEN = "baukasten"


class _UmbenennenDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Dateien auf der Platte umbenennen"))
        self.resize(700, 600)
        self._plan = []
        # DE: Zwischenspeicher fuer die Live-Vorschau: gesammelte Dateien je
        #     Ordner, Sortierergebnis und Zeitstempel -- damit jeder
        #     Tastendruck im Basisnamen nicht alle Dateien neu einliest.
        # EN: Cache for the live preview: collected files per folder, sort
        #     result and timestamps -- so each keystroke in the base name
        #     doesn't re-read every file.
        self._dateien_cache: dict[tuple[str, str], list[Path]] = {}
        self._zeit_cache: dict = {}
        self._live_timer = QTimer(self)
        self._live_timer.setSingleShot(True)
        self._live_timer.setInterval(250)
        self._live_timer.timeout.connect(lambda: self._vorschau_aktualisieren(still=True))
        # DE: Cmd+W schliesst dieses Fenster -- siehe die ausfuehrliche
        #     Begruendung in gui/einstellungen_dialog.py.
        # EN: Cmd+W closes this window -- see the detailed rationale in
        #     gui/einstellungen_dialog.py.
        QShortcut(QKeySequence.StandardKey.Close, self, activated=self.close)

        self._ordner_feld = QLineEdit()
        self._ordner_feld.setReadOnly(True)
        btn_ordner = QPushButton(self.tr("Wählen …"))
        btn_ordner.clicked.connect(self._ordner_waehlen)
        ordner_zeile = QHBoxLayout()
        ordner_zeile.addWidget(self._ordner_feld)
        ordner_zeile.addWidget(btn_ordner)

        self._sortierung_feld = QComboBox()
        for art, anzeige in _SORTIERUNG_ANZEIGE.items():
            self._sortierung_feld.addItem(self.tr(anzeige), art)

        self._basis_feld = QLineEdit()
        self._basis_feld.setPlaceholderText(self.tr("optional, z. B. SEL_UNIMAT4070"))

        self._start_feld = QSpinBox()
        self._start_feld.setRange(0, 999999)
        self._start_feld.setValue(1)

        self._stellen_feld = QSpinBox()
        self._stellen_feld.setRange(1, 8)
        self._stellen_feld.setValue(4)

        self._an_ort_feld = QCheckBox(self.tr("An Ort und Stelle umbenennen"))
        self._an_ort_feld.setChecked(True)
        self._an_ort_feld.toggled.connect(self._an_ort_umgeschaltet)

        self._zielordner_feld = QLineEdit()
        self._zielordner_feld.setReadOnly(True)
        self._zielordner_feld.setEnabled(False)
        self._btn_zielordner = QPushButton(self.tr("Zielordner wählen …"))
        self._btn_zielordner.setEnabled(False)
        self._btn_zielordner.clicked.connect(self._zielordner_waehlen)
        zielordner_zeile = QHBoxLayout()
        zielordner_zeile.addWidget(self._zielordner_feld)
        zielordner_zeile.addWidget(self._btn_zielordner)

        self._kopieren_feld = QCheckBox(self.tr("Kopieren statt verschieben"))

        self._datum_feld = QComboBox()
        for quelle, anzeige in _DATUM_ANZEIGE.items():
            self._datum_feld.addItem(self.tr(anzeige), quelle)
        self._datum_feld.setToolTip(
            self.tr("Hängt an jeden neuen Namen das Datum der jeweiligen Datei an, z. B. "
                   "„SEL_0001 26-10“. Erstellungs-/Aufnahmedatum: Aufnahmezeit aus dem Bild, "
                   "sonst das Erstelldatum in der PDF, sonst das Erstelldatum der Datei. Die "
                   "Datums-Stempel der Dateien selbst werden dabei NICHT verändert.")
        )

        # DE: Live-Vorschau: jede Aenderung stoesst (verzoegert) eine neue
        #     Vorschau an.
        # EN: Live preview: every change (debounced) triggers a new preview.
        # DE: Datumsformat (Vorgabe aus den Einstellungen).
        # EN: Date format (default from the settings).
        self._datumsformat_feld = QComboBox()
        for code, name in DATUMSFORMATE.items():
            if code != "eigen" or einstellungen.datumsformat() == "eigen":
                self._datumsformat_feld.addItem(self.tr(name), code)
        self._datumsformat_feld.setCurrentIndex(max(0, self._datumsformat_feld.findData(einstellungen.datumsformat())))
        self._datumsformat_feld.currentIndexChanged.connect(self._live_anstossen)

        self._art_feld = QComboBox()
        self._art_feld.addItem(self.tr("Basisname + laufende Nummer (+ Datum)"), _ART_NUMMER)
        self._art_feld.addItem(self.tr("Namensbaukasten (aus den Archivangaben der PDFs)"), _ART_BAUKASTEN)
        self._art_feld.currentIndexChanged.connect(self._art_umgeschaltet)
        self._baukasten = NamensbaukastenWidget(mit_werten=False)
        self._baukasten.geaendert.connect(self._live_anstossen)
        self._baukasten.setVisible(False)

        self._sortierung_feld.currentIndexChanged.connect(self._live_anstossen)
        self._basis_feld.textChanged.connect(self._live_anstossen)
        self._start_feld.valueChanged.connect(self._live_anstossen)
        self._stellen_feld.valueChanged.connect(self._live_anstossen)
        self._datum_feld.currentIndexChanged.connect(self._live_anstossen)
        self._an_ort_feld.toggled.connect(self._live_anstossen)

        formular = QFormLayout()
        formular.addRow(self.tr("Ordner:"), ordner_zeile)
        formular.addRow(self.tr("Sortierung:"), self._sortierung_feld)
        formular.addRow(self.tr("Benennung:"), self._art_feld)
        formular.addRow(self._baukasten)
        formular.addRow(self.tr("Basisname:"), self._basis_feld)
        formular.addRow(self.tr("Startnummer:"), self._start_feld)
        formular.addRow(self.tr("Stellen:"), self._stellen_feld)
        formular.addRow(self.tr("Datum:"), self._datum_feld)
        formular.addRow(self.tr("Datumsformat:"), self._datumsformat_feld)
        formular.addRow(self._an_ort_feld)
        formular.addRow(self.tr("Zielordner:"), zielordner_zeile)
        formular.addRow(self._kopieren_feld)

        btn_vorschau = QPushButton(self.tr("Vorschau aktualisieren"))
        btn_vorschau.clicked.connect(lambda: self._vorschau_aktualisieren(still=False))

        self._vorschau_liste = QListWidget()

        self._hinweis = QLabel(
            self.tr("Ordner wählen -- die Vorschau (alter Name -> neuer Name) aktualisiert sich "
                   "bei jeder Änderung sofort. „Vorschau aktualisieren“ liest den Ordner neu ein. "
                   "Es wird nichts überschrieben; bei Namenskollisionen wird vorher gewarnt.")
        )
        self._hinweis.setWordWrap(True)

        knoepfe = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._btn_ausfuehren = knoepfe.addButton(self.tr("Jetzt umbenennen"), QDialogButtonBox.ButtonRole.AcceptRole)
        self._btn_ausfuehren.setEnabled(False)
        knoepfe.rejected.connect(self.reject)
        self._btn_ausfuehren.clicked.connect(self._ausfuehren)

        layout = QVBoxLayout(self)
        layout.addWidget(self._hinweis)
        layout.addLayout(formular)
        layout.addWidget(btn_vorschau)
        layout.addWidget(self._vorschau_liste, 1)
        layout.addWidget(knoepfe)

    def _art_umgeschaltet(self, _index: int) -> None:
        """DE: Namensbaukasten ein-/ausblenden; im Baukasten-Modus ist das
            Datum der Ersatz fuer ein fehlendes Ausgabedatum.
        EN: Show/hide the name builder; in builder mode the date is the
            fallback for a missing issue date."""
        baukasten = self._art_feld.currentData() == _ART_BAUKASTEN
        self._baukasten.setVisible(baukasten)
        self._basis_feld.setEnabled(not baukasten)
        self._datumsformat_feld.setEnabled(not baukasten)
        if baukasten and self._datum_feld.currentData() == DATUM_KEINS:
            self._datum_feld.setCurrentIndex(self._datum_feld.findData(DATUM_AELTESTES))
        if baukasten:
            self.resize(max(self.width(), 820), max(self.height(), 820))
        self._live_anstossen()

    def _an_ort_umgeschaltet(self, an: bool) -> None:
        self._zielordner_feld.setEnabled(not an)
        self._btn_zielordner.setEnabled(not an)
        if an:
            self._zielordner_feld.clear()

    def _ordner_waehlen(self) -> None:
        ordner = ordner_dialog(self, self.tr("Ordner wählen"))
        if ordner is not None:
            self._ordner_feld.setText(str(ordner))
            self._dateien_cache.clear()
            self._vorschau_aktualisieren(still=True)

    def _zielordner_waehlen(self) -> None:
        ordner = ordner_dialog(self, self.tr("Zielordner wählen"))
        if ordner is not None:
            self._zielordner_feld.setText(str(ordner))
            self._live_anstossen()

    def _live_anstossen(self, *_args) -> None:
        if self._ordner_feld.text():
            self._live_timer.start()

    def _vorschau_aktualisieren(self, still: bool = False) -> None:
        """DE: Vorschau neu berechnen. `still=True` (Live-Vorschau): keine
            Meldungsfenster, Dateiliste aus dem Zwischenspeicher. Der Knopf
            "Vorschau aktualisieren" liest den Ordner dagegen frisch ein.
        EN: Recompute the preview. `still=True` (live preview): no message
            boxes, file list from the cache. The "Refresh preview" button
            instead re-reads the folder."""
        self._plan = []
        self._btn_ausfuehren.setEnabled(False)
        self._vorschau_liste.clear()

        if not self._ordner_feld.text():
            if not still:
                einblenden(self, self.tr("Kein Ordner"), self.tr("Bitte zuerst einen Ordner wählen."))
            return

        ordner = Path(self._ordner_feld.text())
        art = self._sortierung_feld.currentData()
        schluessel = (str(ordner), art)
        if not still:
            self._dateien_cache.clear()
            self._zeit_cache.clear()
        if schluessel not in self._dateien_cache:
            dateien = dateien_sammeln(ordner)
            self._dateien_cache[schluessel] = [f for f, _quelle in sortieren(dateien, art)] if dateien else []
        sortiert = self._dateien_cache[schluessel]
        if not sortiert:
            if not still:
                einblenden(
                    self, self.tr("Keine Dateien"), self.tr("Keine passenden Dateien in diesem Ordner gefunden.")
                )
            return

        zielordner = None if self._an_ort_feld.isChecked() else (
            Path(self._zielordner_feld.text()) if self._zielordner_feld.text() else None
        )
        if self._art_feld.currentData() == _ART_BAUKASTEN:
            v = self._baukasten.voreinstellung()
            self._plan = baukasten_plan(
                sortiert, v, self._start_feld.value(), self._stellen_feld.value(), zielordner,
                datum_quelle=self._datum_feld.currentData(), datumsformat=einstellungen.datumsformat(),
                datumsmuster=einstellungen.datumsmuster(), sprache=einstellungen.sprache(), cache=self._zeit_cache,
            )
        else:
            self._plan = umbenennungsplan(
                sortiert, self._basis_feld.text().strip(), self._start_feld.value(),
                self._stellen_feld.value(), zielordner,
                datum_quelle=self._datum_feld.currentData(), zeitstempel_cache=self._zeit_cache,
                datumsformat=self._datumsformat_feld.currentData(), datumsmuster=einstellungen.datumsmuster(),
                sprache=einstellungen.sprache(),
            )

        for eintrag in self._plan:
            self._vorschau_liste.addItem(self.tr("{0}  →  {1}").format(eintrag.alt.name, eintrag.neu.name))

        self._btn_ausfuehren.setEnabled(True)

    def _ausfuehren(self) -> None:
        if not self._plan:
            return
        ueberschneidungen = kollisionen(self._plan, self._kopieren_feld.isChecked())
        if ueberschneidungen:
            QMessageBox.warning(
                self, self.tr("Namenskollision"),
                self.tr("Diese Zieldateien existieren bereits und würden überschrieben "
                       "werden -- abgebrochen, bitte Startnummer/Basisname anpassen:\n{0}"
                       ).format("\n".join(p.name for p in ueberschneidungen[:10])),
            )
            return

        aktion = self.tr("kopiert") if self._kopieren_feld.isChecked() else self.tr("umbenannt/verschoben")
        antwort = QMessageBox.question(
            self, self.tr("Wirklich umbenennen?"),
            self.tr("{0} Dateien werden jetzt {1}. Das lässt sich nicht "
                   "rückgängig machen. Fortfahren?").format(len(self._plan), aktion),
        )
        if antwort != QMessageBox.StandardButton.Yes:
            return

        try:
            plan_ausfuehren(self._plan, self._kopieren_feld.isChecked())
        except Exception as exc:  # noqa: BLE001 -- Fehler dem Nutzer verstaendlich zeigen
            QMessageBox.critical(self, self.tr("Fehlgeschlagen"), str(exc))
            return

        einblenden(self, self.tr("Fertig"), self.tr("{0} Dateien {1}.").format(len(self._plan), aktion))
        self.accept()


def umbenennen_dialog_oeffnen(parent: QWidget) -> None:
    """DE: Den Umbenennen-Dialog anzeigen.
    EN: Show the rename dialog."""
    _UmbenennenDialog(parent).exec()
