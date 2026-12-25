"""
DE: Einstellungen-Fenster (macOS: "Einstellungen …" im Anwendungsmenü,
    Cmd+,) -- Sprache, Maßeinheit, Datumsformat, Standard-Anbieter und
    Schwärzungsfarbe. Änderungen wirken sofort (alles außer Sprache) bzw.
    nach einem Neustart (Sprache -- ein Neuaufbau aller bereits
    erzeugten Fenster/Werkzeuge mit neuen Texten wäre deutlich
    aufwendiger und fehleranfälliger als ein einfacher Neustart-Hinweis).

EN: Preferences window (macOS: "Preferences …" in the application menu,
    Cmd+,) -- language, measurement unit, date format, default provider,
    and redaction color. Changes take effect immediately (everything
    except language) resp. after a restart (language -- rebuilding
    every already-created window/tool with new text would be
    considerably more complex and error-prone than a simple restart
    notice).
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from pdfkrams.einstellungen import (
    DATUMSFORMATE,
    MASSEINHEITEN,
    SPRACHEN,
    WEITERSPRINGEN_ARTEN,
    WEITERSPRINGEN_WERKZEUGE,
    einstellungen,
)


class EinstellungenDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Einstellungen"))
        self.setMinimumWidth(360)

        # DE: Merken, welche Sprache beim Oeffnen dieses Fensters aktiv
        #     war -- nur dann, wenn sich das aendert, macht ein
        #     Neustart-Hinweis Sinn.
        # EN: Remember which language was active when this window opened
        #     -- a restart notice only makes sense once that actually
        #     changes.
        self._sprache_beim_start = einstellungen.sprache()

        # DE: Cmd+W (StandardKey.Close) schliesst dieses Fenster --
        #     ohne das tut Cmd+W hier gar nichts: das Kuerzel ist nur auf
        #     der QAction im Hauptfenster registriert, dessen Shortcuts
        #     aber nicht ausgeloest werden, waehrend dieser modale Dialog
        #     im Vordergrund ist. Escape schliesst bereits automatisch
        #     (QDialog-Standardverhalten), Cmd+W ergaenzt das macOS-
        #     ueblich.
        # EN: Cmd+W (StandardKey.Close) closes this window -- without
        #     this, Cmd+W does nothing here: the shortcut is only
        #     registered on the QAction in the main window, whose
        #     shortcuts don't fire while this modal dialog is in front.
        #     Escape already closes it automatically (QDialog's default
        #     behavior), Cmd+W adds the macOS-conventional equivalent.
        QShortcut(QKeySequence.StandardKey.Close, self, activated=self.close)

        self._sprache_feld = QComboBox()
        for code, name in SPRACHEN.items():
            self._sprache_feld.addItem(name, code)
        self._sprache_feld.setCurrentIndex(self._sprache_feld.findData(einstellungen.sprache()))
        self._sprache_feld.currentIndexChanged.connect(self._sprache_geaendert)

        self._sprache_hinweis = QLabel()
        self._sprache_hinweis.setWordWrap(True)
        self._sprache_hinweis.setStyleSheet("color: gray;")

        self._masseinheit_feld = QComboBox()
        for code, name in MASSEINHEITEN.items():
            # DE: self.tr(name) -- Uebersetzung wird von Hand in der .ts
            #     ergaenzt (siehe main_window.py fuer denselben Ansatz).
            # EN: self.tr(name) -- translation added by hand to the .ts
            #     (see main_window.py for the same approach).
            self._masseinheit_feld.addItem(self.tr(name), code)
        self._masseinheit_feld.setCurrentIndex(self._masseinheit_feld.findData(einstellungen.masseinheit()))
        self._masseinheit_feld.currentIndexChanged.connect(self._masseinheit_geaendert)

        masseinheit_hinweis = QLabel(
            self.tr("Betrifft das Werkzeug „Seitenmaß normieren“ -- wird bewusst "
                   "nicht aus den Systemeinstellungen übernommen, da die "
                   "bearbeiteten PDFs aus jedem Land stammen können, unabhängig "
                   "davon, wie dieser Rechner eingestellt ist.")
        )
        masseinheit_hinweis.setWordWrap(True)
        masseinheit_hinweis.setStyleSheet("color: gray;")

        self._datumsformat_feld = QComboBox()
        for code, name in DATUMSFORMATE.items():
            self._datumsformat_feld.addItem(self.tr(name), code)
        self._datumsformat_feld.setCurrentIndex(self._datumsformat_feld.findData(einstellungen.datumsformat()))
        self._datumsformat_feld.currentIndexChanged.connect(self._datumsformat_geaendert)

        # DE: Eigenes Muster (nur bei Format "eigen") + Live-Beispiel.
        # EN: Own pattern (only for format "eigen") + live example.
        self._datumsmuster_feld = QLineEdit(einstellungen.datumsmuster())
        self._datumsmuster_feld.setPlaceholderText(self.tr("z. B. TT.MM.JJJJ oder MMM JJ"))
        self._datumsmuster_feld.setToolTip(self.tr(
            "Bausteine: JJJJ = Jahr vierstellig, JJ = Jahr zweistellig, MMMM = Monat ausgeschrieben, "
            "MMM = Monatskürzel, MM = Monat als Zahl, TT = Tag. Alles andere bleibt stehen."))
        self._datumsmuster_feld.textChanged.connect(self._datumsmuster_geaendert)
        self._datumsbeispiel = QLabel()
        self._datumsbeispiel.setStyleSheet("color: gray;")
        self._datumsformat_anzeige_aktualisieren()

        datumsformat_hinweis = QLabel(
            self.tr("Gilt für das Ausgabedatum im Namensbaukasten (Speichern unter, Batch-Umbenennen) und das "
                    "Releasedatum im Werkzeug „Metadaten bearbeiten“. Voreinstellungen des Namensbaukastens "
                    "können ein eigenes Format festlegen. Fehlt der Tag (z. B. „1998-05“), entfällt er.")
        )
        datumsformat_hinweis.setWordWrap(True)
        datumsformat_hinweis.setStyleSheet("color: gray;")

        self._anbieter_feld = QLineEdit(einstellungen.anbieter_standard())
        self._anbieter_feld.textChanged.connect(einstellungen.anbieter_standard_setzen)

        anbieter_hinweis = QLabel(
            self.tr("Vorbelegung für „Anbieter“ im Werkzeug „Metadaten bearbeiten“ -- leer lassen, um "
                   "stattdessen immer den zuletzt dort eingetragenen Anbieter vorzuschlagen.")
        )
        anbieter_hinweis.setWordWrap(True)
        anbieter_hinweis.setStyleSheet("color: gray;")

        self._schwaerzungsfarbe_feld = QPushButton()
        self._schwaerzungsfarbe_feld.clicked.connect(self._schwaerzungsfarbe_waehlen)
        self._schwaerzungsfarbe_anzeige_aktualisieren(einstellungen.schwaerzungsfarbe())

        schwaerzungsfarbe_hinweis = QLabel(
            self.tr("Farbe für neu eingebrannte Schwärzungen im Werkzeug „Schwärzen“ -- deckend, keine "
                   "Transparenz. Ändert nur die Farbe, nicht, dass darunterliegender Inhalt dauerhaft "
                   "zerstört wird.")
        )
        schwaerzungsfarbe_hinweis.setWordWrap(True)
        schwaerzungsfarbe_hinweis.setStyleSheet("color: gray;")

        self._updates_feld = QCheckBox(self.tr("Beim Start nach neuen Versionen suchen"))
        self._updates_feld.setChecked(einstellungen.updates_pruefen())
        self._updates_feld.toggled.connect(einstellungen.updates_pruefen_setzen)

        updates_hinweis = QLabel(
            self.tr("Aus (Standard): Die App stellt dann überhaupt keine Internetverbindung "
                   "her. Ein (angeschaltet): einmal beim Start eine einzelne, anonyme Anfrage "
                   "an GitHub, ob eine neuere Version vorliegt -- bei Erfolg ein Hinweis mit "
                   "Link zur Downloadseite, sonst bleibt es unbemerkt im Hintergrund.")
        )
        updates_hinweis.setWordWrap(True)
        updates_hinweis.setStyleSheet("color: gray;")

        formular = QFormLayout()
        formular.addRow(self.tr("Sprache:"), self._sprache_feld)
        formular.addRow("", self._sprache_hinweis)
        formular.addRow(self.tr("Maßeinheit:"), self._masseinheit_feld)
        formular.addRow("", masseinheit_hinweis)
        formular.addRow(self.tr("Datumsformat:"), self._datumsformat_feld)
        formular.addRow(self.tr("Eigenes Muster:"), self._datumsmuster_feld)
        formular.addRow(self.tr("Beispiel:"), self._datumsbeispiel)
        formular.addRow("", datumsformat_hinweis)
        self._namensbaukasten_feld = QCheckBox(self.tr("Bei „Speichern unter“ zuerst den Namensbaukasten zeigen"))
        self._namensbaukasten_feld.setChecked(einstellungen.namensbaukasten_beim_speichern())
        self._namensbaukasten_feld.toggled.connect(einstellungen.namensbaukasten_beim_speichern_setzen)
        formular.addRow(self.tr("Dateiname:"), self._namensbaukasten_feld)
        formular.addRow(self.tr("Anbieter (Standard):"), self._anbieter_feld)
        formular.addRow("", anbieter_hinweis)
        formular.addRow(self.tr("Schwärzungsfarbe:"), self._schwaerzungsfarbe_feld)
        formular.addRow("", schwaerzungsfarbe_hinweis)
        formular.addRow(self.tr("Updates:"), self._updates_feld)
        formular.addRow("", updates_hinweis)

        # DE: Weiterspringen nach "Anwenden" je Werkzeug (seit 2.0). Die
        #     Markierung bleibt dabei immer erhalten, nur die aktuelle
        #     (orange umrandete) Seite wandert.
        # EN: Advance after "Apply" per tool (since 2.0). The selection is
        #     always kept, only the current (orange-framed) page moves.
        sprung_gruppe = QGroupBox(self.tr("Nach dem Bearbeiten einer Seite weiterspringen"))
        sprung_raster = QGridLayout(sprung_gruppe)
        self._sprung_felder: dict[str, QComboBox] = {}
        for i, (schluessel, werkzeugname) in enumerate(WEITERSPRINGEN_WERKZEUGE.items()):
            feld = QComboBox()
            for art, anzeige in WEITERSPRINGEN_ARTEN.items():
                feld.addItem(self.tr(anzeige), art)
            feld.setCurrentIndex(max(0, feld.findData(einstellungen.weiterspringen(schluessel))))
            feld.currentIndexChanged.connect(
                lambda _i, k=schluessel, f=feld: einstellungen.weiterspringen_setzen(k, f.currentData()))
            self._sprung_felder[schluessel] = feld
            zeile, spalte = divmod(i, 2)
            sprung_raster.addWidget(QLabel(self.tr(werkzeugname) + ":"), zeile, spalte * 2)
            sprung_raster.addWidget(feld, zeile, spalte * 2 + 1)
        sprung_hinweis = QLabel(self.tr(
            "Gilt, wenn auf die aktuelle oder die markierten Seiten angewendet wird (nicht bei „Alle Seiten“). "
            "Die Markierung bleibt erhalten; nur die aktuelle, orange umrandete Seite wandert weiter."))
        sprung_hinweis.setWordWrap(True)
        sprung_raster.addWidget(sprung_hinweis, (len(WEITERSPRINGEN_WERKZEUGE) + 1) // 2, 0, 1, 4)

        layout = QVBoxLayout(self)
        layout.addLayout(formular)
        layout.addWidget(sprung_gruppe)

    def _schwaerzungsfarbe_anzeige_aktualisieren(self, hex_code: str) -> None:
        self._schwaerzungsfarbe_feld.setText(hex_code.upper())
        self._schwaerzungsfarbe_feld.setStyleSheet(
            f"background-color: {hex_code}; color: {'white' if QColor(hex_code).lightness() < 128 else 'black'};"
        )

    def _schwaerzungsfarbe_waehlen(self) -> None:
        farbe = QColorDialog.getColor(QColor(einstellungen.schwaerzungsfarbe()), self, self.tr("Schwärzungsfarbe wählen"))
        if not farbe.isValid():
            return
        hex_code = farbe.name()
        einstellungen.schwaerzungsfarbe_setzen(hex_code)
        self._schwaerzungsfarbe_anzeige_aktualisieren(hex_code)

    def _datumsformat_geaendert(self, _index: int) -> None:
        einstellungen.datumsformat_setzen(self._datumsformat_feld.currentData())
        self._datumsformat_anzeige_aktualisieren()

    def _datumsmuster_geaendert(self, text: str) -> None:
        einstellungen.datumsmuster_setzen(text)
        self._datumsformat_anzeige_aktualisieren()

    def _datumsformat_anzeige_aktualisieren(self) -> None:
        """DE: Musterfeld nur bei "eigen" aktiv; Beispiel mit 17.05.1998.
        EN: Pattern field only active for "eigen"; example with 17 May 1998."""
        self._datumsmuster_feld.setEnabled(einstellungen.datumsformat() == "eigen")
        self._datumsbeispiel.setText(self.tr("{0}  (ohne Tag: {1})").format(
            einstellungen.datum_formatieren("1998-05-17"), einstellungen.datum_formatieren("1998-05")))

    def _sprache_geaendert(self, _index: int) -> None:
        code = self._sprache_feld.currentData()
        einstellungen.sprache_setzen(code)
        geaendert = code != self._sprache_beim_start
        self._sprache_hinweis.setText(
            self.tr("Wird erst nach einem Neustart des Programms wirksam.") if geaendert else ""
        )

    def _masseinheit_geaendert(self, _index: int) -> None:
        einstellungen.masseinheit_setzen(self._masseinheit_feld.currentData())
