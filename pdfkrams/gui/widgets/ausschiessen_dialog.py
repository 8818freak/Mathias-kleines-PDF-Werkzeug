"""
DE: Dialog "Teilstücke logischen Seiten zuordnen (Ausschießen)" fuer das
    Werkzeug "Seiten zerteilen". Fuer ausgeschossene Drucke (mehrere
    logische Seiten je Blatt in "falscher" Reihenfolge, z. B. Sattelheft
    oder Schneiden und Stapeln): in der Vorschau jedes Teilstueck anklicken
    und seine Seitenzahl fuer Blatt 1 (und ggf. Blatt 2) eintragen, als
    Vorlage speichern, Lesereihenfolge pruefen und dann alle bzw. die
    markierten Blaetter in einem Rutsch teilen und einsortieren (ein
    Rueckgaengig-Schritt). Die Rechnung steckt Qt-frei in
    core/ausschiessen.py.

EN: Dialog "Assign parts to logical pages (imposition)" for the "Split
    pages" tool. For imposed prints (several logical pages per sheet in the
    "wrong" order, e.g. saddle stitch or cut and stack): click each part in
    the preview and enter its page number for sheet 1 (and optionally sheet
    2), save as a template, check the reading order and then split and sort
    all resp. the selected sheets in one go (one undo step). The
    computation lives Qt-free in core/ausschiessen.py.
"""

from __future__ import annotations

import copy
import re

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import ausschiessen as aus
from pdfkrams.core.document import SplitSpec, WorkingPage
from pdfkrams.core.export_dateien import materialisiere_teilung
from pdfkrams.core.rotate import normalisiert
from pdfkrams.core.split import gleichmaessige_positionen
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.ausrichtung import ausrichtung_pruefen
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import PageListWidget, vorschau_pixmap
from pdfkrams.gui.widgets.zoom import ZOOM_MAX, ZOOM_MIN, ZoomGestenMixin, ist_zoom_rad, mausrad_faktor

_VORSCHAU_GROESSE = 1000
_MINIATUR_GROESSE = 360
# DE: Mehr Miniaturen als das werden in der Lesereihenfolge nicht gerendert
#     (Geschwindigkeit bei sehr langen Dokumenten) -- die Zeilen gibt es trotzdem.
# EN: More thumbnails than this are not rendered in the reading order
#     (speed for very long documents) -- the rows are still there.
_MAX_MINIATUREN = 400

_ALLE = "alle"
_MARKIERTE = "markierte"


def raster_positionen(wp: WorkingPage, zeilen: int, spalten: int) -> SplitSpec:
    """DE: Schnittlinien fuer eine Seite: die eigenen, falls die vorhandene
        Teilung genau zum Raster passt (z. B. per Maus verschoben oder
        ausgerichtet), sonst gleichmaessig verteilt.
    EN: Cut lines for one page: its own if the existing split matches the
        grid exactly (e.g. dragged or aligned), otherwise evenly spaced."""
    if (wp.split is not None and len(wp.split.positionen_v) == spalten - 1
            and len(wp.split.positionen_h) == zeilen - 1):
        return SplitSpec(positionen_v=list(wp.split.positionen_v), positionen_h=list(wp.split.positionen_h))
    return SplitSpec(positionen_v=gleichmaessige_positionen(spalten) if spalten > 1 else [],
                     positionen_h=gleichmaessige_positionen(zeilen) if zeilen > 1 else [])


