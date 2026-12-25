"""
DE: Namensbaukasten in der Oberflaeche. `NamensbaukastenWidget` zeigt alle
    Namensteile (siehe core/namensbaukasten.py) in einer Tabelle: per Klick
    auf "verwenden" auswaehlen (bekommt automatisch die naechste Position),
    Reihenfolge per Ziffer in der Spalte "Pos.", optionaler Vorsatz (z. B.
    "V " vor der Version) und Trenner danach. Benannte Voreinstellungen
    lassen sich speichern, laden und loeschen. Das Widget wird im Dialog
    "Speichern unter" (`NamensbaukastenDialog`) und im Batch-Umbenennen
    benutzt -- dort ohne Wertspalte, weil die Werte je Datei verschieden
    sind.

EN: Name builder in the UI. `NamensbaukastenWidget` shows all name parts
    (see core/namensbaukasten.py) in a table: select via a click on "use"
    (automatically gets the next position), order via a digit in the "Pos."
    column, optional prefix (e.g. "V " before the version) and separator
    after it. Named presets can be saved, loaded and deleted. The widget is
    used in the "Save As" dialog (`NamensbaukastenDialog`) and in batch
    renaming -- there without the value column, since the values differ per
    file.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import archivangaben
from pdfkrams.core import namensbaukasten as nb
from pdfkrams.einstellungen import DATUMSFORMATE, einstellungen

_SP_VERWENDEN, _SP_POS, _SP_TEIL, _SP_WERT, _SP_VORSATZ, _SP_TRENNER = range(6)


class NamensbaukastenWidget(QWidget):
    """DE: Tabelle der Namensteile + Voreinstellungen + Datumsformat.
        `werte` = aktuelle Werte (nur fuer Anzeige/Bearbeitung in der
        Wertspalte, falls `mit_werten`). Signal `geaendert` bei jeder
        Aenderung.
    EN: Table of name parts + presets + date format. `werte` = current
        values (only for display/editing in the value column if
        `mit_werten`). Signal `geaendert` on every change."""

    geaendert = Signal()

    def __init__(self, werte: dict[str, str] | None = None, mit_werten: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._werte = dict(werte or {})
        self._mit_werten = mit_werten
        self._laedt = False
        self._voreinstellungen = einstellungen.namens_voreinstellungen()

        self._vorwahl = QComboBox()
        self._vorwahl.currentIndexChanged.connect(self._voreinstellung_gewaehlt)
        btn_speichern = QPushButton(self.tr("Speichern als …"))
        btn_speichern.setToolTip(self.tr("Aktuelle Zusammenstellung als benannte Voreinstellung speichern"))
        btn_speichern.clicked.connect(self._voreinstellung_speichern)
        btn_loeschen = QPushButton(self.tr("Löschen"))
        btn_loeschen.clicked.connect(self._voreinstellung_loeschen)
        kopf = QHBoxLayout()
        kopf.addWidget(QLabel(self.tr("Voreinstellung:")))
        kopf.addWidget(self._vorwahl, 1)
        kopf.addWidget(btn_speichern)
        kopf.addWidget(btn_loeschen)

        self._tabelle = QTableWidget(0, 6)
        self._tabelle.setHorizontalHeaderLabels([
            self.tr("verwenden"), self.tr("Pos."), self.tr("Namensteil"), self.tr("Wert"),
            self.tr("Vorsatz"), self.tr("Trenner danach")])
        self._tabelle.verticalHeader().setVisible(False)
        self._tabelle.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        kopfzeile = self._tabelle.horizontalHeader()
        kopfzeile.setSectionResizeMode(_SP_TEIL, QHeaderView.ResizeMode.ResizeToContents)
        kopfzeile.setSectionResizeMode(_SP_WERT, QHeaderView.ResizeMode.Stretch)
        self._tabelle.setColumnHidden(_SP_WERT, not mit_werten)
        if not mit_werten:
            kopfzeile.setSectionResizeMode(_SP_TEIL, QHeaderView.ResizeMode.Stretch)

        self._datumsformat = QComboBox()
        self._datumsformat.addItem(self.tr("wie in den Einstellungen"), "")
        for code, name in DATUMSFORMATE.items():
            self._datumsformat.addItem(self.tr(name), code)
        self._datumsformat.currentIndexChanged.connect(self._sonstiges_geaendert)
        self._muster = QLineEdit()
        self._muster.setPlaceholderText(self.tr("eigenes Muster, z. B. TT.MM.JJJJ"))
        self._muster.textChanged.connect(self._sonstiges_geaendert)
        self._freitext = QLineEdit()
        self._freitext.setPlaceholderText(self.tr("Text für den Namensteil „Freier Text“"))
        self._freitext.textChanged.connect(self._sonstiges_geaendert)

        unten = QFormLayout()
        datumszeile = QHBoxLayout()
        datumszeile.addWidget(self._datumsformat, 1)
        datumszeile.addWidget(self._muster, 1)
        unten.addRow(self.tr("Datumsformat:"), datumszeile)
        unten.addRow(self.tr("Freier Text:"), self._freitext)

        hilfe = QLabel(self.tr("Namensteil per Häkchen auswählen -- er bekommt die nächste Position. "
                               "Reihenfolge über die Ziffer in „Pos.“ ändern. Leere Teile fallen samt "
                               "Vorsatz und Trenner weg."))
        hilfe.setWordWrap(True)
        hilfe.setStyleSheet("color: gray;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(kopf)
        layout.addWidget(hilfe)
        layout.addWidget(self._tabelle, 1)
        layout.addLayout(unten)

        self._vorwahl_fuellen(einstellungen.namens_voreinstellung_aktiv())

    # -- Voreinstellungen / presets ------------------------------------------

    def _vorwahl_fuellen(self, aktiv: str) -> None:
        self._vorwahl.blockSignals(True)
        self._vorwahl.clear()
        for v in self._voreinstellungen:
            self._vorwahl.addItem(v.name)
        index = max(0, self._vorwahl.findText(aktiv))
        self._vorwahl.setCurrentIndex(index)
        self._vorwahl.blockSignals(False)
        self._voreinstellung_gewaehlt(index)

    def _voreinstellung_gewaehlt(self, index: int) -> None:
        if not 0 <= index < len(self._voreinstellungen):
            return
        v = self._voreinstellungen[index].vollstaendig()
        einstellungen.namens_voreinstellung_aktiv_setzen(v.name)
        self._laedt = True
        try:
            self._tabelle.setRowCount(len(v.teile))
            for zeile, teil in enumerate(v.teile):
                self._zeile_setzen(zeile, teil)
            i = self._datumsformat.findData(v.datumsformat)
            self._datumsformat.setCurrentIndex(max(0, i))
            self._muster.setText(v.eigenes_muster)
            self._freitext.setText(v.freitext)
        finally:
            self._laedt = False
        self._muster.setEnabled(self._datumsformat.currentData() == "eigen")
        self.geaendert.emit()

    def _zeile_setzen(self, zeile: int, teil: nb.Namensteil) -> None:
        haken = QCheckBox()
        haken.setChecked(teil.position > 0)
        haken.toggled.connect(lambda an, z=zeile: self._verwenden_umgeschaltet(z, an))
        zelle = QWidget()
        zl = QHBoxLayout(zelle)
        zl.setContentsMargins(6, 0, 0, 0)
        zl.addWidget(haken)
        self._tabelle.setCellWidget(zeile, _SP_VERWENDEN, zelle)

        pos = QSpinBox()
        pos.setRange(0, len(nb.TEILE))
        pos.setSpecialValueText("–")
        pos.setValue(teil.position)
        pos.valueChanged.connect(lambda wert, z=zeile: self._position_geaendert(z, wert))
        self._tabelle.setCellWidget(zeile, _SP_POS, pos)

        name = QTableWidgetItem(self.tr(nb.TEILE[teil.feld]))
        name.setData(Qt.ItemDataRole.UserRole, teil.feld)
        name.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self._tabelle.setItem(zeile, _SP_TEIL, name)

        wert = QTableWidgetItem(self._werte.get(teil.feld, ""))
        if teil.feld in ("originalname", "nummer", "freitext"):
            wert.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self._tabelle.setItem(zeile, _SP_WERT, wert)
        self._tabelle.setItem(zeile, _SP_VORSATZ, QTableWidgetItem(teil.vorsatz))
        trenner = QTableWidgetItem(teil.trenner.replace(" ", "␣"))
        trenner.setToolTip(self.tr("␣ steht für ein Leerzeichen"))
        self._tabelle.setItem(zeile, _SP_TRENNER, trenner)
        try:
            self._tabelle.itemChanged.disconnect(self._zelle_geaendert)
        except (RuntimeError, TypeError):
            pass
        self._tabelle.itemChanged.connect(self._zelle_geaendert)

    def _haken(self, zeile: int) -> QCheckBox:
        return self._tabelle.cellWidget(zeile, _SP_VERWENDEN).findChild(QCheckBox)

    def _pos(self, zeile: int) -> QSpinBox:
        return self._tabelle.cellWidget(zeile, _SP_POS)

    def _verwenden_umgeschaltet(self, zeile: int, an: bool) -> None:
        if self._laedt:
            return
        if an and self._pos(zeile).value() == 0:
            hoechste = max((self._pos(z).value() for z in range(self._tabelle.rowCount())), default=0)
            self._pos(zeile).setValue(hoechste + 1)
        elif not an:
            self._pos(zeile).setValue(0)
        self.geaendert.emit()

    def _position_geaendert(self, zeile: int, wert: int) -> None:
        if self._laedt:
            return
        self._laedt = True
        try:
            self._haken(zeile).setChecked(wert > 0)
        finally:
            self._laedt = False
        self.geaendert.emit()

    def _zelle_geaendert(self, item: QTableWidgetItem) -> None:
        if self._laedt:
            return
        if item.column() == _SP_WERT:
            feld = self._tabelle.item(item.row(), _SP_TEIL).data(Qt.ItemDataRole.UserRole)
            self._werte[feld] = item.text()
        self.geaendert.emit()

    def _sonstiges_geaendert(self, *_args) -> None:
        self._muster.setEnabled(self._datumsformat.currentData() == "eigen")
        if not self._laedt:
            self.geaendert.emit()

    def voreinstellung(self) -> nb.Voreinstellung:
        """DE: Aktuelle Zusammenstellung (Name = gewaehlte Voreinstellung).
        EN: Current combination (name = selected preset)."""
        teile = []
        for zeile in range(self._tabelle.rowCount()):
            feld = self._tabelle.item(zeile, _SP_TEIL).data(Qt.ItemDataRole.UserRole)
            trenner = (self._tabelle.item(zeile, _SP_TRENNER).text() if self._tabelle.item(zeile, _SP_TRENNER)
                       else " ").replace("␣", " ")
            vorsatz = self._tabelle.item(zeile, _SP_VORSATZ).text() if self._tabelle.item(zeile, _SP_VORSATZ) else ""
            teile.append(nb.Namensteil(feld, self._pos(zeile).value(), vorsatz, trenner))
        return nb.Voreinstellung(self._vorwahl.currentText(), teile, self._datumsformat.currentData() or "",
                                 self._muster.text(), self._freitext.text())

    def werte(self) -> dict[str, str]:
        return dict(self._werte)

    def werte_setzen(self, werte: dict[str, str]) -> None:
        self._werte = dict(werte)
        self._laedt = True
        try:
            for zeile in range(self._tabelle.rowCount()):
                feld = self._tabelle.item(zeile, _SP_TEIL).data(Qt.ItemDataRole.UserRole)
                self._tabelle.item(zeile, _SP_WERT).setText(self._werte.get(feld, ""))
        finally:
            self._laedt = False
        self.geaendert.emit()

    def name(self, werte: dict[str, str] | None = None) -> str:
        """DE: Name (ohne Endung) fuer `werte` (Vorgabe: die eigenen).
        EN: Name (without extension) for `werte` (default: own ones)."""
        return nb.name_bauen(self.voreinstellung(), self._werte if werte is None else werte,
                             einstellungen.datumsformat(), einstellungen.datumsmuster(), einstellungen.sprache())

    def _voreinstellung_speichern(self) -> None:
        name, ok = QInputDialog.getText(self, self.tr("Voreinstellung speichern"), self.tr("Name:"),
                                        text=self._vorwahl.currentText())
        name = name.strip()
        if not ok or not name:
            return
        neu = self.voreinstellung()
        neu.name = name
        neu.teile = [t for t in neu.teile if t.position > 0 or t.vorsatz or t.trenner != " "]
        self._voreinstellungen = [v for v in self._voreinstellungen if v.name != name] + [neu]
        einstellungen.namens_voreinstellungen_setzen(self._voreinstellungen)
        self._vorwahl_fuellen(name)

    def _voreinstellung_loeschen(self) -> None:
        name = self._vorwahl.currentText()
        if QMessageBox.question(self, self.tr("Voreinstellung löschen"),
                                self.tr("Voreinstellung „{0}“ löschen?").format(name)) != QMessageBox.StandardButton.Yes:
            return
        self._voreinstellungen = [v for v in self._voreinstellungen if v.name != name]
        einstellungen.namens_voreinstellungen_setzen(self._voreinstellungen)
        # DE: Die Archiv-Vorlage kommt beim Neuladen automatisch wieder.
        # EN: The archive template comes back automatically on reload.
        self._voreinstellungen = einstellungen.namens_voreinstellungen()
        self._vorwahl_fuellen(self._voreinstellungen[0].name)


class NamensbaukastenDialog(QDialog):
    """DE: Vor dem Speichern-Dialog: Namen aus den Archivangaben bauen. Die
        Werte in der Tabelle sind die Archivangaben des Dokuments und dort
        direkt korrigierbar (wirken auf das Dokument zurueck). Ergebnis:
        `dateiname()` (mit .pdf) oder leer bei Abbruch.
    EN: Before the save dialog: build a name from the archive details. The
        values in the table are the document's archive details and can be
        corrected there directly (written back to the document). Result:
        `dateiname()` (with .pdf) or empty on cancel."""

    def __init__(self, werte: dict[str, str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Dateiname zusammenstellen"))
        self.resize(760, 560)
        self.baukasten = NamensbaukastenWidget(werte, mit_werten=True)
        self._ergebnis = QLineEdit()
        self._ergebnis.setPlaceholderText(self.tr("Dateiname"))
        self._von_hand = False
        self._ergebnis.textEdited.connect(lambda _t: setattr(self, "_von_hand", True))
        self.baukasten.geaendert.connect(self._aktualisieren)
        self._nicht_mehr = QCheckBox(self.tr("Namensbaukasten beim Speichern nicht mehr zeigen "
                                             "(wieder einschaltbar in den Einstellungen)"))

        knoepfe = QDialogButtonBox()
        weiter = knoepfe.addButton(self.tr("Weiter zum Speichern …"), QDialogButtonBox.ButtonRole.AcceptRole)
        weiter.setDefault(True)
        knoepfe.addButton(QDialogButtonBox.StandardButton.Cancel)
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.baukasten, 1)
        zeile = QHBoxLayout()
        zeile.addWidget(QLabel(self.tr("Ergebnis:")))
        zeile.addWidget(self._ergebnis, 1)
        zeile.addWidget(QLabel(".pdf"))
        layout.addLayout(zeile)
        layout.addWidget(self._nicht_mehr)
        layout.addWidget(knoepfe)
        self._aktualisieren()

    def _aktualisieren(self) -> None:
        if not self._von_hand:
            self._ergebnis.setText(self.baukasten.name())

    def accept(self) -> None:  # noqa: D401
        if self._nicht_mehr.isChecked():
            einstellungen.namensbaukasten_beim_speichern_setzen(False)
        super().accept()

    def dateiname(self) -> str:
        name = nb.dateiname_saeubern(self._ergebnis.text())
        return f"{name}.pdf" if name else ""

    def archivwerte(self) -> dict[str, str]:
        """DE: Die (ggf. korrigierten) Archivangaben aus der Wertspalte.
        EN: The (possibly corrected) archive details from the value column."""
        werte = self.baukasten.werte()
        return {k: werte.get(k, "") for k in archivangaben.SCHLUESSEL}
