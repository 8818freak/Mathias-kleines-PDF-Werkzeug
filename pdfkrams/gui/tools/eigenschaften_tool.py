"""
DE: Werkzeug "Dokumenteigenschaften" -- zeigt und bearbeitet alles, was
    Acrobat unter Datei > Dokumenteigenschaften (Befehl-D) anbietet, in
    denselben Reitern: Beschreibung, Sicherheit, Schriften, Ansicht beim
    Oeffnen, Benutzerdefiniert, Erweitert. Aenderungen gelten sofort fuer
    das gesamte Dokument (kein "Anwenden"-Knopf) und werden beim
    naechsten Speichern in die Datei geschrieben (siehe
    core/dokumenteigenschaften.py). Auch ueber Datei-Menue bzw. Befehl-D
    erreichbar.

EN: "Document properties" tool -- shows and edits everything Acrobat
    offers under File > Document Properties (Cmd-D), in the same tabs:
    Description, Security, Fonts, Initial View, Custom, Advanced. Changes
    apply to the whole document immediately (no "Apply" button) and are
    written into the file on the next save (see
    core/dokumenteigenschaften.py). Also reachable via the File menu resp.
    Cmd-D.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import dokumenteigenschaften as de
from pdfkrams.core.document import seitengroesse_pt
from pdfkrams.einstellungen import einstellungen
from pdfkrams.core.passwortschutz import RECHTE, STANDARD_VERFAHREN, SicherheitsEinstellung
from pdfkrams.gui.tools.passwortschutz_tool import _VERFAHREN_ANZEIGE
from pdfkrams.gui.widgets.page_list import PageListWidget
from pdfkrams.gui.widgets.passwort_feld import PasswortFeld


def _groesse_text(byte: int) -> str:
    if byte <= 0:
        return "–"
    if byte < 1024 * 1024:
        return f"{byte / 1024:.1f} KB ({byte:,} Byte)".replace(",", ".")
    return f"{byte / 1024 / 1024:.2f} MB ({byte:,} Byte)".replace(",", ".")


def _seitengroesse_text(breite_pt: float, hoehe_pt: float) -> str:
    """DE: Seitengroesse in der eingestellten Masseinheit (mm bzw. Zoll).
    EN: Page size in the configured unit (mm resp. inches)."""
    if einstellungen.masseinheit() == "in":
        return f"{breite_pt / 72:.2f} × {hoehe_pt / 72:.2f} in"
    return f"{breite_pt / 72 * 25.4:.0f} × {hoehe_pt / 72 * 25.4:.0f} mm"


class EigenschaftenToolWidget(QWidget):
    """
    DE: GUI-Seite fuer die Dokumenteigenschaften (Acrobat Befehl-D).
    EN: GUI page for the document properties (Acrobat Cmd-D).
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._laedt = False

        hinweis = QLabel(
            self.tr("Wie Acrobats „Dokumenteigenschaften“ (Befehl-D). Gilt für das ganze Dokument; "
                   "beim Öffnen einer einzelnen PDF werden ihre Angaben übernommen. Änderungen "
                   "werden beim nächsten Speichern in die Datei geschrieben (XMP-Metadaten werden "
                   "dabei automatisch mit angeglichen).")
        )
        hinweis.setWordWrap(True)

        self._reiter = QTabWidget()
        self._reiter.addTab(self._beschreibung_bauen(), self.tr("Beschreibung"))
        self._reiter.addTab(self._sicherheit_bauen(), self.tr("Sicherheit"))
        self._reiter.addTab(self._schriften_bauen(), self.tr("Schriften"))
        self._reiter.addTab(self._ansicht_bauen(), self.tr("Ansicht beim Öffnen"))
        self._reiter.addTab(self._benutzer_bauen(), self.tr("Benutzerdefiniert"))
        self._reiter.addTab(self._erweitert_bauen(), self.tr("Erweitert"))

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addWidget(self._reiter, 1)

        self.liste.geaendert.connect(self._falls_sichtbar_laden)

    # -- Aufbau / construction -------------------------------------------

    def _beschreibung_bauen(self) -> QWidget:
        seite = QWidget()
        self._titel = QLineEdit()
        self._autor = QLineEdit()
        self._thema = QLineEdit()
        self._stichwoerter = QLineEdit()
        self._anwendung = QLineEdit()
        self._anwendung.setPlaceholderText(self.tr("leer = dieses Programm"))
        for feld, attr in ((self._titel, "titel"), (self._autor, "autor"), (self._thema, "thema"),
                           (self._stichwoerter, "stichwoerter"), (self._anwendung, "anwendung")):
            feld.textChanged.connect(lambda text, attr=attr: self._setzen(attr, text))

        self._erstellt_an = QCheckBox(self.tr("festlegen:"))
        self._erstellt = QDateTimeEdit()
        self._erstellt.setCalendarPopup(True)
        self._erstellt.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self._erstellt_an.toggled.connect(self._datum_geaendert)
        self._erstellt.dateTimeChanged.connect(self._datum_geaendert)
        self._geaendert_an = QCheckBox(self.tr("festlegen (sonst beim Speichern „jetzt“):"))
        self._geaendert = QDateTimeEdit()
        self._geaendert.setCalendarPopup(True)
        self._geaendert.setDisplayFormat("dd.MM.yyyy HH:mm:ss")
        self._geaendert_an.toggled.connect(self._datum_geaendert)
        self._geaendert.dateTimeChanged.connect(self._datum_geaendert)
        erstellt_zeile = QHBoxLayout()
        erstellt_zeile.addWidget(self._erstellt_an)
        erstellt_zeile.addWidget(self._erstellt, 1)
        geaendert_zeile = QHBoxLayout()
        geaendert_zeile.addWidget(self._geaendert_an)
        geaendert_zeile.addWidget(self._geaendert, 1)

        self._info_labels: dict[str, QLabel] = {}
        formular = QFormLayout()
        formular.addRow(self.tr("Titel:"), self._titel)
        formular.addRow(self.tr("Autor:"), self._autor)
        formular.addRow(self.tr("Thema:"), self._thema)
        formular.addRow(self.tr("Stichwörter:"), self._stichwoerter)
        formular.addRow(self.tr("Erstellt:"), erstellt_zeile)
        formular.addRow(self.tr("Geändert:"), geaendert_zeile)
        formular.addRow(self.tr("Anwendung:"), self._anwendung)

        erweitert = QGroupBox(self.tr("Erweitert (nur Anzeige)"))
        erweitert_formular = QFormLayout(erweitert)
        for schluessel, text in (("datei", self.tr("Datei:")), ("erzeuger", self.tr("PDF erstellt mit:")),
                                 ("version", self.tr("PDF-Version:")), ("groesse", self.tr("Dateigröße:")),
                                 ("seitengroesse", self.tr("Seitengröße:")), ("seiten", self.tr("Seitenzahl:")),
                                 ("getaggt", self.tr("Getaggte PDF:")),
                                 ("web", self.tr("Schnelle Webanzeige:"))):
            label = QLabel("–")
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            label.setWordWrap(True)
            self._info_labels[schluessel] = label
            erweitert_formular.addRow(text, label)

        layout = QVBoxLayout(seite)
        layout.addLayout(formular)
        layout.addWidget(erweitert)
        layout.addStretch(1)
        return seite

    def _sicherheit_bauen(self) -> QWidget:
        seite = QWidget()
        self._sicherheit_text = QLabel()
        self._sicherheit_text.setWordWrap(True)
        self._rechte_tabelle = QTableWidget(0, 2)
        self._rechte_tabelle.setHorizontalHeaderLabels([self.tr("Recht"), self.tr("Erlaubt")])
        self._rechte_tabelle.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._rechte_tabelle.verticalHeader().setVisible(False)
        self._rechte_tabelle.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._rechte_tabelle.setMinimumHeight(120)
        knopf2 = QPushButton(self.tr("Datei mit Öffnungspasswort entsperren … (Werkzeug „PDF reparieren & entsperren“)"))
        knopf2.clicked.connect(lambda: self._werkzeug_wechseln("PDF reparieren & entsperren"))

        # DE: Bearbeiten-Bereich: wirkt beim naechsten Speichern (siehe
        #     gui/widgets/sicherheit_speichern.py), gleiche Kernlogik wie
        #     das Werkzeug "Passwortschutz".
        # EN: Editing area: takes effect on the next save (see
        #     gui/widgets/sicherheit_speichern.py), same core logic as the
        #     "Password protection" tool.
        self._sich_gruppe = QGroupBox(self.tr("Beim Speichern mit Passwort schützen"))
        self._sich_gruppe.setCheckable(True)
        self._sich_gruppe.setChecked(False)
        self._sich_gruppe.toggled.connect(self._sicherheit_uebernehmen)
        self._sich_verfahren = QComboBox()
        for anzeige, schluessel in _VERFAHREN_ANZEIGE.items():
            self._sich_verfahren.addItem(self.tr(anzeige), schluessel)
        self._sich_verfahren.currentIndexChanged.connect(self._sicherheit_uebernehmen)
        self._sich_nutzer = PasswortFeld(self.tr("leer = Öffnen ohne Passwort"))
        self._sich_nutzer_wdh = PasswortFeld(self.tr("Öffnungspasswort wiederholen"))
        self._sich_rechte = PasswortFeld(self.tr("leer = zufällig (wird im Passwort-Log gemerkt)"))
        self._sich_rechte_wdh = PasswortFeld(self.tr("Rechte-Passwort wiederholen"))
        for feld in (self._sich_nutzer, self._sich_nutzer_wdh, self._sich_rechte, self._sich_rechte_wdh):
            feld.textChanged.connect(self._sicherheit_uebernehmen)
        self._sich_rechte_felder: dict[str, QCheckBox] = {}
        rechte_raster = QGridLayout()
        for i, (schluessel, anzeige) in enumerate(RECHTE):
            feld = QCheckBox(self.tr(anzeige))
            feld.toggled.connect(self._sicherheit_uebernehmen)
            self._sich_rechte_felder[schluessel] = feld
            rechte_raster.addWidget(feld, i // 2, i % 2)
        sich_formular = QFormLayout()
        sich_formular.addRow(self.tr("Verfahren:"), self._sich_verfahren)
        sich_formular.addRow(self.tr("Öffnungspasswort:"), self._sich_nutzer)
        sich_formular.addRow("", self._sich_nutzer_wdh)
        sich_formular.addRow(self.tr("Rechte-Passwort:"), self._sich_rechte)
        sich_formular.addRow("", self._sich_rechte_wdh)
        rechte_titel = QLabel(self.tr("Erlaubt ohne Rechte-Passwort:"))
        g = QVBoxLayout(self._sich_gruppe)
        g.addLayout(sich_formular)
        g.addWidget(rechte_titel)
        g.addLayout(rechte_raster)

        self._sich_entfernen = QPushButton(self.tr("Verschlüsselung entfernen"))
        self._sich_entfernen.clicked.connect(lambda: self._sich_gruppe.setChecked(False))
        self._sich_status = QLabel()
        self._sich_status.setWordWrap(True)

        inhalt = QWidget()
        layout = QVBoxLayout(inhalt)
        layout.addWidget(self._sicherheit_text)
        layout.addWidget(self._rechte_tabelle)
        layout.addWidget(self._sich_status)
        layout.addWidget(self._sich_gruppe)
        layout.addWidget(self._sich_entfernen)
        layout.addWidget(knopf2)
        layout.addStretch(1)
        rollbereich = QScrollArea()
        rollbereich.setWidgetResizable(True)
        rollbereich.setWidget(inhalt)
        aussen = QVBoxLayout(seite)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.addWidget(rollbereich)
        return seite

    def _sicherheit_laden(self) -> None:
        """DE: Bearbeiten-Bereich aus `dokument_eigenschaften.sicherheit`
            fuellen (innerhalb von laden(), also mit self._laedt=True).
        EN: Fill the editing area from `dokument_eigenschaften.sicherheit`
            (inside laden(), i.e. with self._laedt=True)."""
        s = self.liste.dokument_eigenschaften.sicherheit or SicherheitsEinstellung()
        self._sich_gruppe.setChecked(s.verschluesseln)
        index = self._sich_verfahren.findData(s.verfahren)
        self._sich_verfahren.setCurrentIndex(index if index >= 0 else self._sich_verfahren.findData(STANDARD_VERFAHREN))
        for feld, wert in ((self._sich_nutzer, s.nutzer_passwort), (self._sich_nutzer_wdh, s.nutzer_passwort),
                           (self._sich_rechte, s.rechte_passwort), (self._sich_rechte_wdh, s.rechte_passwort)):
            feld.setText(wert)
        for schluessel, feld in self._sich_rechte_felder.items():
            feld.setChecked(bool(s.rechte.get(schluessel, True)))
        self._sich_status_zeigen()

    def _sicherheit_uebernehmen(self, *_args) -> None:
        """DE: Felder -> Modell. Jede Bearbeitung hebt "aus Datei
            uebernommen" auf (dann keine Rueckfrage beim Speichern mehr).
        EN: Fields -> model. Any edit clears "taken over from file" (then
            no more question on saving)."""
        if self._laedt:
            return
        eig = self.liste.dokument_eigenschaften
        s = eig.sicherheit if eig.sicherheit is not None else SicherheitsEinstellung()
        s.verschluesseln = self._sich_gruppe.isChecked()
        s.verfahren = self._sich_verfahren.currentData() or STANDARD_VERFAHREN
        s.nutzer_passwort = self._sich_nutzer.text()
        s.rechte_passwort = self._sich_rechte.text()
        s.rechte = {schluessel: feld.isChecked() for schluessel, feld in self._sich_rechte_felder.items()}
        s.aus_datei = False
        fehler = []
        if s.verschluesseln and self._sich_nutzer.text() != self._sich_nutzer_wdh.text():
            fehler.append(self.tr("Die Wiederholung des Öffnungspassworts stimmt nicht überein."))
        if s.verschluesseln and self._sich_rechte.text() != self._sich_rechte_wdh.text():
            fehler.append(self.tr("Die Wiederholung des Rechte-Passworts stimmt nicht überein."))
        if s.verschluesseln and s.nutzer_passwort and s.nutzer_passwort == s.rechte_passwort:
            fehler.append(self.tr("Öffnungs- und Rechte-Passwort müssen sich unterscheiden."))
        s.eingabe_fehler = " ".join(fehler)
        eig.sicherheit = s
        self._sich_status_zeigen()
        self.liste.geaendert_ohne_neuaufbau()

    def _sich_status_zeigen(self) -> None:
        """DE: Deutlich anzeigen, was beim naechsten Speichern passiert.
        EN: Clearly show what happens on the next save."""
        s = self.liste.dokument_eigenschaften.sicherheit
        info = self.liste.dokument_info
        war_geschuetzt = bool(info is not None and info.verschluesselt and not info.fehler)
        farbe = "#a05a00"
        self._sich_entfernen.setEnabled(bool(s and s.verschluesseln))
        if s is None or not s.verschluesseln:
            if war_geschuetzt:
                text = self.tr("Beim Speichern wird die Verschlüsselung ENTFERNT -- die Datei ist danach ungeschützt.")
            else:
                text = self.tr("Beim Speichern: ohne Passwortschutz.")
                farbe = ""
        elif s.eingabe_fehler:
            text = self.tr("So wird nicht gespeichert: {0}").format(s.eingabe_fehler)
            farbe = "#c00000"
        elif s.aus_datei:
            text = self.tr("Beim Speichern wird nachgefragt -- Vorgabe ist „Ohne Schutz speichern“. Wahlweise "
                           "den Schutz der Datei (Verfahren und Rechte wie unten) beibehalten -- ihr "
                           "Rechte-Passwort ist unbekannt, deshalb wird ein neues, zufälliges vergeben (steht "
                           "dann im Passwort-Log).")
        elif s.wirkungslos():
            text = self.tr("Weder Öffnungspasswort noch Einschränkung -- so hätte der Schutz keine Wirkung "
                           "und es wird nicht gespeichert.")
            farbe = "#c00000"
        else:
            verboten = [self.tr(anzeige) for schluessel, anzeige in RECHTE if not s.rechte.get(schluessel, True)]
            teile = [self.tr("Beim Speichern verschlüsselt mit {0}.").format(self._sich_verfahren.currentText())]
            teile.append(self.tr("Öffnen nur mit Öffnungspasswort.") if s.nutzer_passwort
                         else self.tr("Öffnen ohne Passwort."))
            if verboten:
                teile.append(self.tr("Eingeschränkt: {0}.").format(", ".join(verboten)))
                teile.append(self.tr("Rechte-Passwort: eigenes.") if s.rechte_passwort
                             else self.tr("Rechte-Passwort: wird zufällig vergeben und im Passwort-Log gemerkt."))
            else:
                teile.append(self.tr("Keine Einschränkungen."))
            teile.append(self.tr("Passwörter kommen ins Passwort-Log (Werkzeug „Passwortschutz“)."))
            text = " ".join(teile)
            farbe = "#006400"
        self._sich_status.setText(text)
        self._sich_status.setStyleSheet(f"font-weight: bold; color: {farbe};" if farbe else "font-weight: bold;")

    def _schriften_bauen(self) -> QWidget:
        seite = QWidget()
        self._schriften_tabelle = QTableWidget(0, 5)
        self._schriften_tabelle.setHorizontalHeaderLabels(
            [self.tr("Schrift"), self.tr("Typ"), self.tr("Kodierung"), self.tr("Eingebettet"), self.tr("Datei")]
        )
        self._schriften_tabelle.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._schriften_tabelle.verticalHeader().setVisible(False)
        self._schriften_tabelle.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._schriften_status = QLabel()
        knopf = QPushButton(self.tr("Schriften ermitteln"))
        knopf.clicked.connect(self._schriften_ermitteln)
        layout = QVBoxLayout(seite)
        layout.addWidget(knopf)
        layout.addWidget(self._schriften_status)
        layout.addWidget(self._schriften_tabelle, 1)
        return seite

    def _combo(self, auswahl: dict[str, str], attr: str) -> QComboBox:
        feld = QComboBox()
        for wert, anzeige in auswahl.items():
            feld.addItem(self.tr(anzeige), wert)
        feld.currentIndexChanged.connect(lambda _i, f=feld, a=attr: self._setzen(a, f.currentData()))
        return feld

    def _ansicht_bauen(self) -> QWidget:
        seite = QWidget()
        self._navigation = self._combo(de.NAVIGATION, "navigation")
        self._seitenlayout = self._combo(de.SEITENLAYOUTS, "seitenlayout")
        self._vergroesserung = self._combo(de.VERGROESSERUNGEN, "vergroesserung")
        self._zoom = QSpinBox()
        self._zoom.setRange(10, 6400)
        self._zoom.setSuffix(" %")
        self._zoom.valueChanged.connect(lambda v: self._setzen("zoom_prozent", v))
        zoom_zeile = QHBoxLayout()
        zoom_zeile.addWidget(self._vergroesserung, 1)
        zoom_zeile.addWidget(self._zoom)
        self._startseite = QSpinBox()
        self._startseite.setRange(1, 99999)
        self._startseite.valueChanged.connect(lambda v: self._setzen("startseite", v))

        dokument = QGroupBox(self.tr("Layout und Vergrößerung"))
        f1 = QFormLayout(dokument)
        f1.addRow(self.tr("Navigationsregisterkarte:"), self._navigation)
        f1.addRow(self.tr("Seitenlayout:"), self._seitenlayout)
        f1.addRow(self.tr("Vergrößerung:"), zoom_zeile)
        f1.addRow(self.tr("Öffnen auf Seite:"), self._startseite)

        fenster = QGroupBox(self.tr("Fensteroptionen und Benutzeroberfläche"))
        f2 = QVBoxLayout(fenster)
        self._fenster_felder: dict[str, QCheckBox] = {}
        for schluessel, anzeige in de.FENSTEROPTIONEN:
            feld = QCheckBox(self.tr(anzeige))
            feld.toggled.connect(lambda an, s=schluessel: self._fenster_setzen(s, an))
            self._fenster_felder[schluessel] = feld
            f2.addWidget(feld)

        layout = QVBoxLayout(seite)
        layout.addWidget(dokument)
        layout.addWidget(fenster)
        layout.addStretch(1)
        return seite

    def _benutzer_bauen(self) -> QWidget:
        seite = QWidget()
        self._benutzer_tabelle = QTableWidget(0, 2)
        self._benutzer_tabelle.setHorizontalHeaderLabels([self.tr("Name"), self.tr("Wert")])
        self._benutzer_tabelle.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._benutzer_tabelle.verticalHeader().setVisible(False)
        self._benutzer_tabelle.itemChanged.connect(self._benutzer_uebernehmen)
        neu = QPushButton(self.tr("Hinzufügen"))
        neu.clicked.connect(self._benutzer_neu)
        weg = QPushButton(self.tr("Löschen"))
        weg.clicked.connect(self._benutzer_loeschen)
        zeile = QHBoxLayout()
        zeile.addWidget(neu)
        zeile.addWidget(weg)
        zeile.addStretch(1)
        erklaerung = QLabel(self.tr("Eigene Felder im Info-Wörterbuch der PDF (z. B. Archivnummer, Quelle). "
                                    "Namen ohne Leerzeichen."))
        erklaerung.setWordWrap(True)
        erklaerung.setStyleSheet("color: gray;")
        layout = QVBoxLayout(seite)
        layout.addWidget(erklaerung)
        layout.addWidget(self._benutzer_tabelle, 1)
        layout.addLayout(zeile)
        return seite

    def _erweitert_bauen(self) -> QWidget:
        seite = QWidget()
        self._sprache = QLineEdit()
        self._sprache.setPlaceholderText(self.tr("z. B. de-DE, en-US"))
        self._sprache.textChanged.connect(lambda t: self._setzen("sprache", t.strip()))
        self._basis_url = QLineEdit()
        self._basis_url.setPlaceholderText("https://…")
        self._basis_url.textChanged.connect(lambda t: self._setzen("basis_url", t.strip()))
        self._leserichtung = self._combo(de.LESERICHTUNG, "leserichtung")
        self._web = QCheckBox(self.tr("Für schnelle Webanzeige speichern (linearisiert)"))
        self._web.toggled.connect(lambda an: self._setzen("schnelle_webanzeige", an))
        self._skalierung = self._combo(de.DRUCKSKALIERUNG, "druckskalierung")
        self._duplex = self._combo(de.DUPLEX, "duplex")
        self._papier = QCheckBox(self.tr("Papierquelle nach PDF-Seitengröße wählen"))
        self._papier.toggled.connect(lambda an: self._setzen("papierquelle_nach_groesse", an))
        self._kopien = QSpinBox()
        self._kopien.setRange(0, 5)
        self._kopien.setSpecialValueText(self.tr("Standard"))
        self._kopien.valueChanged.connect(lambda v: self._setzen("kopien", v))

        allgemein = QGroupBox(self.tr("Dokument"))
        f1 = QFormLayout(allgemein)
        f1.addRow(self.tr("Sprache:"), self._sprache)
        f1.addRow(self.tr("Basis-URL:"), self._basis_url)
        f1.addRow(self.tr("Leserichtung:"), self._leserichtung)
        f1.addRow("", self._web)
        druck = QGroupBox(self.tr("Druckdialog-Vorgaben"))
        f2 = QFormLayout(druck)
        f2.addRow(self.tr("Seitenanpassung:"), self._skalierung)
        f2.addRow(self.tr("Duplex:"), self._duplex)
        f2.addRow("", self._papier)
        f2.addRow(self.tr("Anzahl Exemplare:"), self._kopien)
        layout = QVBoxLayout(seite)
        layout.addWidget(allgemein)
        layout.addWidget(druck)
        layout.addStretch(1)
        return seite

    # -- Laden / loading --------------------------------------------------

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        # DE: Bei jedem Anzeigen neu aus dem Modell laden -- es wird beim
        #     Oeffnen einer Datei ersetzt.
        # EN: Reload from the model on every show -- it gets replaced when
        #     a file is opened.
        super().showEvent(event)
        self.laden()

    def _falls_sichtbar_laden(self) -> None:
        if self.isVisible():
            self.laden()

    def laden(self) -> None:
        eig = self.liste.dokument_eigenschaften
        self._laedt = True
        try:
            self._titel.setText(eig.titel)
            self._autor.setText(eig.autor)
            self._thema.setText(eig.thema)
            self._stichwoerter.setText(eig.stichwoerter)
            self._anwendung.setText(eig.anwendung)
            self._erstellt_an.setChecked(eig.erstellt is not None)
            self._erstellt.setEnabled(eig.erstellt is not None)
            self._erstellt.setDateTime(QDateTime(eig.erstellt) if eig.erstellt else QDateTime.currentDateTime())
            self._geaendert_an.setChecked(eig.geaendert_manuell)
            self._geaendert.setEnabled(eig.geaendert_manuell)
            self._geaendert.setDateTime(QDateTime(eig.geaendert) if eig.geaendert else QDateTime.currentDateTime())
            for feld, wert in ((self._navigation, eig.navigation), (self._seitenlayout, eig.seitenlayout),
                               (self._vergroesserung, eig.vergroesserung), (self._leserichtung, eig.leserichtung),
                               (self._skalierung, eig.druckskalierung), (self._duplex, eig.duplex)):
                index = feld.findData(wert)
                feld.setCurrentIndex(index if index >= 0 else 0)
            self._zoom.setValue(eig.zoom_prozent)
            self._zoom.setEnabled(eig.vergroesserung == "zoom")
            self._startseite.setMaximum(max(1, self.liste.count()))
            self._startseite.setValue(eig.startseite)
            for schluessel, feld in self._fenster_felder.items():
                feld.setChecked(bool(eig.fenster.get(schluessel)))
            self._sprache.setText(eig.sprache)
            self._basis_url.setText(eig.basis_url)
            self._web.setChecked(eig.schnelle_webanzeige)
            self._papier.setChecked(eig.papierquelle_nach_groesse)
            self._kopien.setValue(eig.kopien)
            self._benutzer_tabelle.setRowCount(0)
            for name, wert in eig.benutzerdefiniert.items():
                zeile = self._benutzer_tabelle.rowCount()
                self._benutzer_tabelle.insertRow(zeile)
                self._benutzer_tabelle.setItem(zeile, 0, QTableWidgetItem(name))
                self._benutzer_tabelle.setItem(zeile, 1, QTableWidgetItem(wert))
            self._sicherheit_laden()
        finally:
            self._laedt = False
        self._info_anzeigen()
        self._sich_status_zeigen()

    def _info_anzeigen(self) -> None:
        info = self.liste.dokument_info
        seiten = self.liste.seiten()
        L = self._info_labels
        L["seiten"].setText(str(len(seiten)) if seiten else "–")
        wp = self.liste.aktuelle_seite() or (seiten[0] if seiten else None)
        if wp is not None:
            try:
                breite, hoehe = seitengroesse_pt(wp.source)
                if round(wp.rotation) % 180 == 90:
                    breite, hoehe = hoehe, breite
                L["seitengroesse"].setText(_seitengroesse_text(breite, hoehe))
            except Exception:  # noqa: BLE001
                L["seitengroesse"].setText("–")
        else:
            L["seitengroesse"].setText("–")
        if info is None:
            for schluessel in ("datei", "erzeuger", "version", "groesse", "getaggt", "web"):
                L[schluessel].setText("–")
            L["datei"].setText(self.tr("(noch nicht gespeichert bzw. aus mehreren Dateien)") if seiten else "–")
            self._sicherheit_text.setText(self.tr("Keine einzelne PDF-Datei geöffnet."))
            self._rechte_tabelle.setRowCount(0)
            return
        ja, nein = self.tr("Ja"), self.tr("Nein")
        L["datei"].setText(str(info.pfad) if info.pfad else "–")
        L["erzeuger"].setText(info.erzeuger or "–")
        L["version"].setText(info.pdf_version or "–")
        L["groesse"].setText(_groesse_text(info.dateigroesse))
        L["getaggt"].setText(ja if info.getaggt else nein)
        L["web"].setText(ja if info.linearisiert else nein)
        if info.fehler:
            self._sicherheit_text.setText(info.fehler)
        elif info.verschluesselt:
            self._sicherheit_text.setText(self.tr("Sicherheitsmethode: Kennwortschutz ({0})").format(info.verschluesselung))
        else:
            self._sicherheit_text.setText(self.tr("Sicherheitsmethode: Kein Schutz"))
        self._rechte_tabelle.setRowCount(0)
        for recht, erlaubt in info.rechte.items():
            zeile = self._rechte_tabelle.rowCount()
            self._rechte_tabelle.insertRow(zeile)
            self._rechte_tabelle.setItem(zeile, 0, QTableWidgetItem(self.tr(recht)))
            self._rechte_tabelle.setItem(zeile, 1, QTableWidgetItem(self.tr("Zulässig") if erlaubt else self.tr("Nicht zulässig")))

    # -- Aendern / editing ------------------------------------------------

    def _setzen(self, attr: str, wert) -> None:
        if self._laedt:
            return
        setattr(self.liste.dokument_eigenschaften, attr, wert)
        if attr == "vergroesserung":
            self._zoom.setEnabled(wert == "zoom")
        self.liste.geaendert_ohne_neuaufbau()

    def _fenster_setzen(self, schluessel: str, an: bool) -> None:
        if self._laedt:
            return
        self.liste.dokument_eigenschaften.fenster[schluessel] = an
        self.liste.geaendert_ohne_neuaufbau()

    def _datum_geaendert(self, *_args) -> None:
        self._erstellt.setEnabled(self._erstellt_an.isChecked())
        self._geaendert.setEnabled(self._geaendert_an.isChecked())
        if self._laedt:
            return
        eig = self.liste.dokument_eigenschaften
        eig.erstellt = self._erstellt.dateTime().toPython().astimezone() if self._erstellt_an.isChecked() else None
        eig.geaendert_manuell = self._geaendert_an.isChecked()
        eig.geaendert = self._geaendert.dateTime().toPython().astimezone() if eig.geaendert_manuell else eig.geaendert
        self.liste.geaendert_ohne_neuaufbau()

    def _benutzer_uebernehmen(self, *_args) -> None:
        if self._laedt:
            return
        ergebnis = {}
        for zeile in range(self._benutzer_tabelle.rowCount()):
            name = self._benutzer_tabelle.item(zeile, 0)
            wert = self._benutzer_tabelle.item(zeile, 1)
            if name and name.text().strip():
                ergebnis[name.text().strip().replace(" ", "_")] = wert.text() if wert else ""
        self.liste.dokument_eigenschaften.benutzerdefiniert = ergebnis
        self.liste.geaendert_ohne_neuaufbau()

    def _benutzer_neu(self) -> None:
        zeile = self._benutzer_tabelle.rowCount()
        self._benutzer_tabelle.insertRow(zeile)
        self._benutzer_tabelle.setItem(zeile, 0, QTableWidgetItem(self.tr("Name")))
        self._benutzer_tabelle.setItem(zeile, 1, QTableWidgetItem(""))
        self._benutzer_tabelle.editItem(self._benutzer_tabelle.item(zeile, 0))

    def _benutzer_loeschen(self) -> None:
        zeile = self._benutzer_tabelle.currentRow()
        if zeile >= 0:
            self._benutzer_tabelle.removeRow(zeile)
            self._benutzer_uebernehmen()

    def _schriften_ermitteln(self) -> None:
        paare = [(wp.source.path, wp.source.index) for wp in self.liste.seiten() if wp.source.kind == "pdf"]
        liste = de.schriften(paare)
        self._schriften_tabelle.setRowCount(0)
        ja, nein = self.tr("Ja"), self.tr("Nein")
        for s in liste:
            zeile = self._schriften_tabelle.rowCount()
            self._schriften_tabelle.insertRow(zeile)
            eingebettet = (self.tr("Ja (Untergruppe)") if s["untergruppe"] else ja) if s["eingebettet"] else nein
            for spalte, text in enumerate((s["name"], s["typ"], s["kodierung"], eingebettet, s["datei"])):
                self._schriften_tabelle.setItem(zeile, spalte, QTableWidgetItem(text))
        if not paare:
            self._schriften_status.setText(self.tr("Keine PDF-Seiten in der Liste (Bilder enthalten keine Schriften)."))
        else:
            self._schriften_status.setText(self.tr("{0} Schrift(en) auf {1} Seite(n).").format(len(liste), min(len(paare), 3000)))

    def _werkzeug_wechseln(self, name: str) -> None:
        fenster = self.window()
        methode = getattr(fenster, "werkzeug_anzeigen", None)
        if callable(methode):
            methode(name)
