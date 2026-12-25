"""
DE: Werkzeug "Seitenzahlen und Stempel": auf eine Stelle der Seite klicken
    und dort eine Seitenzahl bzw. einen Stempeltext ("12", "Seite 12",
    "- 12 -", eigener Text mit Platzhaltern) aufdrucken -- Schrift, Groesse,
    Farbe und Ausrichtung waehlbar, auf einen Seitenbereich uebertragbar,
    auf Seiten mit gerader Nummer auf Wunsch gespiegelt (Buchlogik: aussen
    bleibt aussen). Der Aufdruck haengt zunaechst nur an der WorkingPage
    (Feld `stempel`) und wird erst beim Speichern als echter Vektortext
    (durchsuchbar) geschrieben, siehe core/stempel.py und core/combine.py.
    Die grosse Vorschau ist eine eigene Leinwand mit Zoom (Zwei-Finger-
    Zoom, Befehl/Strg+Scrollen) und Verschieben (Scrollen bzw. Ziehen mit
    rechter/mittlerer Maustaste); Klicken/Ziehen mit links setzt den
    Ankerpunkt.

EN: "Page numbers and stamps" tool: click a spot on the page and print a
    page number or stamp text there ("12", "Page 12", "- 12 -", custom
    text with placeholders) -- font, size, colour and alignment selectable,
    transferable to a page range, optionally mirrored on pages with an even
    number (book logic: outside stays outside). The imprint is first only
    attached to the WorkingPage (field `stempel`) and is written as real
    vector text (searchable) on save, see core/stempel.py and
    core/combine.py. The large preview is a dedicated canvas with zoom
    (two-finger pinch, Cmd/Ctrl+scroll) and panning (scroll resp. drag with
    the right/middle mouse button); left click/drag sets the anchor point.
"""

from __future__ import annotations

import copy

from PySide6.QtCore import QCoreApplication, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core.document import seitengroesse_pt
from pdfkrams.core.stempel import (
    FORMATE,
    PLATZHALTER,
    SCHRIFTEN,
    Stempel,
    gespiegelt,
    stempel_fuer_bereich,
    stempel_text,
)
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import _QT_SCHRIFT, PageListWidget, vorschau_pixmap
from pdfkrams.gui.widgets.zoom import ZOOM_MAX, ZOOM_MIN, ZoomGestenMixin, ist_zoom_rad, mausrad_faktor
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

_VORSCHAU_GROESSE = 1200

# DE: Bereichsauswahl (interne Kennung = deutscher Anzeigetext, per self.tr uebersetzt).
# EN: Range choice (internal key = German display text, translated via self.tr).
_ALLE = "Alle Seiten"
_MARKIERTE = "Markierte Seiten"
_VON_BIS = "Seiten von – bis"

_EIGENER_TEXT = "Eigener Text …"

# DE: Anzeigenamen der Ausrichtungen. EN: Display names of the alignments.
_AUSRICHTUNG_NAMEN = {"links": "Links vom Punkt", "mitte": "Mittig am Punkt", "rechts": "Rechts endend am Punkt"}

# DE: Schnellpositionen: (Anzeigename, x, y, Ausrichtung, gespiegelt?) --
#     None = Spiegel-Haken unveraendert lassen. Lage gilt fuer Seiten mit
#     UNGERADER Nummer (rechte Buchseite), siehe stempel_fuer_bereich().
# EN: Quick positions: (display name, x, y, alignment, mirrored?) -- None =
#     leave the mirror checkbox unchanged. The position applies to pages
#     with an ODD number (right-hand book page), see stempel_fuer_bereich().
_SCHNELLPOSITIONEN = (
    ("Unten mittig", 0.5, 0.95, "mitte", None),
    ("Unten außen (Buch)", 0.92, 0.95, "rechts", True),
    ("Unten rechts", 0.92, 0.95, "rechts", False),
    ("Unten links", 0.08, 0.95, "links", False),
    ("Oben mittig", 0.5, 0.05, "mitte", None),
    ("Oben außen (Buch)", 0.92, 0.05, "rechts", True),
    ("Oben rechts", 0.92, 0.05, "rechts", False),
    ("Oben links", 0.08, 0.05, "links", False),
)