class ZuordnungsLeinwand(ZoomGestenMixin, QWidget):
    """
    DE: Seitenvorschau mit Raster und der Seitenzahl je Teilstueck. Klick
        waehlt eine Zelle (`zelleGewaehlt(index in Leserichtung)`),
        Strg/Befehl+Scrollen bzw. Zwei-Finger-Zoom vergroessert, Scrollen
        bzw. Ziehen (vergroessert) verschiebt, Doppelklick passt ein.
    EN: Page preview with grid and the page number per part. A click
        selects a cell (`zelleGewaehlt(index in reading order)`),
        Ctrl/Cmd+scroll resp. two-finger zoom magnifies, scrolling resp.
        dragging (when zoomed) pans, double click fits.
    """

    zelleGewaehlt = Signal(int)
    zoomGeaendert = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(280, 280)
        self._pixmap: QPixmap | None = None
        self._pos_v: list[float] = []
        self._pos_h: list[float] = []
        self._beschriftungen: list[tuple[str, str]] = []  # (gross, klein)
        self._auswahl = -1
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self._druck: QPointF | None = None
        self._gezogen = False
        self.gesten_aktivieren()

    def setzen(self, pixmap: QPixmap | None, spec: SplitSpec, beschriftungen: list[tuple[str, str]],
               auswahl: int) -> None:
        """DE: Inhalt setzen (Zoom bleibt erhalten). EN: Set content (zoom is kept)."""
        self._pixmap = pixmap
        self._pos_v = list(spec.positionen_v)
        self._pos_h = list(spec.positionen_h)
        self._beschriftungen = beschriftungen
        self._auswahl = auswahl
        self.update()

    def einpassen(self) -> None:
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self.zoomGeaendert.emit(self._zoom)
        self.update()

    def zoom_schritt(self, faktor: float) -> None:
        self._zoom_setzen(self._zoom * faktor, QPointF(self.width() / 2, self.height() / 2))

    def _bild_rechteck(self) -> QRectF:
        if self._pixmap is None or self._pixmap.isNull():
            return QRectF()
        faktor = min(self.width() * 0.95 / self._pixmap.width(),
                     self.height() * 0.95 / self._pixmap.height()) * self._zoom
        b, h = self._pixmap.width() * faktor, self._pixmap.height() * faktor
        return QRectF((self.width() - b) / 2 + self._pan.x(), (self.height() - h) / 2 + self._pan.y(), b, h)

    def _zoom_setzen(self, neuer_zoom: float, anker: QPointF) -> None:
        neuer_zoom = max(ZOOM_MIN, min(ZOOM_MAX, neuer_zoom))
        vorher = self._bild_rechteck()
        if abs(neuer_zoom - self._zoom) < 1e-9 or vorher.isEmpty():
            self._zoom = neuer_zoom
            self.update()
            return
        rel_x = (anker.x() - vorher.left()) / vorher.width()
        rel_y = (anker.y() - vorher.top()) / vorher.height()
        self._zoom = neuer_zoom
        if self._zoom <= ZOOM_MIN + 1e-9:
            self._pan = QPointF(0, 0)
        else:
            nachher = self._bild_rechteck()
            self._pan += QPointF(anker.x() - (nachher.left() + rel_x * nachher.width()),
                                 anker.y() - (nachher.top() + rel_y * nachher.height()))
        self.zoomGeaendert.emit(self._zoom)
        self.update()

    def zellen_rechtecke(self) -> list[QRectF]:
        """DE: Bildschirm-Rechtecke der Zellen in Leserichtung.
        EN: Screen rectangles of the cells in reading order."""
        r = self._bild_rechteck()
        if r.isEmpty():
            return []
        xs = [0.0] + sorted(self._pos_v) + [1.0]
        ys = [0.0] + sorted(self._pos_h) + [1.0]
        return [QRectF(r.left() + x0 * r.width(), r.top() + y0 * r.height(),
                       (x1 - x0) * r.width(), (y1 - y0) * r.height())
                for y0, y1 in zip(ys, ys[1:]) for x0, x1 in zip(xs, xs[1:])]

    def wheelEvent(self, event) -> None:  # noqa: N802
        if ist_zoom_rad(event):
            self._zoom_setzen(self._zoom * mausrad_faktor(event), event.position())
        else:
            delta = event.pixelDelta() if not event.pixelDelta().isNull() else event.angleDelta() / 8
            self._pan += QPointF(delta.x(), delta.y())
            self.update()
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._druck = event.position()
            self._gezogen = False

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._druck is not None and self._zoom > ZOOM_MIN:
            versatz = event.position() - self._druck
            if self._gezogen or abs(versatz.x()) + abs(versatz.y()) > 4:
                self._gezogen = True
                self._pan += versatz
                self._druck = event.position()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._druck is not None and not self._gezogen:
            for i, rect in enumerate(self.zellen_rechtecke()):
                if rect.contains(event.position()):
                    self.zelleGewaehlt.emit(i)
                    break
        self._druck = None
        self._gezogen = False
        self.unsetCursor()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.einpassen()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#2b2b2b"))
        r = self._bild_rechteck()
        if r.isEmpty():
            return
        p.drawPixmap(r, self._pixmap, QRectF(self._pixmap.rect()))
        for i, zelle in enumerate(self.zellen_rechtecke()):
            gross, klein = self._beschriftungen[i] if i < len(self._beschriftungen) else ("", "")
            if gross == "":
                # DE: verworfenes Teilstueck: grau ueberdecken + Kreuz.
                # EN: discarded part: grey overlay + cross.
                p.fillRect(zelle, QColor(60, 60, 60, 150))
                p.setPen(QPen(QColor(220, 220, 220, 200), 2))
                p.drawLine(zelle.topLeft(), zelle.bottomRight())
                p.drawLine(zelle.topRight(), zelle.bottomLeft())
            if i == self._auswahl:
                p.fillRect(zelle, QColor(255, 210, 0, 60))
                p.setPen(QPen(QColor(255, 160, 0), 4))
                p.drawRect(zelle.adjusted(2, 2, -2, -2))
            groesse = max(10.0, min(zelle.width(), zelle.height()) * 0.22)
            kreis = QRectF(0, 0, groesse * 2.2, groesse * 1.6)
            kreis.moveCenter(zelle.center())
            if gross:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(QColor(20, 90, 200, 215)))
                p.drawRoundedRect(kreis, 8, 8)
                schrift = QFont(self.font())
                schrift.setPixelSize(int(groesse))
                schrift.setBold(True)
                p.setFont(schrift)
                p.setPen(QColor("white"))
                p.drawText(kreis, Qt.AlignmentFlag.AlignCenter, gross)
            if klein:
                schrift = QFont(self.font())
                schrift.setPixelSize(int(max(9, groesse * 0.45)))
                p.setFont(schrift)
                unter = QRectF(zelle.left(), kreis.bottom() + 2, zelle.width(), groesse)
                p.setPen(QColor(0, 0, 0, 200))
                p.drawText(unter.translated(1, 1), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, klein)
                p.setPen(QColor(255, 230, 120))
                p.drawText(unter, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, klein)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 210, 0, 230), 2))
        for x in self._pos_v:
            xx = r.left() + x * r.width()
            p.drawLine(QPointF(xx, r.top()), QPointF(xx, r.bottom()))
        for y in self._pos_h:
            yy = r.top() + y * r.height()
            p.drawLine(QPointF(r.left(), yy), QPointF(r.right(), yy))


