"""
DE: Werkzeug "Seiten drehen": Seiten per Maus-Drag frei geradeziehen, dazu
    Schnellaktionen fuer 90°/180°-Drehung und Spiegeln, jeweils wahlweise auf
    die aktuelle Seite, eine Auswahl oder alle Seiten angewendet. Fuer
    umgedreht eingescannte Doppelseiten gibt es eine Funktion, die
    abwechselnde Seiten in entgegengesetzte Richtungen dreht.

EN: "Rotate pages" tool: freely straighten pages via mouse drag, plus quick
    actions for 90°/180° rotation and mirroring, each applicable to the
    current page, a selection, or all pages. For alternately-scanned
    double-page spreads there's a function that rotates alternating pages
    in opposite directions.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QDoubleSpinBox,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core.rotate import normalisiert, rotiertes_bild, schraeglagen_korrektur_erkennen
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.ausrichtung import ausrichtung_pruefen
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import PageListWidget, basis_pixmap
from pdfkrams.gui.widgets.pdf_export import seitenliste_als_pdf_exportieren
from pdfkrams.gui.widgets.rotate_canvas import RotateCanvas
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

# DE: Groesse, in der die aktuelle Seite in der grossen Vorschau gerendert wird.
# EN: Size at which the current page is rendered in the large preview.
_VORSCHAU_GROESSE = 1000

_AKTUELLE_SEITE = "Aktuelle Seite"
_AUSGEWAEHLTE_SEITEN = "Ausgewählte Seiten"
_ALLE_SEITEN = "Alle Seiten"

# DE: Auswahl an Linienfarben fuer die Referenzlinien -- bewusst ueber den
#     Farbkreis verteilt, damit sich fuer so gut wie jede Seitenfarbe eine
#     gut sichtbare Variante findet (z. B. Gruen/Blau/Tuerkis auf einer
#     braeunlichen Seite, wo Rot kaum zu erkennen ist).
# EN: Selection of line colors for the reference lines -- deliberately
#     spread around the color wheel, so a clearly visible option exists
#     for almost any page color (e.g. green/blue/teal on a brownish page,
#     where red is hard to make out).
_LINIENFARBEN = [
    ("#ff4646", "Rot"),
    ("#3ecf4a", "Grün"),
    ("#3aa0ff", "Blau"),
    ("#ffd23a", "Gelb"),
    ("#2adfd0", "Türkis"),
    ("#ff4ad1", "Magenta"),
]


class RotateToolWidget(QWidget):
    """
    DE: GUI-Seite fuer das Geraderichten, Drehen und Spiegeln von Seiten.
        Arbeitet auf der von aussen uebergebenen, gemeinsamen Seitenliste.
    EN: GUI page for straightening, rotating, and mirroring pages. Works on
        the shared page list passed in from outside.
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        # DE: Verhindert Rueckkopplungsschleifen beim Synchronisieren von
        #     Canvas und Zahlenfeld waehrend des Ladens einer Seite.
        # EN: Prevents feedback loops when syncing canvas and spinbox
        #     while loading a page.
        self._synchronisiere = False

        self.liste.itemSelectionChanged.connect(self._auswahl_geaendert)
        self.liste.currentItemChanged.connect(lambda *_: self._auswahl_geaendert())

        # -- Vorschau + Aktionen / preview + actions --------------------
        self._canvas = RotateCanvas()
        self._canvas.winkelGeaendert.connect(self._winkel_von_canvas)
        self._canvas.aenderungBegonnen.connect(self.liste.vor_aenderung_sichern)
        self._canvas.linienfarbe_setzen(QColor(einstellungen.rotationslinien_farbe()))

        self._winkel_feld = QDoubleSpinBox()
        self._winkel_feld.setRange(-180.0, 180.0)
        self._winkel_feld.setDecimals(1)
        self._winkel_feld.setSuffix(" °")
        self._winkel_feld.setSingleStep(0.5)
        self._winkel_feld.valueChanged.connect(self._winkel_vom_feld)

        hinweis = QLabel(
            self.tr("Mit der Maus in der Vorschau ziehen, um die Seite geradezurichten "
                   "(die farbigen Linien helfen als Wasserwaage, Farbe unten wählbar). "
                   "Pfeiltasten für Feinjustierung, Umschalt+Pfeil für größere Schritte.")
        )
        hinweis.setWordWrap(True)

        # DE: Kleine, farbige Schaltflaechen zur Auswahl der Referenzlinien-
        #     Farbe -- z. B. hilfreich bei braeunlichen Seiten, auf denen
        #     die Standardfarbe Rot kaum zu erkennen ist. Exklusiv
        #     (QButtonGroup): immer genau eine Farbe aktiv, per weissem
        #     Rahmen markiert. Wahl wird in den Einstellungen gemerkt.
        # EN: Small, colored buttons to choose the reference-line color --
        #     e.g. helpful on brownish pages, where the default red is
        #     hard to make out. Exclusive (QButtonGroup): exactly one
        #     color active at a time, marked with a white border. The
        #     choice is remembered in settings.
        farbe_zeile = QHBoxLayout()
        farbe_zeile.addWidget(QLabel(self.tr("Linienfarbe:")))
        self._farb_gruppe = QButtonGroup(self)
        self._farb_gruppe.setExclusive(True)
        aktuelle_farbe = einstellungen.rotationslinien_farbe()
        for hex_wert, name in _LINIENFARBEN:
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedSize(24, 20)
            btn.setToolTip(self.tr(name))
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hex_wert}; border: 1px solid #888; }}"
                f"QPushButton:checked {{ border: 2px solid white; }}"
            )
            if hex_wert.lower() == aktuelle_farbe.lower():
                btn.setChecked(True)
            btn.clicked.connect(lambda _checked=False, h=hex_wert: self._linienfarbe_gewaehlt(h))
            self._farb_gruppe.addButton(btn)
            farbe_zeile.addWidget(btn)
        farbe_zeile.addStretch(1)

        zoom_zeile = QHBoxLayout()
        btn_zoom_aus = QPushButton("−")
        btn_zoom_aus.setFixedWidth(32)
        btn_zoom_aus.setToolTip(self.tr("Verkleinern"))
        btn_zoom_aus.clicked.connect(lambda: self._canvas.zoom_schritt(1 / 1.4))
        self._zoom_label = QLabel(self.tr("100 %"))
        self._zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._zoom_label.setFixedWidth(56)
        btn_zoom_ein = QPushButton("+")
        btn_zoom_ein.setFixedWidth(32)
        btn_zoom_ein.setToolTip(self.tr("Vergrößern"))
        btn_zoom_ein.clicked.connect(lambda: self._canvas.zoom_schritt(1.4))
        btn_einpassen = QPushButton(self.tr("Einpassen"))
        btn_einpassen.clicked.connect(lambda: self._canvas.einpassen())
        zoom_zeile.addWidget(btn_zoom_aus)
        zoom_zeile.addWidget(self._zoom_label)
        zoom_zeile.addWidget(btn_zoom_ein)
        zoom_zeile.addWidget(btn_einpassen)
        zoom_zeile.addStretch(1)
        self._canvas.zoomGeaendert.connect(self._zoom_anzeige_aktualisieren)

        self._geltungsbereich = QComboBox()
        self._geltungsbereich.addItem(self.tr(_AKTUELLE_SEITE), _AKTUELLE_SEITE)
        self._geltungsbereich.addItem(self.tr(_AUSGEWAEHLTE_SEITEN), _AUSGEWAEHLTE_SEITEN)
        self._geltungsbereich.addItem(self.tr(_ALLE_SEITEN), _ALLE_SEITEN)

        gruppe = QGroupBox(self.tr("Schnellaktionen – anwenden auf:"))
        gruppe_layout = QVBoxLayout(gruppe)
        gruppe_layout.addWidget(self._geltungsbereich)

        drehen_zeile = QHBoxLayout()
        for text, delta in (
            (self.tr("↺ 90°"), -90.0),
            (self.tr("↻ 90°"), 90.0),
            (self.tr("180°"), 180.0),
        ):
            btn = QPushButton(text)
            btn.clicked.connect(lambda _checked=False, d=delta: self._schnelldrehung(d))
            drehen_zeile.addWidget(btn)
        gruppe_layout.addLayout(drehen_zeile)

        # DE: Die Tastaturkuerzel Befehl-L/-R fuer diese beiden Drehungen
        #     leben NICHT an den Knoepfen oben (die richten sich nach dem
        #     "Anwenden auf"-Feld, siehe _ziel_elemente -- Vorgabe ist
        #     "Aktuelle Seite"), sondern als eigene QActions, die immer auf
        #     ALLE markierten Seiten wirken (siehe bearbeiten_aktionen()) --
        #     ausdruecklicher Nutzerwunsch: die Tastenkuerzel sollen sich
        #     verlaesslich wie in der Dateiliste selbst verhalten (Mehrfach-
        #     auswahl wirkt auf alle markierten Eintraege), unabhaengig
        #     davon, wie das Dropdown gerade eingestellt ist. main_window.py
        #     zeigt diese Actions im Bearbeiten-Menu, solange dieses
        #     Werkzeug sichtbar ist.
        # EN: The Cmd-L/-R keyboard shortcuts for these two rotations do
        #     NOT live on the buttons above (those follow the "apply to"
        #     field, see _ziel_elemente -- default is "current page"), but
        #     as their own QActions that always act on ALL marked pages
        #     (see bearbeiten_aktionen()) -- an explicit user request: the
        #     shortcuts should reliably behave like the file list itself
        #     (a multi-selection acts on every marked entry), regardless of
        #     how the dropdown happens to be set. main_window.py shows
        #     these actions in the Edit menu while this tool is visible.
        self._action_links_drehen = QAction(self.tr("Markierte Seiten 90° nach links drehen"), self)
        self._action_links_drehen.setShortcut(QKeySequence("Ctrl+L"))
        self._action_links_drehen.triggered.connect(lambda: self._schnelldrehung_markierung(-90.0))
        self._action_rechts_drehen = QAction(self.tr("Markierte Seiten 90° nach rechts drehen"), self)
        self._action_rechts_drehen.setShortcut(QKeySequence("Ctrl+R"))
        self._action_rechts_drehen.triggered.connect(lambda: self._schnelldrehung_markierung(90.0))

        spiegeln_zeile = QHBoxLayout()
        btn_spiegel_h = QPushButton(self.tr("Horizontal spiegeln"))
        btn_spiegel_h.clicked.connect(lambda: self._spiegeln("h"))
        btn_spiegel_v = QPushButton(self.tr("Vertikal spiegeln"))
        btn_spiegel_v.clicked.connect(lambda: self._spiegeln("v"))
        spiegeln_zeile.addWidget(btn_spiegel_h)
        spiegeln_zeile.addWidget(btn_spiegel_v)
        gruppe_layout.addLayout(spiegeln_zeile)

        weitere_zeile = QHBoxLayout()
        btn_zuruecksetzen = QPushButton(self.tr("Zurücksetzen"))
        btn_zuruecksetzen.setToolTip(self.tr("Drehung auf 0° und Spiegelung aus, für den gewählten Bereich."))
        btn_zuruecksetzen.clicked.connect(self._zuruecksetzen)
        btn_uebertragen = QPushButton(self.tr("Feinwinkel übertragen"))
        btn_uebertragen.setToolTip(
            self.tr("Den in der Vorschau eingestellten Winkel der aktuellen Seite auf den "
                   "gewählten Bereich übertragen.")
        )
        btn_uebertragen.clicked.connect(self._feinwinkel_uebertragen)
        weitere_zeile.addWidget(btn_zuruecksetzen)
        weitere_zeile.addWidget(btn_uebertragen)
        gruppe_layout.addLayout(weitere_zeile)

        btn_auto_erkennen = QPushButton(self.tr("Schräglage automatisch erkennen"))
        btn_auto_erkennen.setToolTip(
            self.tr("Schlägt für den gewählten Bereich je Seite einen Geraderichtungs-Winkel "
                   "vor, anhand der Textzeilen im Bild -- funktioniert nur bei Seiten mit "
                   "erkennbarem Zeilenmuster (nicht bei Fotos o. ä.), die dann unverändert "
                   "bleiben. Vorschlag wird direkt übernommen, aber wie gewohnt noch von "
                   "Hand nachjustierbar.")
        )
        btn_auto_erkennen.clicked.connect(self._winkel_automatisch_erkennen)
        gruppe_layout.addWidget(btn_auto_erkennen)

        # DE: Ausrichtung (auf dem Kopf/quer) per Texterkennung; leere Seiten
        #     nach den Nachbarseiten -- nur Vorschlag mit Rueckfrage.
        # EN: Orientation (upside down/sideways) via text recognition; blank
        #     pages from neighbouring pages -- only a suggestion, with a question.
        btn_ausrichtung = QPushButton(self.tr("Ausrichtung erkennen …"))
        btn_ausrichtung.setToolTip(
            self.tr("Prüft per Texterkennung, welche Seiten im gewählten Bereich auf dem Kopf "
                    "oder quer liegen; Seiten ohne Text werden nach den umliegenden Seiten "
                    "beurteilt. Zeigt die Vorschläge mit Begründung und dreht erst nach Rückfrage.")
        )
        btn_ausrichtung.clicked.connect(self._ausrichtung_erkennen)
        gruppe_layout.addWidget(btn_ausrichtung)

        # DE: Knopftext bewusst kurz -- "gerade/ungerade entgegengesetzt"
        #     stand frueher direkt im Text und war mit Abstand das
        #     breiteste Element im ganzen Werkzeug (386 px), was die
        #     gesamte Bedienspalte unnoetig breit hielt. Die Erklaerung
        #     steht jetzt vollstaendig im Tooltip.
        # EN: Button text deliberately short -- "odd/even opposite" used
        #     to be spelled out directly in the label and was by far the
        #     widest element in the whole tool (386 px), which forced the
        #     whole control column to stay needlessly wide. The
        #     explanation now lives entirely in the tooltip.
        btn_abwechselnd = QPushButton(self.tr("Abwechselnd 90° drehen"))
        btn_abwechselnd.setToolTip(
            self.tr("Für Hefte, die als Doppelseiten quer gescannt wurden: dreht jede "
                   "zweite Seite um +90°, die dazwischenliegenden um -90° (gerade/ungerade "
                   "entgegengesetzt).")
        )
        btn_abwechselnd.clicked.connect(self._abwechselnd_drehen)
        gruppe_layout.addWidget(btn_abwechselnd)

        self._btn_export = QPushButton(self.tr("Als PDF exportieren …"))
        self._btn_export.clicked.connect(self._exportieren)
        self._btn_export.setEnabled(self.liste.count() > 0)
        self.liste.geaendert.connect(
            lambda: self._btn_export.setEnabled(self.liste.count() > 0)
        )

        aussen = QVBoxLayout(self)
        aussen.addWidget(hinweis)
        aussen.addLayout(zoom_zeile)
        aussen.addLayout(farbe_zeile)
        aussen.addWidget(self._canvas, 1)
        aussen.addWidget(self._winkel_feld)
        aussen.addWidget(gruppe)
        aussen.addStretch(0)
        aussen.addWidget(self._btn_export)

        self._steuerung_aktivieren(self.liste.aktuelle_seite() is not None)
        self._auswahl_geaendert()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        # DE: Wird auch beim Wechsel zu diesem Werkzeug ueber die
        #     Seitenleiste ausgeloest (QStackedWidget zeigt/versteckt
        #     Seiten per show()/hide()) -- ohne das wuerde die Vorschau
        #     hier stehen bleiben, wenn sich die Seite in einem ANDEREN
        #     Werkzeug geaendert hat, waehrend dieses im Hintergrund war
        #     (die Auswahl in der Liste aendert sich dabei ja nicht, nur
        #     der Inhalt der Seite selbst).
        # EN: Also fires when switching to this tool via the sidebar
        #     (QStackedWidget shows/hides pages via show()/hide()) --
        #     without this, the preview here would stay stale if the page
        #     changed in a DIFFERENT tool while this one was in the
        #     background (the list selection itself doesn't change, only
        #     the page's own content).
        super().showEvent(event)
        self._auswahl_geaendert()

    # -- Geltungsbereich / scope resolution --------------------------------

    def _ziel_elemente(self) -> list[QListWidgetItem]:
        """DE: Listeneintraege liefern, auf die Schnellaktionen wirken sollen.
        EN: Return the list entries that quick actions should act on."""
        modus = self._geltungsbereich.currentData()
        if modus == _ALLE_SEITEN:
            return [self.liste.item(i) for i in range(self.liste.count())]
        if modus == _AUSGEWAEHLTE_SEITEN:
            gewaehlt = self.liste.selectedItems()
            if gewaehlt:
                return gewaehlt
        aktuell = self.liste.currentItem()
        return [aktuell] if aktuell else []

    # -- Auswahl / Vorschau laden --------------------------------------

    def _auswahl_geaendert(self) -> None:
        # DE: Fruehzeitig abbrechen, wenn dieses Werkzeug gerade gar nicht
        #     sichtbar ist (QStackedWidget zeigt ein anderes Werkzeug) --
        #     sonst rendert JEDES der acht Werkzeuge mit eigener grosser
        #     Vorschau (Drehen, Zuschneiden, Schwaerzen, Seitenmass, Teilen,
        #     Nummerieren, Lesezeichen, Bildbereinigung) bei JEDEM
        #     Seitenwechsel in der Liste mit -- unabhaengig davon, welches
        #     davon der Nutzer gerade sieht. Bei vielen Seiten war genau
        #     das die gemeldete Traeg­heit beim Durchklicken. showEvent()
        #     ruft diese Methode erneut auf, sobald das Werkzeug wieder
        #     sichtbar wird, und holt die Vorschau dann nach.
        # EN: Bail out early if this tool isn't currently visible
        #     (QStackedWidget is showing a different tool) -- otherwise
        #     EVERY one of the eight tools with its own large preview
        #     (Rotate, Crop, Redact, Page size, Split, Number, Bookmarks,
        #     Image cleanup) re-renders on EVERY page change in the list,
        #     regardless of which one the user is actually looking at.
        #     With many pages, that was exactly the reported sluggishness
        #     when clicking through pages. showEvent() calls this method
        #     again once the tool becomes visible again, catching the
        #     preview up at that point.
        if not self.isVisible():
            return
        wp = self.liste.aktuelle_seite()
        self._steuerung_aktivieren(wp is not None)
        if wp is None:
            self._canvas.seite_setzen(None, 0.0, False, False)
            return
        # DE: Bewusst basis_pixmap (ungedreht, gecacht) statt vorschau_pixmap
        #     -- die Canvas dreht/spiegelt selbst per painter.rotate(),
        #     braucht also das UNveraenderte Bild.
        # EN: Deliberately basis_pixmap (unrotated, cached) instead of
        #     vorschau_pixmap -- the canvas rotates/mirrors itself via
        #     painter.rotate(), so it needs the UNmodified image.
        pixmap = basis_pixmap(wp.source, _VORSCHAU_GROESSE)

        self._synchronisiere = True
        self._canvas.seite_setzen(pixmap, wp.rotation, wp.spiegel_h, wp.spiegel_v)
        self._winkel_feld.setValue(wp.rotation)
        self._synchronisiere = False
        QTimer.singleShot(0, self._nachbarn_vorwaermen)

    def _nachbarn_vorwaermen(self) -> None:
        """DE: Waermt den Vorschau-Cache (siehe basis_pixmap) fuer die
            direkten Nachbarseiten der aktuellen Auswahl vor -- verzoegert
            auf den naechsten Event-Loop-Durchlauf, damit die aktuelle
            Seite sofort angezeigt wird und das Vorwaermen nur Zeit
            nutzt, die sonst ungenutzt bliebe. Macht das Weiterblaettern
            durch viele Seiten in der Praxis fast immer treffer-schnell,
            statt bei jeder neuen Seite erneut das PDF/Bild rendern zu
            muessen.
        EN: Warms the preview cache (see basis_pixmap) for the direct
            neighbors of the current selection -- deferred to the next
            event loop pass, so the current page displays immediately and
            warming only uses time that would otherwise go unused. In
            practice makes flipping through many pages nearly always
            cache-hit-fast, instead of re-rendering the PDF/image on every
            new page."""
        zeile = self.liste.currentRow()
        for nachbar_zeile in (zeile - 1, zeile + 1):
            item = self.liste.item(nachbar_zeile)
            if item is None:
                continue
            nachbar_wp = item.data(Qt.ItemDataRole.UserRole)
            basis_pixmap(nachbar_wp.source, _VORSCHAU_GROESSE)

    def _zoom_anzeige_aktualisieren(self, zoom: float) -> None:
        self._zoom_label.setText(self.tr("{0} %").format(round(zoom * 100)))

    def _steuerung_aktivieren(self, an: bool) -> None:
        self._canvas.setEnabled(an)
        self._winkel_feld.setEnabled(an)

    # -- Live-Winkel der aktuellen Seite / live angle of the current page --

    def _winkel_von_canvas(self, winkel: float) -> None:
        if self._synchronisiere:
            return
        self._synchronisiere = True
        self._winkel_feld.setValue(winkel)
        self._synchronisiere = False
        self._aktuelle_seite_winkel_setzen(winkel)

    def _winkel_vom_feld(self, winkel: float) -> None:
        if self._synchronisiere:
            return
        self._synchronisiere = True
        self._canvas.winkel_setzen(winkel)
        self._synchronisiere = False
        self._aktuelle_seite_winkel_setzen(winkel)

    def _aktuelle_seite_winkel_setzen(self, winkel: float) -> None:
        item = self.liste.currentItem()
        if item is None:
            return
        wp = item.data(Qt.ItemDataRole.UserRole)
        wp.rotation = normalisiert(winkel)
        self.liste.item_aktualisieren(item)

    def _linienfarbe_gewaehlt(self, hex_wert: str) -> None:
        self._canvas.linienfarbe_setzen(QColor(hex_wert))
        einstellungen.rotationslinien_farbe_setzen(hex_wert)

    # -- Schnellaktionen / quick actions ------------------------------------

    def _schnelldrehung(self, delta_grad: float) -> None:
        self.liste.vor_aenderung_sichern()
        for item in self._ziel_elemente():
            wp = item.data(Qt.ItemDataRole.UserRole)
            wp.rotation = normalisiert(wp.rotation + delta_grad)
            self.liste.item_aktualisieren(item)
        # DE: Aktuelle Seite je nach Einstellung weiterruecken (nicht bei
        #     "Alle Seiten"); die Markierung bleibt erhalten.
        # EN: Move the current page on per setting (not for "All pages");
        #     the selection is kept.
        if self._geltungsbereich.currentData() != _ALLE_SEITEN:
            self.liste.weiterspringen("drehen")
        self._auswahl_geaendert()

    def _schnelldrehung_markierung(self, delta_grad: float) -> None:
        """DE: Wie _schnelldrehung(), aber IMMER auf alle markierten
            Eintraege (Mehrfachauswahl) angewendet, notfalls den
            fokussierten Eintrag -- unabhaengig vom "Anwenden auf"-Feld.
            Fuer die Tastenkuerzel Befehl-L/-R, siehe deren Erzeugung oben.
        EN: Like _schnelldrehung(), but ALWAYS applied to every marked
            entry (multi-selection), falling back to the focused entry --
            independent of the "apply to" field. For the Cmd-L/-R
            keyboard shortcuts, see where they're created above."""
        ziel = self.liste.selectedItems() or ([self.liste.currentItem()] if self.liste.currentItem() else [])
        if not ziel:
            return
        self.liste.vor_aenderung_sichern()
        for item in ziel:
            wp = item.data(Qt.ItemDataRole.UserRole)
            wp.rotation = normalisiert(wp.rotation + delta_grad)
            self.liste.item_aktualisieren(item)
        self._auswahl_geaendert()

    def bearbeiten_aktionen(self) -> list[QAction]:
        """DE: Aktionen, die main_window.py im Bearbeiten-Menu zeigen soll,
            solange dieses Werkzeug sichtbar ist.
        EN: Actions main_window.py should show in the Edit menu while
            this tool is visible."""
        return [self._action_links_drehen, self._action_rechts_drehen]

    def _spiegeln(self, achse: str) -> None:
        self.liste.vor_aenderung_sichern()
        for item in self._ziel_elemente():
            wp = item.data(Qt.ItemDataRole.UserRole)
            if achse == "h":
                wp.spiegel_h = not wp.spiegel_h
            else:
                wp.spiegel_v = not wp.spiegel_v
            self.liste.item_aktualisieren(item)
        self._auswahl_geaendert()

    def _zuruecksetzen(self) -> None:
        self.liste.vor_aenderung_sichern()
        for item in self._ziel_elemente():
            wp = item.data(Qt.ItemDataRole.UserRole)
            wp.rotation = 0.0
            wp.spiegel_h = False
            wp.spiegel_v = False
            self.liste.item_aktualisieren(item)
        self._auswahl_geaendert()

    def _feinwinkel_uebertragen(self) -> None:
        quelle = self.liste.currentItem()
        if quelle is None:
            return
        winkel = quelle.data(Qt.ItemDataRole.UserRole).rotation
        self.liste.vor_aenderung_sichern()
        for item in self._ziel_elemente():
            wp = item.data(Qt.ItemDataRole.UserRole)
            wp.rotation = winkel
            self.liste.item_aktualisieren(item)
        self._auswahl_geaendert()

    def _winkel_automatisch_erkennen(self) -> None:
        """DE: Schlaegt fuer jede Seite im gewaehlten Bereich per
            Projektionsprofil-Analyse einen Geraderichtungswinkel vor und
            setzt ihn direkt (wie bei einer manuellen Eingabe -- weiter per
            Ziehen/Zahlenfeld korrigierbar). Seiten ohne zuverlaessig
            erkennbares Zeilenmuster (Fotos, grafiklastige Seiten) bleiben
            unveraendert; am Ende wird gemeldet, fuer wie viele das der
            Fall war.
        EN: Suggests a straightening angle for every page in the selected
            scope via projection-profile analysis and sets it directly
            (like a manual entry -- still adjustable afterwards via
            dragging/the number field). Pages without a reliably detectable
            line pattern (photos, graphics-heavy pages) are left unchanged;
            at the end, it's reported for how many that was the case."""
        ziel = self._ziel_elemente()
        if not ziel:
            einblenden(
                self, self.tr("Keine Auswahl"), self.tr("Bitte zuerst Seiten in der Liste links auswählen.")
            )
            return
        self.liste.vor_aenderung_sichern()
        unsicher = []
        anzeige = Fortschrittsanzeige(self, self.tr("Schräglage wird erkannt …"), len(ziel))
        try:
            for i, item in enumerate(ziel, start=1):
                wp = item.data(Qt.ItemDataRole.UserRole)
                bild, _dpi = rotiertes_bild(wp.source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
                korrektur = schraeglagen_korrektur_erkennen(bild)
                if korrektur is None:
                    unsicher.append(wp.source.path.name)
                else:
                    wp.rotation = normalisiert(wp.rotation + korrektur)
                    self.liste.item_aktualisieren(item)
                anzeige.callback(i, len(ziel))
        except Abgebrochen:
            return
        finally:
            anzeige.schliessen()
        self._auswahl_geaendert()
        if unsicher:
            einblenden(
                self, self.tr("Teilweise kein Vorschlag"),
                self.tr("Für {0} von {1} Seite(n) wurde keine zuverlässige Schräglage erkannt "
                       "(unverändert gelassen):\n{2}").format(
                    len(unsicher), len(ziel), "\n".join(unsicher[:10])
                ),
            )

    def _ausrichtung_erkennen(self) -> None:
        """DE: Ausrichtung des gewaehlten Bereichs pruefen und nach Rueckfrage
            korrigieren (gui/widgets/ausrichtung.py).
        EN: Check the orientation of the selected scope and correct it after
            asking (gui/widgets/ausrichtung.py)."""
        if ausrichtung_pruefen(self, self.liste, self._ziel_elemente()):
            self._auswahl_geaendert()

    def _abwechselnd_drehen(self) -> None:
        elemente = self._ziel_elemente()
        if len(elemente) < 2:
            einblenden(
                self, self.tr("Zu wenige Seiten"),
                self.tr("Dafür müssen mindestens zwei Seiten im gewählten Bereich liegen."),
            )
            return
        self.liste.vor_aenderung_sichern()
        for i, item in enumerate(elemente):
            wp = item.data(Qt.ItemDataRole.UserRole)
            delta = 90.0 if i % 2 == 0 else -90.0
            wp.rotation = normalisiert(wp.rotation + delta)
            self.liste.item_aktualisieren(item)
        self._auswahl_geaendert()

    # -- Export -------------------------------------------------------------

    def _exportieren(self) -> None:
        seitenliste_als_pdf_exportieren(
            self, self.liste,
            dialog_titel=self.tr("PDF speichern unter"),
            dateiname_vorschlag=self.tr("gedreht.pdf"),
            dialog_filter=self.tr("PDF-Datei (*.pdf)"),
            fortschritt_text=self.tr("PDF wird erstellt …"),
            fehler_titel=self.tr("Export fehlgeschlagen"),
            erfolg_titel=self.tr("Fertig"),
            erfolg_text_vorlage=self.tr("PDF gespeichert unter:\n{0}"),
        )