def _tr(text: str) -> str:
    """DE: Uebersetzung im Kontext des Werkzeugs (fuer Modul-Konstanten).
    EN: Translation in the tool's context (for module constants)."""
    return QCoreApplication.translate("StempelToolWidget", text)


class StempelCanvas(ZoomGestenMixin, QWidget):
    """
    DE: Grosse Seitenvorschau mit Live-Vorschau des Aufdrucks und
        Ankermarkierung. Linksklick/-ziehen meldet den Ankerpunkt als
        Anteil 0..1 der angezeigten Seite (`ankerGesetzt`); Zoom per
        Pinch/Befehl+Rad, Verschieben per Rad bzw. Ziehen mit rechter/
        mittlerer Taste. Die Textvorschau rechnet genau wie
        page_list._stempel_zeichnen (Schriftgroesse in Punkt relativ zur
        Seitenhoehe, Grundlinie 0,35 em unter dem Anker).
    EN: Large page preview with a live preview of the imprint and an anchor
        marker. Left click/drag reports the anchor point as a fraction 0..1
        of the displayed page (`ankerGesetzt`); zoom via pinch/Cmd+wheel,
        pan via wheel resp. dragging with the right/middle button. The text
        preview computes exactly like page_list._stempel_zeichnen (font
        size in points relative to the page height, baseline 0.35 em below
        the anchor).
    """

    ankerGesetzt = Signal(float, float)
    zoomGeaendert = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 320)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._pixmap: QPixmap | None = None
        self._hoehe_pt = 842.0
        self._stempel: Stempel | None = None
        self._gesamt = 0
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self._anker_ziehen = False
        self._pan_start: QPointF | None = None
        self.gesten_aktivieren()

    # -- Zustand / state ---------------------------------------------------

    def seite_setzen(self, pixmap: QPixmap | None, hoehe_pt: float, zoom_behalten: bool = True) -> None:
        """DE: Neue Seite (Pixmap der ANGEZEIGTEN Seite + deren Hoehe in Punkt).
        EN: New page (pixmap of the DISPLAYED page + its height in points)."""
        self._pixmap = pixmap
        self._hoehe_pt = max(1.0, hoehe_pt)
        if not zoom_behalten:
            self.einpassen()
        self.update()

    def stempel_setzen(self, stempel: Stempel | None, gesamt: int = 0) -> None:
        """DE: Live-Vorschau-Stempel (in angezeigten Koordinaten).
        EN: Live preview stamp (in displayed coordinates)."""
        self._stempel = stempel
        self._gesamt = gesamt
        self.update()

    # -- Zoom / Verschieben / zoom / pan -------------------------------------

    def einpassen(self) -> None:
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self.zoomGeaendert.emit(self._zoom)
        self.update()

    def zoom_schritt(self, faktor: float) -> None:
        self._zoom_setzen(self._zoom * faktor, QPointF(self.width() / 2, self.height() / 2))

    def _zoom_setzen(self, neuer_zoom: float, anker: QPointF) -> None:
        """DE: Zoomen, der Bildpunkt unter `anker` bleibt stehen.
        EN: Zoom, the image point under `anker` stays put."""
        neuer_zoom = max(ZOOM_MIN, min(ZOOM_MAX, neuer_zoom))
        if abs(neuer_zoom - self._zoom) < 1e-9:
            return
        vorher = self.bild_rechteck()
        if vorher.isEmpty():
            self._zoom = neuer_zoom
        else:
            rel_x = (anker.x() - vorher.left()) / vorher.width()
            rel_y = (anker.y() - vorher.top()) / vorher.height()
            self._zoom = neuer_zoom
            if self._zoom <= ZOOM_MIN + 1e-9:
                self._pan = QPointF(0, 0)
            else:
                nachher = self.bild_rechteck()
                self._pan += QPointF(anker.x() - (nachher.left() + rel_x * nachher.width()),
                                     anker.y() - (nachher.top() + rel_y * nachher.height()))
        self.zoomGeaendert.emit(self._zoom)
        self.update()

    def bild_rechteck(self) -> QRectF:
        """DE: Rechteck der angezeigten Seite (skaliert, zentriert, gezoomt, verschoben).
        EN: Rectangle of the displayed page (scaled, centred, zoomed, panned)."""
        if self._pixmap is None or self._pixmap.isNull():
            return QRectF()
        faktor = min(self.width() * 0.94 / self._pixmap.width(),
                     self.height() * 0.94 / self._pixmap.height()) * self._zoom
        b, h = self._pixmap.width() * faktor, self._pixmap.height() * faktor
        return QRectF((self.width() - b) / 2 + self._pan.x(), (self.height() - h) / 2 + self._pan.y(), b, h)

    def wheelEvent(self, event) -> None:  # noqa: N802
        if ist_zoom_rad(event):
            self._zoom_setzen(self._zoom * mausrad_faktor(event), event.position())
        else:
            delta = event.pixelDelta() if not event.pixelDelta().isNull() else event.angleDelta() / 8
            self._pan += QPointF(delta.x(), delta.y())
            self.update()
        event.accept()

    # -- Maus / mouse ----------------------------------------------------------

    def _anker_melden(self, pos: QPointF) -> None:
        r = self.bild_rechteck()
        if r.isEmpty():
            return
        x = min(1.0, max(0.0, (pos.x() - r.left()) / r.width()))
        y = min(1.0, max(0.0, (pos.y() - r.top()) / r.height()))
        self.ankerGesetzt.emit(x, y)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self.bild_rechteck().contains(event.position()):
                self._anker_ziehen = True
                self._anker_melden(event.position())
        elif event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._anker_ziehen:
            self._anker_melden(event.position())
        elif self._pan_start is not None:
            self._pan += event.position() - self._pan_start
            self._pan_start = event.position()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._anker_ziehen = False
        if self._pan_start is not None:
            self._pan_start = None
            self.setCursor(Qt.CursorShape.CrossCursor)

    # -- Zeichnen / painting -----------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#2b2b2b"))
        r = self.bild_rechteck()
        if r.isEmpty():
            painter.setPen(QColor("#aaaaaa"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             QCoreApplication.translate("StempelCanvas", "Keine Seite ausgewählt"))
            return
        painter.drawPixmap(r, self._pixmap, QRectF(self._pixmap.rect()))
        st = self._stempel
        if st is None:
            return
        skala = r.height() / self._hoehe_pt
        ax, ay = r.left() + st.x * r.width(), r.top() + st.y * r.height()
        text = stempel_text(st.vorlage, st.nummer, self._gesamt).replace("  ", " ")
        if text.strip():
            familie, fett = _QT_SCHRIFT.get(st.schrift, ("Helvetica", False))
            schrift = QFont(familie)
            schrift.setBold(fett)
            schrift.setPixelSize(max(1, round(st.groesse * skala)))
            painter.setFont(schrift)
            painter.setPen(QColor(st.farbe))
            breite = painter.fontMetrics().horizontalAdvance(text)
            x = ax
            if st.ausrichtung == "mitte":
                x -= breite / 2
            elif st.ausrichtung == "rechts":
                x -= breite
            painter.drawText(QPointF(x, ay + st.groesse * skala * 0.35), text)
        # DE: Ankermarkierung (Fadenkreuz). EN: Anchor marker (crosshair).
        painter.setPen(QPen(QColor(0, 150, 255, 220), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(ax, ay), 5, 5)
        painter.drawLine(QPointF(ax - 10, ay), QPointF(ax + 10, ay))
        painter.drawLine(QPointF(ax, ay - 10), QPointF(ax, ay + 10))


class StempelToolWidget(QWidget):
    """
    DE: GUI-Seite "Seitenzahlen und Stempel".
    EN: GUI page "Page numbers and stamps".
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        v = einstellungen.stempel_vorgaben()
        self._x = float(v.get("x", 0.5))
        self._y = float(v.get("y", 0.95))
        self._farbe = str(v.get("farbe", "#000000"))
        self._bis_vorbelegt = False

        hinweis = QLabel(self.tr(
            "Auf die Seite klicken (oder ziehen), um die Stelle des Aufdrucks festzulegen. "
            "Die Lage gilt für Seiten mit ungerader Nummer; mit „gerade Seiten gespiegelt“ "
            "steht der Aufdruck auf geraden Seiten an der gespiegelten Stelle (außen bleibt außen). "
            "Beim Speichern wird echter, durchsuchbarer Text geschrieben. "
            "Zoom: zwei Finger bzw. Befehl/Strg + Scrollen; verschieben: Scrollen oder "
            "mit der rechten Maustaste ziehen."))
        hinweis.setWordWrap(True)

        # DE: Zoomzeile. EN: Zoom row.
        zoom_zeile = QHBoxLayout()
        btn_aus = QPushButton("−")
        btn_aus.setFixedWidth(32)
        btn_aus.setToolTip(self.tr("Verkleinern"))
        btn_ein = QPushButton("+")
        btn_ein.setFixedWidth(32)
        btn_ein.setToolTip(self.tr("Vergrößern"))
        self._zoom_label = QLabel(self.tr("100 %"))
        self._zoom_label.setFixedWidth(56)
        self._zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_einpassen = QPushButton(self.tr("Einpassen"))
        zoom_zeile.addWidget(btn_aus)
        zoom_zeile.addWidget(self._zoom_label)
        zoom_zeile.addWidget(btn_ein)
        zoom_zeile.addWidget(btn_einpassen)
        zoom_zeile.addStretch(1)

        self._canvas = StempelCanvas()
        btn_aus.clicked.connect(lambda: self._canvas.zoom_schritt(1 / 1.4))
        btn_ein.clicked.connect(lambda: self._canvas.zoom_schritt(1.4))
        btn_einpassen.clicked.connect(self._canvas.einpassen)
        self._canvas.zoomGeaendert.connect(
            lambda z: self._zoom_label.setText(self.tr("{0} %").format(round(z * 100))))
        self._canvas.ankerGesetzt.connect(self._anker_gesetzt)

        # DE: Format/Text. EN: Format/text.
        self._format = QComboBox()
        for name in FORMATE:
            self._format.addItem(self.tr(name), _tr(FORMATE[name]))
        self._format.addItem(self.tr(_EIGENER_TEXT), None)
        self._vorlage = QLineEdit()
        platzhalter_hilfe = "\n".join(f"{k}  =  {self.tr(t)}" for k, t in PLATZHALTER.items())
        self._vorlage.setToolTip(self.tr("Platzhalter:") + "\n" + platzhalter_hilfe)
        hilfe = QLabel(self.tr("Platzhalter: {n} Nummer, {roem}/{ROEM} römisch, {gesamt} Seitenzahl gesamt"))
        hilfe.setWordWrap(True)
        hilfe.setToolTip(platzhalter_hilfe)

        self._schrift = QComboBox()
        for kuerzel, name in SCHRIFTEN.items():
            self._schrift.addItem(self.tr(name), kuerzel)
        self._groesse = QDoubleSpinBox()
        self._groesse.setRange(4.0, 200.0)
        self._groesse.setDecimals(1)
        self._groesse.setSuffix(" pt")
        self._btn_farbe = QPushButton()
        self._btn_farbe.setToolTip(self.tr("Farbe wählen"))
        self._btn_farbe.clicked.connect(self._farbe_waehlen)
        self._ausrichtung = QComboBox()
        for kennung, name in _AUSRICHTUNG_NAMEN.items():
            self._ausrichtung.addItem(self.tr(name), kennung)
        self._schnell = QComboBox()
        self._schnell.addItem(self.tr("Schnellposition …"), None)
        for eintrag in _SCHNELLPOSITIONEN:
            self._schnell.addItem(self.tr(eintrag[0]), eintrag)
        self._schnell.activated.connect(self._schnellposition)

        self._start = QSpinBox()
        self._start.setRange(0, 99999)
        self._bereich = QComboBox()
        for kennung in (_ALLE, _MARKIERTE, _VON_BIS):
            self._bereich.addItem(self.tr(kennung), kennung)
        self._von = QSpinBox()
        self._bis = QSpinBox()
        for feld in (self._von, self._bis):
            feld.setRange(1, 1)
        self._spiegeln = QCheckBox(self.tr("Gerade Seiten gespiegelt (Buch: außen bleibt außen)"))
        self._ersetzen = QCheckBox(self.tr("Vorhandene Aufdrucke ersetzen (sonst hinzufügen)"))

        btn_aufdrucken = QPushButton(self.tr("Aufdrucken"))
        btn_aufdrucken.setDefault(True)
        btn_aufdrucken.clicked.connect(self.aufdrucken)
        btn_entfernen = QPushButton(self.tr("Aufdrucke entfernen"))
        btn_entfernen.setToolTip(self.tr("Entfernt alle Aufdrucke auf den Seiten im gewählten Bereich."))
        btn_entfernen.clicked.connect(self.entfernen)

        raster = QGridLayout()
        raster.addWidget(QLabel(self.tr("Format:")), 0, 0)
        raster.addWidget(self._format, 0, 1)
        raster.addWidget(self._vorlage, 0, 2, 1, 2)
        raster.addWidget(hilfe, 1, 1, 1, 3)
        raster.addWidget(QLabel(self.tr("Schrift:")), 2, 0)
        raster.addWidget(self._schrift, 2, 1)
        raster.addWidget(self._groesse, 2, 2)
        raster.addWidget(self._btn_farbe, 2, 3)
        raster.addWidget(QLabel(self.tr("Lage:")), 3, 0)
        raster.addWidget(self._ausrichtung, 3, 1)
        raster.addWidget(self._schnell, 3, 2, 1, 2)
        raster.addWidget(QLabel(self.tr("Startnummer:")), 4, 0)
        raster.addWidget(self._start, 4, 1)
        raster.addWidget(QLabel(self.tr("Bereich:")), 5, 0)
        raster.addWidget(self._bereich, 5, 1)
        raster.addWidget(self._von, 5, 2)
        raster.addWidget(self._bis, 5, 3)
        raster.addWidget(self._spiegeln, 6, 0, 1, 4)
        raster.addWidget(self._ersetzen, 7, 0, 1, 4)
        raster.setColumnStretch(1, 1)
        raster.setColumnStretch(2, 1)

        knoepfe = QHBoxLayout()
        knoepfe.addWidget(btn_aufdrucken)
        knoepfe.addWidget(btn_entfernen)
        knoepfe.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addLayout(zoom_zeile)
        layout.addWidget(self._canvas, 1)
        layout.addLayout(raster)
        layout.addLayout(knoepfe)

        # DE: Gemerkte Vorgaben eintragen. EN: Fill in remembered settings.
        self._vorlage.setText(str(v.get("vorlage", "{n}")))
        self._format_passend_waehlen()
        self._combo_setzen(self._schrift, v.get("schrift", "helv"))
        self._combo_setzen(self._ausrichtung, v.get("ausrichtung", "mitte"))
        self._groesse.setValue(float(v.get("groesse", 10.0)))
        self._start.setValue(int(v.get("start", 1)))
        self._spiegeln.setChecked(bool(v.get("spiegeln", False)))
        self._ersetzen.setChecked(bool(v.get("ersetzen", True)))
        self._farbknopf_aktualisieren()
        self._bereich_umgeschaltet()

        # DE: Signale erst nach dem Befuellen verbinden.
        # EN: Connect signals only after filling in.
        self._format.activated.connect(self._format_gewaehlt)
        self._vorlage.textChanged.connect(lambda _t: self._format_passend_waehlen())
        for signal in (self._vorlage.textChanged, self._schrift.currentIndexChanged,
                       self._groesse.valueChanged, self._ausrichtung.currentIndexChanged,
                       self._start.valueChanged, self._von.valueChanged, self._bis.valueChanged,
                       self._spiegeln.toggled):
            signal.connect(lambda *_: self._vorschau_stempel())
        self._bereich.currentIndexChanged.connect(lambda *_: self._bereich_umgeschaltet())
        self._ersetzen.toggled.connect(lambda *_: self._seite_neu())
        self.liste.currentItemChanged.connect(lambda *_: self._seite_neu(zoom_behalten=False))
        self.liste.itemSelectionChanged.connect(self._vorschau_stempel)
        self.liste.seiteGeaendert.connect(self._seite_geaendert)
        self.liste.geaendert.connect(self._seite_neu)

    def showEvent(self, event) -> None:  # noqa: N802
        # DE: Beim Werkzeugwechsel nachziehen (Muster wie rotate_tool.py).
        # EN: Catch up on tool switch (same pattern as rotate_tool.py).
        super().showEvent(event)
        self._seite_neu()

    # -- Hilfen / helpers --------------------------------------------------------

    @staticmethod
    def _combo_setzen(combo: QComboBox, daten) -> None:
        index = combo.findData(daten)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _format_passend_waehlen(self) -> None:
        """DE: Formatliste auf den Eintrag stellen, der zur Vorlage passt,
            sonst "Eigener Text …".
        EN: Set the format list to the entry matching the template,
            otherwise "Custom text …"."""
        index = self._format.findData(self._vorlage.text())
        self._format.setCurrentIndex(index if index >= 0 else self._format.count() - 1)

    def _format_gewaehlt(self, index: int) -> None:
        vorlage = self._format.itemData(index)
        if vorlage is None:
            self._vorlage.setFocus()
            self._vorlage.selectAll()
            return
        self._vorlage.setText(vorlage)

    def _farbknopf_aktualisieren(self) -> None:
        self._btn_farbe.setText(self._farbe.upper())
        hell = QColor(self._farbe).lightness() > 128
        self._btn_farbe.setStyleSheet(
            f"background-color: {self._farbe}; color: {'#000000' if hell else '#ffffff'};")

    def _farbe_waehlen(self) -> None:
        farbe = QColorDialog.getColor(QColor(self._farbe), self, self.tr("Farbe des Aufdrucks"))
        if farbe.isValid():
            self._farbe = farbe.name()
            self._farbknopf_aktualisieren()
            self._vorschau_stempel()

    def _bereich_umgeschaltet(self) -> None:
        von_bis = self._bereich.currentData() == _VON_BIS
        self._von.setEnabled(von_bis)
        self._bis.setEnabled(von_bis)
        self._vorschau_stempel()

    def vorlage_stempel(self) -> Stempel:
        """DE: Aktuelle Einstellungen als Stempel (Lage fuer ungerade Nummern).
        EN: Current settings as a stamp (position for odd numbers)."""
        return Stempel(vorlage=self._vorlage.text(), nummer=self._start.value(), x=self._x, y=self._y,
                       ausrichtung=self._ausrichtung.currentData() or "mitte",
                       schrift=self._schrift.currentData() or "helv",
                       groesse=self._groesse.value(), farbe=self._farbe)

    def bereich_items(self) -> list[QListWidgetItem]:
        """DE: Listeneintraege des gewaehlten Bereichs in Listenreihenfolge.
        EN: List entries of the chosen range in list order."""
        modus = self._bereich.currentData()
        anzahl = self.liste.count()
        if modus == _MARKIERTE:
            return sorted(self.liste.selectedItems(), key=self.liste.row)
        if modus == _VON_BIS:
            von, bis = sorted((self._von.value(), self._bis.value()))
            return [self.liste.item(i) for i in range(von - 1, min(bis, anzahl))]
        return [self.liste.item(i) for i in range(anzahl)]

    def _aktueller_stempel(self) -> tuple[Stempel, bool]:
        """DE: Stempel, wie er auf der aktuellen Seite landen wuerde (Nummer +
            ggf. gespiegelt), und ob er gespiegelt ist. Liegt die Seite
            nicht im Bereich, wird die Startnummer gezeigt.
        EN: Stamp as it would land on the current page (number + possibly
            mirrored), and whether it is mirrored. If the page is not in
            the range, the start number is shown."""
        vorlage = self.vorlage_stempel()
        aktuell = self.liste.currentItem()
        items = self.bereich_items()
        position = next((i for i, it in enumerate(items) if it is aktuell), 0)
        stempel = vorlage.mit(nummer=vorlage.nummer + position)
        spiegeln = self._spiegeln.isChecked() and stempel.nummer % 2 == 0
        return (gespiegelt(stempel) if spiegeln else stempel), spiegeln

    # -- Vorschau / preview ----------------------------------------------------------

    def _seite_neu(self, *_args, zoom_behalten: bool = True) -> None:
        if not self.isVisible():
            return
        anzahl = max(1, self.liste.count())
        for feld in (self._von, self._bis):
            # DE: Obergrenze nie unter den eingestellten Wert senken --
            #     Rueckgaengig baut die Liste Eintrag fuer Eintrag neu auf,
            #     sonst wuerde von/bis dabei auf 1 zusammengeklemmt.
            #     bereich_items() begrenzt ohnehin auf die Seitenzahl.
            # EN: Never lower the maximum below the set value -- undo
            #     rebuilds the list entry by entry, otherwise from/to would
            #     get clamped down to 1 meanwhile. bereich_items() limits to
            #     the page count anyway.
            feld.blockSignals(True)
            feld.setMaximum(max(anzahl, feld.value()))
            feld.blockSignals(False)
        if not self._bis_vorbelegt and self.liste.count() > 0:
            # DE: "bis" beim ersten Dokument auf die letzte Seite stellen.
            # EN: Set "to" to the last page for the first document.
            self._bis.setValue(anzahl)
            self._bis_vorbelegt = True
        wp = self.liste.aktuelle_seite()
        if wp is None:
            self._canvas.seite_setzen(None, 842.0)
            self._canvas.stempel_setzen(None)
            return
        anzeige = wp
        if self._ersetzen.isChecked() and wp.stempel:
            # DE: Beim Ersetzen die alten Aufdrucke ausblenden (flache Kopie, Original bleibt).
            # EN: When replacing, hide the old imprints (shallow copy, original untouched).
            anzeige = copy.copy(wp)
            anzeige.stempel = []
        breite_pt, hoehe_pt = seitengroesse_pt(wp.source)
        if round(wp.rotation / 90) % 2:
            breite_pt, hoehe_pt = hoehe_pt, breite_pt
        self._canvas.seite_setzen(vorschau_pixmap(anzeige, _VORSCHAU_GROESSE), hoehe_pt,
                                  zoom_behalten=zoom_behalten)
        self._vorschau_stempel()

    def _seite_geaendert(self, item) -> None:
        if item is self.liste.currentItem():
            self._seite_neu()

    def _vorschau_stempel(self, *_args) -> None:
        if self.liste.currentItem() is None:
            self._canvas.stempel_setzen(None)
            return
        stempel, _ = self._aktueller_stempel()
        self._canvas.stempel_setzen(stempel, self.liste.count())

    def _anker_gesetzt(self, x: float, y: float) -> None:
        # DE: Auf einer gespiegelten (geraden) Seite zurueck in die Lage
        #     fuer ungerade Seiten umrechnen.
        # EN: On a mirrored (even) page convert back into the position for
        #     odd pages.
        _, spiegeln = self._aktueller_stempel()
        self._x = 1.0 - x if spiegeln else x
        self._y = y
        self._vorschau_stempel()

    def _schnellposition(self, index: int) -> None:
        eintrag = self._schnell.itemData(index)
        self._schnell.setCurrentIndex(0)
        if not eintrag:
            return
        _name, x, y, ausrichtung, spiegeln = eintrag
        self._x, self._y = x, y
        self._combo_setzen(self._ausrichtung, ausrichtung)
        if spiegeln is not None:
            self._spiegeln.setChecked(spiegeln)
        self._vorschau_stempel()

    def _vorgaben_speichern(self) -> None:
        st = self.vorlage_stempel()
        einstellungen.stempel_vorgaben_setzen({
            "vorlage": st.vorlage, "schrift": st.schrift, "groesse": st.groesse, "farbe": st.farbe,
            "ausrichtung": st.ausrichtung, "x": st.x, "y": st.y, "start": self._start.value(),
            "spiegeln": self._spiegeln.isChecked(), "ersetzen": self._ersetzen.isChecked(),
        })

    # -- Aktionen / actions ------------------------------------------------------------

    def aufdrucken(self) -> None:
        """DE: Aufdruck auf alle Seiten im Bereich setzen -- EIN Rueckgaengig-Schritt.
        EN: Put the imprint on all pages in the range -- ONE undo step."""
        vorlage = self.vorlage_stempel()
        if not stempel_text(vorlage.vorlage, vorlage.nummer, 1).strip():
            einblenden(self, self.tr("Kein Text"), self.tr("Bitte zuerst einen Text bzw. ein Format angeben."))
            return
        items = self.bereich_items()
        if not items:
            einblenden(self, self.tr("Keine Seiten"),
                                    self.tr("Im gewählten Bereich liegen keine Seiten."))
            return
        self._vorgaben_speichern()
        liste_stempel = stempel_fuer_bereich(vorlage, len(items), vorlage.nummer, 1, self._spiegeln.isChecked())
        ersetzen = self._ersetzen.isChecked()
        anzeige = Fortschrittsanzeige(self, self.tr("Aufdrucke werden gesetzt …"), len(items))
        try:
            with self.liste.stapelverarbeitung():
                for i, (item, stempel) in enumerate(zip(items, liste_stempel), start=1):
                    wp = item.data(Qt.ItemDataRole.UserRole)
                    wp.stempel = ([] if ersetzen else list(wp.stempel)) + [stempel]
                    self.liste.item_aktualisieren(item)
                    anzeige.callback(i, len(items))
        except Abgebrochen:
            pass
        finally:
            anzeige.schliessen()
        self._seite_neu()

    def entfernen(self) -> None:
        """DE: Alle Aufdrucke im Bereich entfernen -- EIN Rueckgaengig-Schritt.
        EN: Remove all imprints in the range -- ONE undo step."""
        items = [it for it in self.bereich_items() if it.data(Qt.ItemDataRole.UserRole).stempel]
        if not items:
            einblenden(self, self.tr("Keine Aufdrucke"),
                                    self.tr("Im gewählten Bereich gibt es keine Aufdrucke."))
            return
        with self.liste.stapelverarbeitung():
            for item in items:
                item.data(Qt.ItemDataRole.UserRole).stempel = []
                self.liste.item_aktualisieren(item)
        self._seite_neu()
