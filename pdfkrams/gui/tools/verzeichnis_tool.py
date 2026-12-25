"""
DE: Werkzeug "Verzeichniseditor": erkennt gedruckte Inhaltsverzeichnisse
    im Dokument, ordnet die gedruckten Seitenzahlen den Seiten der Liste zu
    (Seitenbeschriftungen, automatischer oder von Hand gesetzter Versatz,
    Titelsuche) und erzeugt daraus Lesezeichen und/oder klickbare Links
    auf den Verzeichnisseiten. Die Eintraege sind in einer Tabelle
    bearbeitbar (Titel, Ebene, gedruckte Seite, Zielseite). Die Logik
    liegt Qt-frei in core/verzeichnis.py.

EN: "Contents editor" tool: detects printed tables of contents in the
    document, maps the printed page numbers to pages of the list (page
    labels, automatic or manual offset, title search) and creates
    bookmarks and/or clickable links on the contents pages from them. The
    entries can be edited in a table (title, level, printed page, target
    page). The logic lives Qt-free in core/verzeichnis.py.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import verzeichnis as vz
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import PageListWidget, vorschau_pixmap
from pdfkrams.gui.widgets.zoom import ZoomBildAnsicht
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

_VORSCHAU_GROESSE = 1400

_SP_TITEL, _SP_EBENE, _SP_GEDRUCKT, _SP_ZIEL, _SP_HINWEIS = range(5)


class _VerzeichnisVorschau(ZoomBildAnsicht):
    """
    DE: Vorschau der Verzeichnisseite mit den erkannten Zeilenrahmen
        (Zoom per Pinch/Strg+Rad aus ZoomBildAnsicht). Der gewaehlte
        Eintrag wird hervorgehoben, unsichere Eintraege orange.
    EN: Preview of the contents page with the detected line frames (zoom
        via pinch/Ctrl+wheel from ZoomBildAnsicht). The selected entry is
        highlighted, uncertain entries orange.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.rahmen: list[tuple[tuple[float, float, float, float], bool, bool]] = []

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        ziel = self._bild_rechteck()
        if ziel.isEmpty() or not self.rahmen:
            return
        painter = QPainter(self)
        for (x0, y0, x1, y1), sicher, gewaehlt in self.rahmen:
            farbe = QColor(40, 120, 220) if sicher else QColor(230, 140, 0)
            r = QRectF(ziel.left() + x0 * ziel.width(), ziel.top() + y0 * ziel.height(),
                       (x1 - x0) * ziel.width(), (y1 - y0) * ziel.height())
            painter.setPen(QPen(farbe, 2 if gewaehlt else 1))
            fuellung = QColor(farbe)
            fuellung.setAlpha(90 if gewaehlt else 30)
            painter.setBrush(QBrush(fuellung))
            painter.drawRect(r)