class AusschiessenDialog(QDialog):
    """
    DE: Zuordnungs-Dialog. `raster` = (zeilen, spalten) als Startwert (vom
        Teilen-Werkzeug uebernommen), `nur_markierte` = Startwert fuer
        "Anwenden auf". Nach `accept()` ist die Liste bereits geaendert.
    EN: Assignment dialog. `raster` = (rows, columns) as the initial value
        (taken from the split tool), `nur_markierte` = initial value for
        "Apply to". After `accept()` the list has already been changed.
    """

    def __init__(self, liste: PageListWidget, raster: tuple[int, int] = (1, 2),
                 nur_markierte: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self.setWindowTitle(self.tr("Teilstücke logischen Seiten zuordnen (Ausschießen)"))
        self.resize(1250, 820)
        self._miniaturen: dict[int, QPixmap] = {}
        self._laedt = False
        # DE: Quelle der Wahrheit: Texte je [seitentyp][zeile][spalte] = [Blatt 1, Blatt 2].
        # EN: Source of truth: texts per [side_type][row][column] = [sheet 1, sheet 2].
        self._texte: list[list[list[list[str]]]] = []
        self._seitenmodus = aus.ALLE_GLEICH
        self._eigene: list[aus.Vorlage] = aus.vorlagen_aus_json(einstellungen.ausschiess_vorlagen())
        self._eingebaute = aus.eingebaute_vorlagen()
        self.ergebnis_anzahl = 0

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._aktualisieren)

        hinweis = QLabel(self.tr(
            "Für Drucke mit mehreren Seiten je Blatt in „falscher“ Reihenfolge (Sattelheft, "
            "Schneiden und Stapeln …). Teilstück in der Vorschau anklicken und rechts die "
            "Seitenzahl eintragen, die es auf dem ERSTEN Blatt hat -- und auf dem zweiten "
            "Blatt, damit die Schrittweite für alle weiteren Blätter feststeht (leer = Blätter "
            "folgen einfach aufeinander). Erlaubt sind auch B (Blattzahl) und N (Seitenzahl "
            "gesamt), z. B. „N“, „N-1“, „N/2+1“. Leer, 0 oder - = Teilstück verwerfen. Bei "
            "„Vorder-/Rückseite abwechselnd“ ist jeder zweite Listeneintrag eine Rückseite."))
        hinweis.setWordWrap(True)

        # -- Vorlagen-Zeile / template row --------------------------------
        self._vorlagen_feld = QComboBox()
        self._vorlagen_feld.setMinimumWidth(320)
        self._vorlagen_feld.activated.connect(self._vorlage_gewaehlt)
        btn_speichern = QPushButton(self.tr("Als Vorlage speichern …"))
        btn_speichern.clicked.connect(self._vorlage_speichern)
        self._btn_loeschen = QPushButton(self.tr("Vorlage löschen"))
        self._btn_loeschen.clicked.connect(self._vorlage_loeschen)
        zeile1 = QHBoxLayout()
        zeile1.addWidget(QLabel(self.tr("Vorlage:")))
        zeile1.addWidget(self._vorlagen_feld, 1)
        zeile1.addWidget(btn_speichern)
        zeile1.addWidget(self._btn_loeschen)

        # -- Raster / Modus / Bereich ------------------------------------
        self._spalten_feld = QSpinBox()
        self._spalten_feld.setRange(1, 20)
        self._spalten_feld.setPrefix(self.tr("Spalten: "))
        self._zeilen_feld = QSpinBox()
        self._zeilen_feld.setRange(1, 20)
        self._zeilen_feld.setPrefix(self.tr("Zeilen: "))
        self._modus_feld = QComboBox()
        self._modus_feld.addItem(self.tr("Alle Blätter gleich"), aus.ALLE_GLEICH)
        self._modus_feld.addItem(self.tr("Vorder-/Rückseite abwechselnd"), aus.VORDER_RUECK)
        self._bereich_feld = QComboBox()
        self._bereich_feld.addItem(self.tr("Alle Blätter der Liste"), _ALLE)
        self._bereich_feld.addItem(self.tr("Markierte Blätter"), _MARKIERTE)
        self._bereich_feld.setCurrentIndex(1 if nur_markierte else 0)
        # DE: Fuer Scanner, die Rueckseiten auf dem Kopf liefern (wendend,
        #     ueber die kurze Kante): Rueckseiten beim Teilen um 180 Grad
        #     drehen. Nur bei "Vorder-/Rueckseite abwechselnd", Vorgabe aus.
        # EN: For scanners that deliver back sides upside down (turning over
        #     the short edge): rotate back sides by 180 degrees when
        #     splitting. Only with "alternating front/back", default off.
        self._rueck_kopf = QCheckBox(self.tr("Rückseiten liegen auf dem Kopf"))
        self._rueck_kopf.setToolTip(self.tr("Dreht jede Rückseite beim Teilen um 180° (für Scanner, die "
                                            "das Blatt über die kurze Kante wenden). Einzelne verdrehte "
                                            "Blätter lieber mit den Drehknöpfen über der Vorschau "
                                            "richten."))
        self._rueck_kopf.setVisible(False)
        zeile2 = QHBoxLayout()
        zeile2.addWidget(self._spalten_feld)
        zeile2.addWidget(self._zeilen_feld)
        zeile2.addWidget(self._modus_feld)
        zeile2.addWidget(self._rueck_kopf)
        zeile2.addSpacing(16)
        zeile2.addWidget(QLabel(self.tr("Anwenden auf:")))
        zeile2.addWidget(self._bereich_feld)
        zeile2.addStretch(1)

        # -- links: Vorschau / left: preview -------------------------------
        self._seiten_tabs = QTabBar()
        self._seiten_tabs.addTab(self.tr("Vorderseite"))
        self._seiten_tabs.addTab(self.tr("Rückseite"))
        self._blatt_feld = QSpinBox()
        self._blatt_feld.setPrefix(self.tr("Blatt "))
        self._blatt_feld.setMinimum(1)
        self._blatt_feld.setToolTip(self.tr("Welches Blatt die Vorschau zeigt -- die Zahlen in "
                                            "den Feldern gelten für genau dieses Blatt."))
        self._leinwand = ZuordnungsLeinwand()
        self._leinwand.zelleGewaehlt.connect(self._zelle_angeklickt)
        self._zoom_label = QLabel("100 %")
        self._leinwand.zoomGeaendert.connect(lambda z: self._zoom_label.setText(f"{round(z * 100)} %"))
        btn_aus = QPushButton("−")
        btn_aus.setFixedWidth(32)
        btn_aus.clicked.connect(lambda: self._leinwand.zoom_schritt(1 / 1.4))
        btn_ein = QPushButton("+")
        btn_ein.setFixedWidth(32)
        btn_ein.clicked.connect(lambda: self._leinwand.zoom_schritt(1.4))
        btn_einpassen = QPushButton(self.tr("Einpassen"))
        btn_einpassen.clicked.connect(self._leinwand.einpassen)
        # DE: Einzelne Blaetter drehen (z. B. mittendrin anders herum
        #     eingelegt) und Ausrichtung aller Blaetter erkennen lassen.
        # EN: Rotate single sheets (e.g. fed the other way round midway)
        #     and have the orientation of all sheets detected.
        drehknoepfe = []
        for text, delta, tipp in (("⟲", -90, self.tr("Dieses Blatt 90° gegen den Uhrzeigersinn drehen")),
                                  ("180°", 180, self.tr("Dieses Blatt auf den Kopf stellen (180° drehen)")),
                                  ("⟳", 90, self.tr("Dieses Blatt 90° im Uhrzeigersinn drehen"))):
            knopf = QPushButton(text)
            knopf.setToolTip(tipp)
            knopf.setFixedWidth(44 if len(text) > 1 else 32)
            knopf.clicked.connect(lambda _c=False, d=delta: self.blatt_drehen(d))
            drehknoepfe.append(knopf)
        btn_ausrichtung = QPushButton(self.tr("Ausrichtung erkennen …"))
        btn_ausrichtung.setToolTip(self.tr("Prüft per Texterkennung, welche Blätter auf dem Kopf oder quer "
                                           "liegen (Blätter ohne Text nach den umliegenden), zeigt die "
                                           "Vorschläge und dreht erst nach Rückfrage."))
        btn_ausrichtung.clicked.connect(self.ausrichtung_erkennen)
        kopf = QHBoxLayout()
        kopf.addWidget(self._seiten_tabs)
        kopf.addWidget(self._blatt_feld)
        for knopf in drehknoepfe:
            kopf.addWidget(knopf)
        kopf.addWidget(btn_ausrichtung)
        kopf.addStretch(1)
        kopf.addWidget(btn_aus)
        kopf.addWidget(self._zoom_label)
        kopf.addWidget(btn_ein)
        kopf.addWidget(btn_einpassen)
        links = QWidget()
        links_l = QVBoxLayout(links)
        links_l.setContentsMargins(0, 0, 0, 0)
        links_l.addLayout(kopf)
        links_l.addWidget(self._leinwand, 1)
        self._quelle_label = QLabel()
        self._quelle_label.setWordWrap(True)
        links_l.addWidget(self._quelle_label)

        # -- Mitte: Tabellen / middle: tables -------------------------------
        self._tab1 = QTableWidget()
        self._tab2 = QTableWidget()
        for tab in (self._tab1, self._tab2):
            tab.itemChanged.connect(self._tabelle_geaendert)
            tab.horizontalHeader().setDefaultSectionSize(70)
        self._tab1.currentCellChanged.connect(lambda r, c, *_: self._auswahl_aus_tabelle(r, c))
        mitte = QWidget()
        mitte_l = QVBoxLayout(mitte)
        mitte_l.setContentsMargins(0, 0, 0, 0)
        self._tab1_label = QLabel()
        self._tab2_label = QLabel()
        mitte_l.addWidget(self._tab1_label)
        mitte_l.addWidget(self._tab1, 1)
        mitte_l.addWidget(self._tab2_label)
        mitte_l.addWidget(self._tab2, 1)

        # -- rechts: Lesereihenfolge / right: reading order -------------------
        self._reihenfolge_liste = QListWidget()
        self._reihenfolge_liste.setIconSize(QSize(72, 72))
        self._meldung = QLabel()
        self._meldung.setWordWrap(True)
        self._meldung.setTextFormat(Qt.TextFormat.PlainText)
        rechts = QWidget()
        rechts_l = QVBoxLayout(rechts)
        rechts_l.setContentsMargins(0, 0, 0, 0)
        rechts_l.addWidget(QLabel(self.tr("Vorschau der Lesereihenfolge:")))
        rechts_l.addWidget(self._reihenfolge_liste, 1)
        rechts_l.addWidget(self._meldung)

        teiler = QSplitter()
        teiler.addWidget(links)
        teiler.addWidget(mitte)
        teiler.addWidget(rechts)
        teiler.setSizes([560, 300, 340])

        self._btn_anwenden = QPushButton(self.tr("Teilen und in Lesereihenfolge einsortieren"))
        self._btn_anwenden.setDefault(True)
        self._btn_anwenden.clicked.connect(self.anwenden)
        btn_schliessen = QPushButton(self.tr("Schließen"))
        btn_schliessen.clicked.connect(self.reject)
        unten = QHBoxLayout()
        unten.addStretch(1)
        unten.addWidget(btn_schliessen)
        unten.addWidget(self._btn_anwenden)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addLayout(zeile1)
        layout.addLayout(zeile2)
        layout.addWidget(teiler, 1)
        layout.addLayout(unten)

        # DE: Startzustand: fortlaufende Nummerierung im uebernommenen Raster.
        # EN: Initial state: consecutive numbering in the taken-over grid.
        zeilen, spalten = raster
        self.vorlage_laden(aus.leere_vorlage(max(1, zeilen), max(1, spalten)))
        self._vorlagen_feld_fuellen()

        self._spalten_feld.valueChanged.connect(self._raster_geaendert)
        self._zeilen_feld.valueChanged.connect(self._raster_geaendert)
        self._modus_feld.currentIndexChanged.connect(self._modus_geaendert)
        self._bereich_feld.currentIndexChanged.connect(lambda *_: self._aktualisieren())
        self._seiten_tabs.currentChanged.connect(lambda *_: self._tabellen_fuellen())
        self._blatt_feld.valueChanged.connect(lambda *_: self._aktualisieren())
        self._rueck_kopf.toggled.connect(lambda *_: (self._miniaturen.clear(), self._aktualisieren()))
        self._aktualisieren()

    # -- Vorlagen ----------------------------------------------------------

    def _vorlagen_feld_fuellen(self, auswahl: str | None = None) -> None:
        self._vorlagen_feld.blockSignals(True)
        self._vorlagen_feld.clear()
        self._vorlagen_feld.addItem(self.tr("– Vorlage wählen –"), None)
        for i, v in enumerate(self._eingebaute):
            self._vorlagen_feld.addItem(self.tr(v.name), ("e", i))
        if self._eigene:
            self._vorlagen_feld.insertSeparator(self._vorlagen_feld.count())
        for v in self._eigene:
            self._vorlagen_feld.addItem(v.name, ("u", v.name))
            if v.name == auswahl:
                self._vorlagen_feld.setCurrentIndex(self._vorlagen_feld.count() - 1)
        self._vorlagen_feld.blockSignals(False)
        self._btn_loeschen.setEnabled(bool(self._eigene))

    def _vorlage_gewaehlt(self, index: int) -> None:
        daten = self._vorlagen_feld.itemData(index)
        if not daten:
            return
        art, schluessel = daten
        vorlage = self._eingebaute[schluessel] if art == "e" else next(
            (v for v in self._eigene if v.name == schluessel), None)
        if vorlage is not None:
            self.vorlage_laden(vorlage)

    def vorlage_laden(self, vorlage: aus.Vorlage) -> None:
        """DE: Vorlage in die Eingabefelder uebernehmen. EN: Load a template into the input fields."""
        self._laedt = True
        self._seitenmodus = vorlage.seitenmodus
        self._texte = []
        for matrix in vorlage.zuordnung:
            self._texte.append([[self._zelle_zu_texten(z) for z in zeile] for zeile in matrix])
        self._spalten_feld.setValue(vorlage.spalten)
        self._zeilen_feld.setValue(vorlage.zeilen)
        self._modus_feld.setCurrentIndex(self._modus_feld.findData(vorlage.seitenmodus))
        self._laedt = False
        self._tabellen_fuellen()

    @staticmethod
    def _zelle_zu_texten(z: aus.Zelle) -> list[str]:
        if z.verworfen:
            return ["", ""]
        if z.schritt is None:
            return [z.start, ""]
        s = z.start.strip()
        if s.isdigit():
            return [s, str(int(s) + z.schritt)]
        # DE: "B+1" mit Schritt 1 -> "B+2" statt "B+1+1".
        # EN: "B+1" with step 1 -> "B+2" instead of "B+1+1".
        m = re.match(r"^(.*?[BbNn)])\s*([+-])\s*(\d+)$", s)
        if m:
            konst = (int(m.group(3)) if m.group(2) == "+" else -int(m.group(3))) + z.schritt
            return [s, m.group(1) + (f"{konst:+d}" if konst else "")]
        return [s, f"{s}{z.schritt:+d}"]

    def aktuelle_vorlage(self) -> tuple[aus.Vorlage | None, list[str]]:
        """DE: Vorlage aus den Eingaben bauen; liefert (Vorlage oder None, Fehlermeldungen).
        EN: Build the template from the inputs; returns (template or None, error messages)."""
        fehler: list[str] = []
        zeilen, spalten = self._zeilen_feld.value(), self._spalten_feld.value()
        typen = 2 if self._seitenmodus == aus.VORDER_RUECK else 1
        # DE: Seiten je Blatt vorab (fuer N in der Schrittweitenrechnung).
        # EN: Pages per sheet beforehand (for N in the step computation).
        spb = sum(1 for t in range(typen) for zeile in self._texte[t] for b1, _b2 in zeile
                  if not aus.ist_verwerfen(b1))
        zuordnung = []
        for t in range(typen):
            matrix = []
            for r in range(zeilen):
                reihe = []
                for c in range(spalten):
                    b1, b2 = self._texte[t][r][c]
                    zelle = aus.Zelle()
                    if not aus.ist_verwerfen(b1):
                        try:
                            aus.ausdruck_pruefen(b1)
                            schritt = None
                            if b2.strip():
                                schritt = aus.schritt_aus_zwei_blaettern(b1, b2, max(spb, 1))
                            zelle = aus.Zelle(b1.strip(), schritt)
                        except aus.AusschiessFehler as exc:
                            fehler.append(self._zellname(t, r, c) + ": " + str(exc))
                    reihe.append(zelle)
                matrix.append(reihe)
            zuordnung.append(matrix)
        if fehler:
            return None, fehler
        return aus.Vorlage("", zeilen, spalten, self._seitenmodus, zuordnung), []

    def _zellname(self, t: int, r: int, c: int) -> str:
        seite = ""
        if self._seitenmodus == aus.VORDER_RUECK:
            seite = (self.tr("Vorderseite") if t == 0 else self.tr("Rückseite")) + ", "
        return seite + self.tr("Zeile {0}, Spalte {1}").format(r + 1, c + 1)

    def _vorlage_speichern(self) -> None:
        vorlage, fehler = self.aktuelle_vorlage()
        if vorlage is None:
            QMessageBox.warning(self, self.tr("Vorlage fehlerhaft"), "\n".join(fehler))
            return
        name, ok = QInputDialog.getText(self, self.tr("Als Vorlage speichern"), self.tr("Name der Vorlage:"))
        name = (name or "").strip()
        if not ok or not name:
            return
        if any(name in (v.name, self.tr(v.name)) for v in self._eingebaute):
            QMessageBox.warning(self, self.tr("Name vergeben"),
                                self.tr("So heißt schon eine mitgelieferte Vorgabe -- bitte einen anderen Namen wählen."))
            return
        if any(v.name == name for v in self._eigene):
            antwort = QMessageBox.question(
                self, self.tr("Vorlage ersetzen?"),
                self.tr("Es gibt schon eine Vorlage „{0}“. Ersetzen?").format(name),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if antwort != QMessageBox.StandardButton.Yes:
                return
            self._eigene = [v for v in self._eigene if v.name != name]
        vorlage.name = name
        self._eigene.append(vorlage)
        self._eigene.sort(key=lambda v: v.name.lower())
        einstellungen.ausschiess_vorlagen_setzen(aus.vorlagen_zu_json(self._eigene))
        self._vorlagen_feld_fuellen(auswahl=name)

    def _vorlage_loeschen(self) -> None:
        daten = self._vorlagen_feld.currentData()
        if not daten or daten[0] != "u":
            einblenden(self, self.tr("Vorlage löschen"),
                                    self.tr("Bitte oben eine eigene Vorlage auswählen -- mitgelieferte "
                                            "Vorgaben lassen sich nicht löschen."))
            return
        name = daten[1]
        antwort = QMessageBox.question(
            self, self.tr("Vorlage löschen"), self.tr("Vorlage „{0}“ wirklich löschen?").format(name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if antwort != QMessageBox.StandardButton.Yes:
            return
        self._eigene = [v for v in self._eigene if v.name != name]
        einstellungen.ausschiess_vorlagen_setzen(aus.vorlagen_zu_json(self._eigene))
        self._vorlagen_feld_fuellen()

    # -- Raster / Modus ----------------------------------------------------

    def _texte_anpassen(self) -> None:
        zeilen, spalten = self._zeilen_feld.value(), self._spalten_feld.value()
        typen = 2 if self._seitenmodus == aus.VORDER_RUECK else 1
        neu = []
        for t in range(typen):
            alt = self._texte[t] if t < len(self._texte) else []
            neu.append([[list(alt[r][c]) if r < len(alt) and c < len(alt[r]) else ["", ""]
                         for c in range(spalten)] for r in range(zeilen)])
        self._texte = neu

    def _raster_geaendert(self) -> None:
        if self._laedt:
            return
        self._texte_anpassen()
        self._tabellen_fuellen()

    def _modus_geaendert(self) -> None:
        if self._laedt:
            return
        self._seitenmodus = self._modus_feld.currentData()
        self._texte_anpassen()
        self._tabellen_fuellen()

    # -- Tabellen ----------------------------------------------------------

    def _seitentyp(self) -> int:
        return self._seiten_tabs.currentIndex() if self._seitenmodus == aus.VORDER_RUECK else 0

    def _tabellen_fuellen(self) -> None:
        self._texte_anpassen()
        vr = self._seitenmodus == aus.VORDER_RUECK
        self._seiten_tabs.setTabEnabled(1, vr)
        if not vr:
            self._seiten_tabs.setCurrentIndex(0)
        t = self._seitentyp()
        seite = (" – " + (self.tr("Vorderseite") if t == 0 else self.tr("Rückseite"))) if vr else ""
        self._tab1_label.setText(self.tr("Seitenzahlen auf Blatt 1") + seite)
        self._tab2_label.setText(self.tr("Seitenzahlen auf Blatt 2 (leer = automatisch)") + seite)
        zeilen, spalten = self._zeilen_feld.value(), self._spalten_feld.value()
        for spalte_text, tab in enumerate((self._tab1, self._tab2)):
            tab.blockSignals(True)
            tab.setRowCount(zeilen)
            tab.setColumnCount(spalten)
            for r in range(zeilen):
                for c in range(spalten):
                    item = QTableWidgetItem(self._texte[t][r][c][spalte_text])
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    tab.setItem(r, c, item)
            tab.blockSignals(False)
        self._timer.start()

    def _tabelle_geaendert(self, item: QTableWidgetItem) -> None:
        tab = item.tableWidget()
        welche = 0 if tab is self._tab1 else 1
        t = self._seitentyp()
        self._texte[t][item.row()][item.column()][welche] = item.text().strip()
        self._timer.start()

    def zelle_setzen(self, seitentyp: int, zeile: int, spalte: int, blatt1: str, blatt2: str = "") -> None:
        """DE: Eine Zelle programmatisch belegen (fuer Tests/Skripte).
        EN: Fill one cell programmatically (for tests/scripts)."""
        self._texte[seitentyp][zeile][spalte] = [blatt1, blatt2]
        if seitentyp == self._seitentyp():
            self._tabellen_fuellen()
        self._timer.start()

    def _zelle_angeklickt(self, index: int) -> None:
        spalten = self._spalten_feld.value()
        r, c = divmod(index, spalten)
        self._tab1.setCurrentCell(r, c)
        self._tab1.setFocus()
        self._tab1.editItem(self._tab1.item(r, c))

    def _auswahl_aus_tabelle(self, r: int, c: int) -> None:
        self._timer.start()

    # -- Ziel-Eintraege ----------------------------------------------------

    def ziel_elemente(self) -> list[QListWidgetItem]:
        """DE: Die zu verarbeitenden Listeneintraege in Listenreihenfolge.
        EN: The list entries to process, in list order."""
        if self._bereich_feld.currentData() == _MARKIERTE:
            return sorted(self.liste.selectedItems(), key=self.liste.row)
        return [self.liste.item(i) for i in range(self.liste.count())]

    def _rueckseiten_drehen(self) -> bool:
        return self._seitenmodus == aus.VORDER_RUECK and self._rueck_kopf.isChecked()

    def _wp_fuer(self, eintrag: int, item: QListWidgetItem) -> WorkingPage:
        """DE: Die Seite eines Eintrags so, wie sie geteilt wird -- bei
            "Rueckseiten liegen auf dem Kopf" Rueckseiten als um 180 Grad
            gedrehte Kopie (die Liste selbst bleibt unberuehrt).
        EN: An entry's page as it will be split -- with "back sides upside
            down", back sides as a copy rotated by 180 degrees (the list
            itself stays untouched)."""
        wp = item.data(Qt.ItemDataRole.UserRole)
        if self._rueckseiten_drehen() and eintrag % 2 == 1:
            wp = copy.copy(wp)
            wp.rotation = normalisiert(wp.rotation + 180)
        return wp

    def _aktuelles_element(self) -> QListWidgetItem | None:
        elemente = self.ziel_elemente()
        typen = 2 if self._seitenmodus == aus.VORDER_RUECK else 1
        eintrag = (self._blatt_feld.value() - 1) * typen + self._seitentyp()
        return elemente[eintrag] if 0 <= eintrag < len(elemente) else None

    def blatt_drehen(self, delta: int) -> None:
        """DE: Das in der Vorschau gezeigte Blatt in der Liste drehen
            (ein Rueckgaengig-Schritt). EN: Rotate the sheet shown in the
            preview in the list (one undo step)."""
        item = self._aktuelles_element()
        if item is None:
            return
        self.liste.vor_aenderung_sichern()
        wp = item.data(Qt.ItemDataRole.UserRole)
        wp.rotation = normalisiert(wp.rotation + delta)
        self.liste.item_aktualisieren(item)
        self._miniaturen.clear()
        self._aktualisieren()

    def ausrichtung_erkennen(self) -> None:
        """DE: Ausrichtung aller Blaetter im Bereich pruefen (Vorschlag mit
            Rueckfrage). EN: Check the orientation of all sheets in scope
            (suggestion with question)."""
        elemente = self.ziel_elemente()
        typen = 2 if self._seitenmodus == aus.VORDER_RUECK else 1
        position = {id(item): i for i, item in enumerate(elemente)}

        def beschriftung(item) -> str:
            i = position.get(id(item), 0)
            text = self.tr("Blatt {0}").format(i // typen + 1)
            if typen == 2:
                text += " " + (self.tr("Vorderseite") if i % 2 == 0 else self.tr("Rückseite"))
            return text

        if ausrichtung_pruefen(self, self.liste, elemente, beschriftung):
            self._miniaturen.clear()
            self._aktualisieren()

    def _miniatur(self, eintrag: int, wp: WorkingPage) -> QPixmap:
        if eintrag not in self._miniaturen:
            self._miniaturen[eintrag] = vorschau_pixmap(wp, _MINIATUR_GROESSE)
        return self._miniaturen[eintrag]

    # -- Vorschau ----------------------------------------------------------

    def _aktualisieren(self) -> None:
        elemente = self.ziel_elemente()
        vorlage, fehler = self.aktuelle_vorlage()
        typen = 2 if self._seitenmodus == aus.VORDER_RUECK else 1
        zeilen, spalten = self._zeilen_feld.value(), self._spalten_feld.value()
        anzahl_blaetter = max(1, -(-len(elemente) // typen))
        self._blatt_feld.blockSignals(True)
        self._blatt_feld.setMaximum(anzahl_blaetter)
        self._blatt_feld.setSuffix(self.tr(" von {0}").format(anzahl_blaetter))
        self._blatt_feld.blockSignals(False)

        # DE: Leinwand: gewaehltes Blatt + Seitentyp. EN: canvas: chosen sheet + side type.
        t = self._seitentyp()
        k = self._blatt_feld.value() - 1
        eintrag = k * typen + t
        beschriftungen: list[tuple[str, str]] = []
        b = aus.blattzahl(vorlage, len(elemente)) if vorlage is not None else 0
        for r in range(zeilen):
            for c in range(spalten):
                b1, _b2 = self._texte[t][r][c]
                if aus.ist_verwerfen(b1):
                    beschriftungen.append(("", ""))
                    continue
                gross, klein = "?", ""
                if vorlage is not None and b:
                    try:
                        zelle = vorlage.zuordnung[t][r][c]
                        wert = aus.nummer_fuer(vorlage, zelle, k, b)
                        gross = str(int(wert)) if wert.denominator == 1 else f"{float(wert):g}"
                        if k + 1 < b:
                            n2 = aus.nummer_fuer(vorlage, zelle, k + 1, b)
                            klein = self.tr("nächstes Blatt: {0}").format(
                                int(n2) if n2.denominator == 1 else f"{float(n2):g}")
                    except aus.AusschiessFehler:
                        gross = "?"
                beschriftungen.append((gross, klein))
        auswahl = self._tab1.currentRow() * spalten + self._tab1.currentColumn() if self._tab1.currentRow() >= 0 else -1
        self._rueck_kopf.setVisible(self._seitenmodus == aus.VORDER_RUECK)
        if 0 <= eintrag < len(elemente):
            wp = self._wp_fuer(eintrag, elemente[eintrag])
            self._leinwand.setzen(vorschau_pixmap(wp, _VORSCHAU_GROESSE), raster_positionen(wp, zeilen, spalten),
                                  beschriftungen, auswahl)
            eigene = (wp.split is not None and len(wp.split.positionen_v) == spalten - 1
                      and len(wp.split.positionen_h) == zeilen - 1)
            self._quelle_label.setText(
                self.tr("Listeneintrag {0}: {1}").format(self.liste.row(elemente[eintrag]) + 1, wp.source.path.name)
                + " – " + (self.tr("eigene Schnittlinien dieser Seite") if eigene
                           else self.tr("Schnittlinien gleichmäßig verteilt")))
        else:
            self._leinwand.setzen(None, SplitSpec(), [], -1)
            self._quelle_label.setText(self.tr("Keine Seite zum Anzeigen (Rückseite fehlt?)."))

        # DE: Lesereihenfolge. EN: reading order.
        self._reihenfolge_liste.clear()
        meldungen: list[str] = []
        ok = False
        if not elemente:
            meldungen.append(self.tr("Keine Blätter im gewählten Bereich."))
        elif vorlage is None:
            meldungen.extend(fehler)
        else:
            erg = aus.reihenfolge(vorlage, len(elemente))
            self._letzte_reihenfolge = erg
            ok = erg.ok
            meldungen.extend("⛔ " + f for f in erg.fehler)
            meldungen.extend("⚠ " + w for w in erg.warnungen)
            for i, teil in enumerate(erg.teile):
                bk, typ = aus.eintrag_zu_blatt(vorlage, teil.eintrag)
                seite = ""
                if typen == 2:
                    seite = " " + (self.tr("Vorderseite") if typ == 0 else self.tr("Rückseite"))
                text = self.tr("Seite {0}  ←  Blatt {1}{2}, Teil {3}").format(teil.nummer, bk + 1, seite, teil.zelle + 1)
                eintrag_item = QListWidgetItem(text)
                if teil.nummer in erg.doppelte:
                    eintrag_item.setForeground(QColor("#c0392b"))
                if i < _MAX_MINIATUREN:
                    wp = self._wp_fuer(teil.eintrag, elemente[teil.eintrag])
                    eintrag_item.setIcon(QIcon(self._teil_ausschnitt(teil.eintrag, wp, teil.zelle, zeilen, spalten)))
                self._reihenfolge_liste.addItem(eintrag_item)
            if erg.ok and not erg.warnungen:
                meldungen.append(self.tr("✓ {0} Seiten aus {1} Blattseiten, lückenlos.").format(
                    len(erg.teile), len(elemente)))
        self._meldung.setText("\n".join(meldungen))
        self._btn_anwenden.setEnabled(ok)

    def _teil_ausschnitt(self, eintrag: int, wp: WorkingPage, zelle: int, zeilen: int, spalten: int) -> QPixmap:
        """DE: Miniatur eines Teilstuecks aus der Seitenminiatur ausschneiden.
        EN: Cut a part's thumbnail out of the page thumbnail."""
        bild = self._miniatur(eintrag, wp)
        spec = raster_positionen(wp, zeilen, spalten)
        xs = [0.0] + sorted(spec.positionen_v) + [1.0]
        ys = [0.0] + sorted(spec.positionen_h) + [1.0]
        r, c = divmod(zelle, spalten)
        x0, x1 = round(xs[c] * bild.width()), round(xs[c + 1] * bild.width())
        y0, y1 = round(ys[r] * bild.height()), round(ys[r + 1] * bild.height())
        return bild.copy(x0, y0, max(1, x1 - x0), max(1, y1 - y0))

    # -- Anwenden ----------------------------------------------------------

    def anwenden(self) -> bool:
        """DE: Teilen + einsortieren. Alle Rueckfragen VOR der Fortschritts-
            anzeige (Lektion 1). Liefert True bei Erfolg.
        EN: Split + sort. All questions BEFORE the progress dialog
            (lesson 1). Returns True on success."""
        elemente = self.ziel_elemente()
        vorlage, fehler = self.aktuelle_vorlage()
        if not elemente:
            einblenden(self, self.tr("Keine Blätter"),
                                    self.tr("Im gewählten Bereich sind keine Blätter -- bitte Seiten "
                                            "markieren oder „Alle Blätter der Liste“ wählen."))
            return False
        if vorlage is None:
            QMessageBox.warning(self, self.tr("Zuordnung fehlerhaft"), "\n".join(fehler))
            return False
        erg = aus.reihenfolge(vorlage, len(elemente))
        if not erg.ok:
            QMessageBox.warning(self, self.tr("Zuordnung fehlerhaft"), "\n".join(erg.fehler))
            return False
        if erg.warnungen:
            antwort = QMessageBox.question(
                self, self.tr("Trotzdem anwenden?"),
                "\n".join(erg.warnungen) + "\n\n" + self.tr("Trotzdem teilen und einsortieren?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
            if antwort != QMessageBox.StandardButton.Yes:
                return False

        zeilen, spalten = vorlage.zeilen, vorlage.spalten
        benoetigt = {t.eintrag for t in erg.teile}
        quellen: dict[int, list] = {}
        anzeige = Fortschrittsanzeige(self, self.tr("Blätter werden geteilt …"), len(elemente))
        try:
            for i, item in enumerate(elemente):
                if i in benoetigt:
                    wp = copy.copy(self._wp_fuer(i, item))
                    wp.split = raster_positionen(wp, zeilen, spalten)
                    quellen[i] = materialisiere_teilung(wp)
                anzeige.callback(i + 1, len(elemente))
        except Abgebrochen:
            return False
        finally:
            anzeige.schliessen()
        neue = [quellen[t.eintrag][t.zelle] for t in erg.teile]
        # DE: mehrere_ersetzen() sichert selbst genau EINEN Rueckgaengig-Schritt.
        # EN: mehrere_ersetzen() itself saves exactly ONE undo step.
        self.liste.mehrere_ersetzen(elemente, neue)
        self.ergebnis_anzahl = len(neue)
        einblenden(
            self, self.tr("Fertig"),
            self.tr("{0} Blattseiten in {1} Seiten geteilt und in Lesereihenfolge einsortiert.").format(
                len(elemente), len(neue)))
        self.accept()
        return True