class VerzeichnisToolWidget(QWidget):
    """
    DE: GUI-Seite des Verzeichniseditors.
    EN: GUI page of the contents editor.
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._eintraege: list[vz.Eintrag] = []
        self._verzeichnisseiten: list[int] = []  # DE: uids / EN: uids
        self._fuellt = False
        self._vorschau_uid = None

        hinweis = QLabel(self.tr(
            "Erkennt ein gedrucktes Inhaltsverzeichnis (Zeilen „Titel …… Seite“) und macht daraus "
            "Lesezeichen und/oder anklickbare Links auf den Verzeichnisseiten. Einträge in der Tabelle "
            "lassen sich vor dem Anwenden korrigieren; orange = Zielseite unsicher."))
        hinweis.setWordWrap(True)

        btn_suchen = QPushButton(self.tr("Verzeichnis suchen"))
        btn_suchen.clicked.connect(self._suchen)
        btn_aktuell = QPushButton(self.tr("Aktuelle Seite(n) als Verzeichnis"))
        btn_aktuell.clicked.connect(self._aktuelle_seiten)
        self._ocr_feld = QCheckBox(self.tr("Seiten ohne Text per Texterkennung lesen"))
        self._ocr_feld.setChecked(True)
        oben = QHBoxLayout()
        oben.addWidget(btn_suchen)
        oben.addWidget(btn_aktuell)
        oben.addWidget(self._ocr_feld)
        oben.addStretch(1)

        self._status = QLabel("")
        self._status.setWordWrap(True)

        # -- Vorschau + Tabelle / preview + table
        self._vorschau = _VerzeichnisVorschau()
        self._vorschau.text_setzen(self.tr("Noch kein Verzeichnis erkannt"))

        self._tabelle = QTableWidget(0, 5)
        self._tabelle.setHorizontalHeaderLabels([
            self.tr("Titel"), self.tr("Ebene"), self.tr("Gedruckt"), self.tr("Zielseite"), self.tr("Hinweis")])
        kopf = self._tabelle.horizontalHeader()
        kopf.setSectionResizeMode(_SP_TITEL, QHeaderView.ResizeMode.Stretch)
        for sp in (_SP_EBENE, _SP_GEDRUCKT, _SP_ZIEL):
            kopf.setSectionResizeMode(sp, QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(_SP_HINWEIS, QHeaderView.ResizeMode.Interactive)
        self._tabelle.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._tabelle.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        # DE: Doppelklick springt zur Zielseite; bearbeitet wird per
        #     Tippen, F2/Eingabe oder Klick auf die gewaehlte Zelle.
        # EN: Double click jumps to the target page; editing happens by
        #     typing, F2/Enter or clicking the selected cell.
        self._tabelle.setEditTriggers(
            QAbstractItemView.EditTrigger.EditKeyPressed | QAbstractItemView.EditTrigger.SelectedClicked
            | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self._tabelle.itemChanged.connect(self._zelle_geaendert)
        self._tabelle.itemDoubleClicked.connect(self._zu_ziel_springen)
        self._tabelle.currentCellChanged.connect(lambda *_: self._vorschau_aktualisieren())

        knoepfe = QHBoxLayout()
        for text, slot in (
            (self.tr("Zeile hinzufügen"), self._zeile_hinzufuegen),
            (self.tr("Löschen"), self._zeile_loeschen),
            (self.tr("Hoch"), lambda: self._zeile_verschieben(-1)),
            (self.tr("Runter"), lambda: self._zeile_verschieben(1)),
            (self.tr("Ausrücken"), lambda: self._ebene_aendern(-1)),
            (self.tr("Einrücken"), lambda: self._ebene_aendern(1)),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            knoepfe.addWidget(b)
        knoepfe.addStretch(1)

        rechts = QWidget()
        rl = QVBoxLayout(rechts)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self._tabelle, 1)
        rl.addLayout(knoepfe)

        teiler = QSplitter(Qt.Orientation.Horizontal)
        teiler.addWidget(self._vorschau)
        teiler.addWidget(rechts)
        teiler.setStretchFactor(0, 2)
        teiler.setStretchFactor(1, 3)

        # -- Versatz / offset
        self._versatz = QSpinBox()
        self._versatz.setRange(-9999, 9999)
        self._versatz.setToolTip(self.tr("PDF-Seite = gedruckte Seitenzahl + Versatz"))
        btn_auto = QPushButton(self.tr("Versatz automatisch bestimmen"))
        btn_auto.clicked.connect(lambda: self._zuordnen(automatisch=True))
        btn_neu = QPushButton(self.tr("Mit diesem Versatz zuordnen"))
        btn_neu.clicked.connect(lambda: self._zuordnen(automatisch=False))
        versatz_zeile = QHBoxLayout()
        versatz_zeile.addWidget(QLabel(self.tr("Versatz:")))
        versatz_zeile.addWidget(self._versatz)
        versatz_zeile.addWidget(btn_auto)
        versatz_zeile.addWidget(btn_neu)
        versatz_zeile.addStretch(1)
        self._begruendung = QLabel("")
        self._begruendung.setWordWrap(True)

        # -- Anwenden / apply
        self._lz_feld = QCheckBox(self.tr("Lesezeichen erzeugen"))
        self._lz_feld.setChecked(True)
        self._lz_modus = QComboBox()
        self._lz_modus.addItem(self.tr("vorhandene ersetzen"), "ersetzen")
        self._lz_modus.addItem(self.tr("vorhandene ergänzen"), "ergaenzen")
        self._lz_feld.toggled.connect(self._lz_modus.setEnabled)
        self._links_feld = QCheckBox(self.tr("Links auf den Verzeichnisseiten"))
        self._links_feld.setChecked(True)
        btn_anwenden = QPushButton(self.tr("Anwenden"))
        btn_anwenden.clicked.connect(self._anwenden)
        unten = QHBoxLayout()
        unten.addWidget(self._lz_feld)
        unten.addWidget(self._lz_modus)
        unten.addWidget(self._links_feld)
        unten.addStretch(1)
        unten.addWidget(btn_anwenden)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addLayout(oben)
        layout.addWidget(self._status)
        layout.addWidget(teiler, 1)
        layout.addLayout(versatz_zeile)
        layout.addWidget(self._begruendung)
        layout.addLayout(unten)

        self.liste.geaendert.connect(self._vorschau_aktualisieren)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._vorschau_aktualisieren()

    # -- Suchen / searching ---------------------------------------------------

    def _quelle(self) -> vz.Textquelle:
        return vz.Textquelle(ocr=self._ocr_feld.isChecked())

    def _suchen(self) -> None:
        seiten = self.liste.seiten()
        if not seiten:
            return
        quelle = self._quelle()
        anzeige = Fortschrittsanzeige(self, self.tr("Verzeichnis wird gesucht …"), min(len(seiten), 40))
        try:
            ergebnis = vz.verzeichnis_suchen(seiten, quelle, fortschritt=anzeige.callback)
            if ergebnis.eintraege:
                anzeige.schliessen()
                anzeige = Fortschrittsanzeige(self, self.tr("Seitenzahlen werden zugeordnet …"), len(seiten))
                zuordnung = vz.zuordnen(seiten, ergebnis.eintraege, quelle,
                                        verzeichnisseiten=ergebnis.seiten, fortschritt=anzeige.callback)
            else:
                zuordnung = None
        except Abgebrochen:
            return
        finally:
            anzeige.schliessen()
            quelle.schliessen()
        if not ergebnis.eintraege:
            self._uebernehmen([], [], None)
            self._status.setText(self.tr(ergebnis.hinweis or "Kein Inhaltsverzeichnis gefunden."))
            return
        self._uebernehmen(ergebnis.eintraege, [seiten[i].uid for i in ergebnis.seiten], zuordnung)
        self._status.setText(self.tr("Verzeichnis auf Seite(n) {0} erkannt: {1} Einträge.").format(
            ", ".join(str(i + 1) for i in ergebnis.seiten), len(ergebnis.eintraege)))
        if ergebnis.eintraege:
            self.liste.setCurrentRow(ergebnis.seiten[0])

    def _aktuelle_seiten(self) -> None:
        seiten = self.liste.seiten()
        zeilen = sorted({self.liste.row(i) for i in self.liste.selectedItems()})
        if not zeilen and self.liste.currentRow() >= 0:
            zeilen = [self.liste.currentRow()]
        if not zeilen:
            return
        quelle = self._quelle()
        anzeige = Fortschrittsanzeige(self, self.tr("Seitenzahlen werden zugeordnet …"), len(seiten))
        try:
            eintraege = vz.verzeichnis_lesen(seiten, zeilen, quelle)
            zuordnung = vz.zuordnen(seiten, eintraege, quelle, verzeichnisseiten=zeilen,
                                    fortschritt=anzeige.callback) if eintraege else None
        except Abgebrochen:
            return
        finally:
            anzeige.schliessen()
            quelle.schliessen()
        self._uebernehmen(eintraege, [seiten[i].uid for i in zeilen], zuordnung)
        if eintraege:
            self._status.setText(self.tr("{0} Einträge auf Seite(n) {1} erkannt.").format(
                len(eintraege), ", ".join(str(i + 1) for i in zeilen)))
        else:
            hinweis = quelle.ocr_hinweis or self.tr("Keine Verzeichniszeilen erkannt.")
            if not any(quelle.hat_text(seiten[i]) for i in zeilen) and not quelle.ocr_benutzt:
                hinweis = self.tr(vz.HINWEIS_OHNE_TEXT)
            self._status.setText(hinweis)

    def _uebernehmen(self, eintraege, verzeichnis_uids, zuordnung) -> None:
        self._eintraege = list(eintraege)
        self._verzeichnisseiten = list(verzeichnis_uids)
        if zuordnung is not None and zuordnung.versatz is not None:
            self._versatz.setValue(zuordnung.versatz)
            self._begruendung.setText(zuordnung.begruendung)
        else:
            self._begruendung.setText("")
        self._tabelle_fuellen()
        if self._eintraege:
            self._tabelle.selectRow(0)
        self._vorschau_aktualisieren()

    def _zuordnen(self, automatisch: bool) -> None:
        if not self._eintraege:
            return
        self._tabelle_lesen()
        seiten = self.liste.seiten()
        uid_index = {wp.uid: i for i, wp in enumerate(seiten)}
        vz_seiten = [uid_index[u] for u in self._verzeichnisseiten if u in uid_index]
        for e in self._eintraege:
            if e.seite_uid in uid_index:
                e.seite_index = uid_index[e.seite_uid]
        quelle = self._quelle()
        anzeige = Fortschrittsanzeige(self, self.tr("Seitenzahlen werden zugeordnet …"), len(seiten))
        try:
            zuordnung = vz.zuordnen(seiten, self._eintraege, quelle,
                                    versatz=None if automatisch else self._versatz.value(),
                                    verzeichnisseiten=vz_seiten, fortschritt=anzeige.callback)
        except Abgebrochen:
            return
        finally:
            anzeige.schliessen()
            quelle.schliessen()
        if zuordnung.versatz is not None:
            self._versatz.setValue(zuordnung.versatz)
        self._begruendung.setText(zuordnung.begruendung)
        self._tabelle_fuellen()
        self._vorschau_aktualisieren()

    # -- Tabelle / table --------------------------------------------------------

    def _tabelle_fuellen(self) -> None:
        self._fuellt = True
        aktuell = self._tabelle.currentRow()
        self._tabelle.setRowCount(len(self._eintraege))
        for zeile, e in enumerate(self._eintraege):
            titel = QTableWidgetItem(e.titel)
            ebene = QTableWidgetItem()
            ebene.setData(Qt.ItemDataRole.EditRole, int(e.ebene))
            gedruckt = QTableWidgetItem(e.gedruckt)
            ziel = QTableWidgetItem()
            ziel.setData(Qt.ItemDataRole.EditRole, (e.ziel_index + 1) if e.ziel_index is not None else 0)
            ziel.setToolTip(self.tr("0 = keine Zielseite"))
            grund = QTableWidgetItem(e.begruendung)
            grund.setToolTip(e.begruendung)
            grund.setFlags(grund.flags() & ~Qt.ItemFlag.ItemIsEditable)
            einrueckung = "    " * (max(1, e.ebene) - 1)
            titel.setToolTip(einrueckung + e.titel)
            for sp, item in enumerate((titel, ebene, gedruckt, ziel, grund)):
                if not e.sicher:
                    item.setBackground(QColor(255, 200, 120, 120))
                self._tabelle.setItem(zeile, sp, item)
        if 0 <= aktuell < len(self._eintraege):
            self._tabelle.setCurrentCell(aktuell, 0)
        self._fuellt = False

    def _tabelle_lesen(self) -> None:
        """DE: Tabelleninhalt in die Eintraege zurueckschreiben.
        EN: Write the table content back into the entries."""
        n = len(self.liste.seiten())
        for zeile, e in enumerate(self._eintraege):
            if zeile >= self._tabelle.rowCount():
                break
            e.titel = (self._tabelle.item(zeile, _SP_TITEL).text() or "").strip()
            try:
                e.ebene = max(1, min(6, int(self._tabelle.item(zeile, _SP_EBENE).data(Qt.ItemDataRole.EditRole))))
            except (TypeError, ValueError):
                e.ebene = 1
            e.gedruckt = (self._tabelle.item(zeile, _SP_GEDRUCKT).text() or "").strip()
            try:
                ziel = int(self._tabelle.item(zeile, _SP_ZIEL).data(Qt.ItemDataRole.EditRole))
            except (TypeError, ValueError):
                ziel = 0
            e.ziel_index = ziel - 1 if 1 <= ziel <= n else None

    def _zelle_geaendert(self, item: QTableWidgetItem) -> None:
        if self._fuellt:
            return
        zeile = item.row()
        if not (0 <= zeile < len(self._eintraege)):
            return
        alt = self._eintraege[zeile].ziel_index
        self._tabelle_lesen()
        e = self._eintraege[zeile]
        if item.column() == _SP_ZIEL and e.ziel_index != alt:
            # DE: Von Hand gesetzte Zielseite gilt als sicher.
            # EN: A target page set by hand counts as certain.
            e.sicher = e.ziel_index is not None
            e.begruendung = self.tr("Zielseite von Hand gesetzt") if e.sicher else ""
        if item.column() in (_SP_EBENE, _SP_ZIEL):
            self._tabelle_fuellen()
        self._vorschau_aktualisieren()

    def _zeile_hinzufuegen(self) -> None:
        self._tabelle_lesen()
        zeile = self._tabelle.currentRow()
        vorlage = self._eintraege[zeile] if 0 <= zeile < len(self._eintraege) else None
        aktuelle = self.liste.currentRow()
        neu = vz.Eintrag(
            titel=self.tr("Neuer Eintrag"), ebene=vorlage.ebene if vorlage else 1,
            seite_index=vorlage.seite_index if vorlage else -1,
            seite_uid=vorlage.seite_uid if vorlage else None,
            ziel_index=aktuelle if aktuelle >= 0 else None, sicher=aktuelle >= 0,
            begruendung=self.tr("Zielseite von Hand gesetzt") if aktuelle >= 0 else "")
        pos = zeile + 1 if vorlage else len(self._eintraege)
        self._eintraege.insert(pos, neu)
        self._tabelle_fuellen()
        self._tabelle.setCurrentCell(pos, _SP_TITEL)

    def _zeile_loeschen(self) -> None:
        zeile = self._tabelle.currentRow()
        if not (0 <= zeile < len(self._eintraege)):
            return
        self._tabelle_lesen()
        del self._eintraege[zeile]
        self._tabelle_fuellen()
        if self._eintraege:
            self._tabelle.setCurrentCell(min(zeile, len(self._eintraege) - 1), _SP_TITEL)
        self._vorschau_aktualisieren()

    def _zeile_verschieben(self, richtung: int) -> None:
        zeile = self._tabelle.currentRow()
        ziel = zeile + richtung
        if not (0 <= zeile < len(self._eintraege)) or not (0 <= ziel < len(self._eintraege)):
            return
        self._tabelle_lesen()
        self._eintraege[zeile], self._eintraege[ziel] = self._eintraege[ziel], self._eintraege[zeile]
        self._tabelle_fuellen()
        self._tabelle.setCurrentCell(ziel, _SP_TITEL)

    def _ebene_aendern(self, richtung: int) -> None:
        zeile = self._tabelle.currentRow()
        if not (0 <= zeile < len(self._eintraege)):
            return
        self._tabelle_lesen()
        e = self._eintraege[zeile]
        e.ebene = max(1, min(6, e.ebene + richtung))
        self._tabelle_fuellen()

    def _zu_ziel_springen(self, item: QTableWidgetItem) -> None:
        zeile = item.row()
        if 0 <= zeile < len(self._eintraege):
            ziel = self._eintraege[zeile].ziel_index
            if ziel is not None and 0 <= ziel < self.liste.count():
                self.liste.setCurrentRow(ziel)

    # -- Vorschau / preview ---------------------------------------------------

    def _vorschau_aktualisieren(self) -> None:
        if not self.isVisible():
            return
        seiten = self.liste.seiten()
        uid_index = {wp.uid: i for i, wp in enumerate(seiten)}
        zeile = self._tabelle.currentRow()
        gewaehlt = self._eintraege[zeile] if 0 <= zeile < len(self._eintraege) else None
        uid = gewaehlt.seite_uid if gewaehlt is not None else (
            self._verzeichnisseiten[0] if self._verzeichnisseiten else None)
        if uid is None or uid not in uid_index:
            self._vorschau.rahmen = []
            if not self._eintraege:
                self._vorschau.text_setzen(self.tr("Noch kein Verzeichnis erkannt"))
            return
        wp = seiten[uid_index[uid]]
        self._vorschau.rahmen = [
            (e.rahmen, e.sicher, e is gewaehlt) for e in self._eintraege
            if e.seite_uid == uid and e.rahmen is not None]
        if self._vorschau_uid != (uid, wp.rotation, wp.spiegel_h, wp.spiegel_v):
            self._vorschau.bild_setzen(vorschau_pixmap(wp, _VORSCHAU_GROESSE), zoom_behalten=False)
            self._vorschau_uid = (uid, wp.rotation, wp.spiegel_h, wp.spiegel_v)
        self._vorschau.update()

    # -- Anwenden / apply -----------------------------------------------------

    def _anwenden(self) -> None:
        if not self._eintraege:
            einblenden(self, self.tr("Verzeichniseditor"),
                                    self.tr("Es gibt noch keine Einträge – erst „Verzeichnis suchen“."))
            return
        lesezeichen = self._lz_feld.isChecked()
        links = self._links_feld.isChecked()
        if not lesezeichen and not links:
            return
        self._tabelle_lesen()
        seiten = self.liste.seiten()
        self.liste.vor_aenderung_sichern()
        anzahl_lz, anzahl_links = vz.anwenden(
            seiten, self._eintraege, lesezeichen=lesezeichen,
            modus=self._lz_modus.currentData(), links=links)
        self.liste.geaendert.emit()
        ohne_ziel = sum(1 for e in self._eintraege if e.ziel_index is None)
        text = self.tr("{0} Lesezeichen und {1} Links gesetzt.").format(anzahl_lz, anzahl_links)
        if ohne_ziel:
            text += " " + self.tr("{0} Einträge ohne Zielseite wurden übergangen.").format(ohne_ziel)
        if links and anzahl_links == 0 and any(e.ziel_index is not None for e in self._eintraege):
            text += " " + self.tr("Links nur auf Seiten mit bekannter Zeilenlage (rechter Winkel, nicht geteilt).")
        self._status.setText(text)
