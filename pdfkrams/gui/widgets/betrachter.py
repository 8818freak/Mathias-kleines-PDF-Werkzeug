"""
DE: PDF-Betrachter -- zeigt die Seiten der gemeinsamen Seitenliste so, wie
    sie gespeichert wuerden (inkl. Drehung, Spiegelung, Schwaerzungen und
    eingezeichneter Schnittlinien), mit den ueblichen Grundfunktionen eines
    Betrachters: Blaettern (Knoepfe, Bild-auf/-ab, Pfeiltasten, Pos1/Ende,
    Scrollen ueber den Seitenrand hinaus), Seitenzahl-Sprung, Zoom
    (Prozent, ganze Seite, Seitenbreite, Befehl+Scrollen/Pinch),
    Lesezeichen-Leiste und Textsuche (bei PDF-Seiten mit Textebene).

    Gibt es zweimal: als erstes Werkzeug im Hauptfenster und als eigenes,
    nicht-modales Fenster (BetrachterFenster), das z. B. auf einem zweiten
    Monitor offen bleibt und jede Bearbeitung LIVE nachzeichnet, waehrend
    man im Hauptfenster mit anderen Werkzeugen arbeitet. Beide koppeln sich
    an die aktuelle Seite der Liste (abschaltbar).

EN: PDF viewer -- shows the pages of the shared page list the way they
    would be saved (incl. rotation, mirroring, redactions and drawn-in
    cut lines), with a viewer's usual basics: paging (buttons, Page
    Up/Down, arrow keys, Home/End, scrolling past the page edge), jump to
    page number, zoom (percent, whole page, page width, Cmd+scroll/
    pinch), bookmarks pane and text search (for PDF pages with a text
    layer).

    Exists twice: as the first tool in the main window and as a separate,
    non-modal window (BetrachterFenster) that can stay open e.g. on a
    second monitor and redraws every edit LIVE while working with other
    tools in the main window. Both follow the list's current page
    (can be switched off).
"""

from __future__ import annotations

from collections import OrderedDict

import pymupdf as fitz
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QApplication,
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPinchGesture,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core.document import WorkingPage, render_rgb, seitengroesse_pt
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.page_list import PageListWidget, vorschau_aus_basis
from pdfkrams.gui.widgets.zoom import ist_zoom_rad, mausrad_faktor
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

_ZOOM_STUFEN = (0.25, 0.33, 0.5, 0.67, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0)
_ZOOM_MIN, _ZOOM_MAX = 0.1, 8.0
# DE: 100 % = Originalgroesse am Bildschirm (1 pt = 1/72 Zoll bei 96 dpi
#     logischer Bildschirmaufloesung).
# EN: 100 % = actual size on screen (1 pt = 1/72 inch at 96 dpi logical
#     screen resolution).
_PT_ZU_PX = 96.0 / 72.0
_CACHE_GROESSE = 8
_GANZE_SEITE = "seite"
_SEITENBREITE = "breite"


class _Seitenbild(QWidget):
    """DE: Zeichnet das aktuelle Seitenbild plus Suchtreffer-Markierungen
        und Schnittlinien, zentriert.
    EN: Paints the current page image plus search-hit highlights and cut
        lines, centered."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.pixmap: QPixmap | None = None
        self.treffer: list[tuple[float, float, float, float]] = []
        self.schnitte_v: list[float] = []
        self.schnitte_h: list[float] = []
        self.logische_groesse = (0, 0)
        # DE: Markierter Bereich (Anteile 0..1 der angezeigten Seite) fuer
        #     "In Metadaten übernehmen als …" bzw. Kopieren.
        # EN: Selected area (fractions 0..1 of the displayed page) for
        #     "Take over into metadata as …" resp. copying.
        self.auswahl: tuple[float, float, float, float] | None = None
        self._zieh_start: QPointF | None = None
        self.kontextmenu = None  # DE: Rueckruf(pos_global) / EN: callback(global_pos)
        # DE: Doppelseitenansicht: keine Bereichsauswahl (Anteile beziehen
        #     sich auf EINE Seite). EN: two-page view: no area selection.
        self.doppel = False
        self.setAutoFillBackground(False)
        self.setCursor(Qt.CursorShape.IBeamCursor)

    def _seitenrechteck(self) -> QRectF:
        breite, hoehe = self.logische_groesse
        return QRectF(max(0, (self.width() - breite) / 2), max(0, (self.height() - hoehe) / 2), breite, hoehe)

    def _anteil(self, pos: QPointF) -> tuple[float, float]:
        r = self._seitenrechteck()
        if r.width() <= 0 or r.height() <= 0:
            return 0.0, 0.0
        return (min(1.0, max(0.0, (pos.x() - r.left()) / r.width())),
                min(1.0, max(0.0, (pos.y() - r.top()) / r.height())))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.pixmap is not None and not self.doppel:
            self._zieh_start = event.position()
            self.auswahl = None
            self.update()
        elif event.button() == Qt.MouseButton.RightButton and self.kontextmenu is not None:
            self.kontextmenu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._zieh_start is not None:
            ax, ay = self._anteil(self._zieh_start)
            bx, by = self._anteil(event.position())
            self.auswahl = (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._zieh_start = None
        if self.auswahl is not None:
            x0, y0, x1, y1 = self.auswahl
            if (x1 - x0) < 0.004 or (y1 - y0) < 0.003:
                self.auswahl = None
                self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#5a5a5a"))
        if self.pixmap is None:
            painter.setPen(QColor("#dddddd"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             self.tr("Keine Seite -- Dateien öffnen oder in die Liste ziehen."))
            return
        breite, hoehe = self.logische_groesse
        x = max(0, (self.width() - breite) / 2)
        y = max(0, (self.height() - hoehe) / 2)
        ziel = QRectF(x, y, breite, hoehe)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(ziel, self.pixmap, QRectF(self.pixmap.rect()))
        painter.setPen(QPen(QColor(0, 0, 0, 90), 1))
        painter.drawRect(ziel)
        stift = QPen(QColor(220, 40, 40), 2, Qt.PenStyle.DashLine)
        painter.setPen(stift)
        for v in self.schnitte_v:
            painter.drawLine(QPointF(x + v * breite, y), QPointF(x + v * breite, y + hoehe))
        for h in self.schnitte_h:
            painter.drawLine(QPointF(x, y + h * hoehe), QPointF(x + breite, y + h * hoehe))
        painter.setPen(Qt.PenStyle.NoPen)
        for x0, y0, x1, y1 in self.treffer:
            painter.fillRect(QRectF(x + x0 * breite, y + y0 * hoehe, (x1 - x0) * breite, (y1 - y0) * hoehe),
                             QColor(255, 220, 0, 110))
        if self.auswahl is not None:
            x0, y0, x1, y1 = self.auswahl
            rahmen = QRectF(x + x0 * breite, y + y0 * hoehe, (x1 - x0) * breite, (y1 - y0) * hoehe)
            painter.fillRect(rahmen, QColor(40, 120, 255, 60))
            painter.setPen(QPen(QColor(40, 120, 255), 1, Qt.PenStyle.DashLine))
            painter.drawRect(rahmen)


def _anteil_drehen(r: tuple[float, float, float, float], grad: int, spiegel_h: bool,
                   spiegel_v: bool) -> tuple[float, float, float, float]:
    """DE: Rechteck in Seitenanteilen erst spiegeln, dann um 0/90/180/270
        Grad im Uhrzeigersinn drehen (gleiche Reihenfolge wie
        core/rotate.py) -- fuer die Lage von Suchtreffern auf einer
        bearbeiteten Seite.
    EN: Mirror a rectangle given as page fractions, then rotate it by
        0/90/180/270 degrees clockwise (same order as core/rotate.py) --
        for the position of search hits on an edited page."""
    x0, y0, x1, y1 = r
    if spiegel_h:
        x0, x1 = 1 - x1, 1 - x0
    if spiegel_v:
        y0, y1 = 1 - y1, 1 - y0
    for _ in range((grad // 90) % 4):
        x0, y0, x1, y1 = 1 - y1, x0, 1 - y0, x1
    return x0, y0, x1, y1


class BetrachterAnsicht(QWidget):
    """
    DE: Der eigentliche Betrachter (Werkzeugleiste + Lesezeichen + Seite).
        `eigenes_fenster` blendet den Knopf "In eigenem Fenster" aus.
    EN: The actual viewer (toolbar + bookmarks + page). `eigenes_fenster`
        hides the "Separate window" button.
    """

    def __init__(self, liste: PageListWidget, eigenes_fenster: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._index = 0
        self._zoom = 1.0
        self._zoom_modus: str | None = _GANZE_SEITE
        self._cache: OrderedDict = OrderedDict()
        self._offene_pdfs: dict = {}
        self._suchbegriff = ""
        self._treffer_seite: int | None = None
        self._treffer: list = []
        # DE: Seitenanzeige: "" = Einzelseite, "ohne" = Doppelseiten ohne
        #     einzelne Startseite (1-2, 3-4 …), "deckblatt" = Startseite
        #     einzeln (1, 2-3, 4-5 …) -- wie Acrobats Seitenlayout
        #     TwoPageLeft/TwoPageRight. Vorgabe aus der "Ansicht beim
        #     Oeffnen" des Dokuments.
        # EN: Page display: "" = single page, "ohne" = two-up without a
        #     separate cover (1-2, 3-4 …), "deckblatt" = cover alone (1, 2-3,
        #     4-5 …) -- like Acrobat's TwoPageLeft/TwoPageRight. Default from
        #     the document's "initial view".
        self._doppel = ""
        self._layout_gesehen: tuple | None = None

        # -- Werkzeugleiste / toolbar
        self._btn_zurueck = QToolButton()
        self._btn_zurueck.setText("◀")
        self._btn_zurueck.setToolTip(self.tr("Vorherige Seite (Bild auf, ←)"))
        self._btn_zurueck.clicked.connect(lambda: self.blaettern(-1))
        self._btn_vor = QToolButton()
        self._btn_vor.setText("▶")
        self._btn_vor.setToolTip(self.tr("Nächste Seite (Bild ab, →)"))
        self._btn_vor.clicked.connect(lambda: self.blaettern(1))
        self._seitenfeld = QSpinBox()
        self._seitenfeld.setRange(1, 1)
        self._seitenfeld.setKeyboardTracking(False)
        self._seitenfeld.valueChanged.connect(lambda n: self.seite_zeigen(n - 1))
        self._seiten_gesamt = QLabel("/ 0")

        btn_aus = QToolButton()
        btn_aus.setText("−")
        btn_aus.setToolTip(self.tr("Verkleinern (Befehl -)"))
        btn_aus.clicked.connect(lambda: self._zoom_schritt(-1))
        btn_ein = QToolButton()
        btn_ein.setText("+")
        btn_ein.setToolTip(self.tr("Vergrößern (Befehl +)"))
        btn_ein.clicked.connect(lambda: self._zoom_schritt(1))
        self._zoomfeld = QComboBox()
        self._zoomfeld.setEditable(True)
        self._zoomfeld.setMinimumWidth(110)
        self._zoomfeld.addItem(self.tr("Ganze Seite"), _GANZE_SEITE)
        self._zoomfeld.addItem(self.tr("Seitenbreite"), _SEITENBREITE)
        for stufe in _ZOOM_STUFEN:
            self._zoomfeld.addItem(f"{round(stufe * 100)} %", stufe)
        self._zoomfeld.activated.connect(self._zoom_gewaehlt)
        self._zoomfeld.lineEdit().returnPressed.connect(self._zoom_eingegeben)

        self._layoutfeld = QComboBox()
        self._layoutfeld.addItem(self.tr("Einzelseite"), "")
        self._layoutfeld.addItem(self.tr("Doppelseiten"), "ohne")
        self._layoutfeld.addItem(self.tr("Doppelseiten, Deckblatt einzeln"), "deckblatt")
        self._layoutfeld.setToolTip(self.tr("Seitenanzeige: einzeln oder zwei Seiten nebeneinander, mit oder "
                                            "ohne einzelne Startseite. Vorgabe aus „Ansicht beim Öffnen“ "
                                            "(Dokumenteigenschaften)."))
        self._layoutfeld.activated.connect(lambda _i: self.doppelseiten_setzen(self._layoutfeld.currentData()))

        self._suchfeld = QLineEdit()
        self._suchfeld.setPlaceholderText(self.tr("Suchen …"))
        self._suchfeld.setClearButtonEnabled(True)
        self._suchfeld.returnPressed.connect(lambda: self._suchen(1))
        self._suchfeld.textChanged.connect(self._suche_zuruecksetzen)
        btn_suche_zurueck = QToolButton()
        btn_suche_zurueck.setText("‹")
        btn_suche_zurueck.setToolTip(self.tr("Vorheriger Treffer"))
        btn_suche_zurueck.clicked.connect(lambda: self._suchen(-1))
        btn_suche_vor = QToolButton()
        btn_suche_vor.setText("›")
        btn_suche_vor.setToolTip(self.tr("Nächster Treffer (Eingabetaste)"))
        btn_suche_vor.clicked.connect(lambda: self._suchen(1))

        self._lesezeichen_knopf = QToolButton()
        self._lesezeichen_knopf.setText(self.tr("Lesezeichen"))
        self._lesezeichen_knopf.setCheckable(True)
        self._lesezeichen_knopf.setChecked(True)

        self._koppeln = QCheckBox(self.tr("Mit Liste koppeln"))
        self._koppeln.setChecked(True)
        self._koppeln.setToolTip(self.tr("Zeigt immer die in der Seitenliste gewählte Seite; Blättern im "
                                         "Betrachter wählt umgekehrt die Seite in der Liste."))

        # DE: Zwei Zeilen: oben Blaettern/Zoom/Seitenanzeige, unten Suche und Schalter.
        #     In einer Zeile wurden bei schmalem Fenster (hohe Skalierung) „Mit Liste
        #     koppeln“ und „In eigenem Fenster“ rechts abgeschnitten.
        # EN: two rows: navigation/zoom/layout on top, search and switches below. In a
        #     single row the right-hand labels were cut off in narrow windows.
        leiste = QVBoxLayout()
        leiste.setContentsMargins(0, 0, 0, 0)
        leiste.setSpacing(4)
        zeile_oben = QHBoxLayout()
        for w in (self._btn_zurueck, self._btn_vor, self._seitenfeld, self._seiten_gesamt):
            zeile_oben.addWidget(w)
        zeile_oben.addSpacing(10)
        for w in (btn_aus, self._zoomfeld, btn_ein, self._layoutfeld):
            zeile_oben.addWidget(w)
        zeile_oben.addStretch(1)
        zeile_unten = QHBoxLayout()
        self._suchfeld.setMinimumWidth(120)
        zeile_unten.addWidget(self._suchfeld, 1)
        zeile_unten.addWidget(btn_suche_zurueck)
        zeile_unten.addWidget(btn_suche_vor)
        zeile_unten.addSpacing(10)
        # DE: Beschriftete Schalter nie unter ihre Textbreite stauchen.
        # EN: never squeeze labelled switches below their text width.
        schalter = [self._lesezeichen_knopf, self._koppeln]
        if not eigenes_fenster:
            btn_fenster = QPushButton(self.tr("In eigenem Fenster"))
            btn_fenster.setToolTip(self.tr("Öffnet den Betrachter als eigenes Fenster (z. B. für einen zweiten "
                                           "Monitor). Es bleibt offen und zeigt jede Bearbeitung sofort."))
            btn_fenster.clicked.connect(self._eigenes_fenster_oeffnen)
            schalter.append(btn_fenster)
        self._schalter = schalter
        for w in schalter:
            w.setSizePolicy(QSizePolicy.Policy.Minimum, w.sizePolicy().verticalPolicy())
            zeile_unten.addWidget(w)
        leiste.addLayout(zeile_oben)
        leiste.addLayout(zeile_unten)

        self._status = QLabel()
        self._status.setStyleSheet("color: gray;")

        # -- Lesezeichen / bookmarks
        self._lesezeichen = QTreeWidget()
        self._lesezeichen.setHeaderHidden(True)
        self._lesezeichen.itemActivated.connect(self._lesezeichen_gewaehlt)
        self._lesezeichen.itemClicked.connect(self._lesezeichen_gewaehlt)
        self._lesezeichen_knopf.toggled.connect(self._lesezeichen.setVisible)

        # -- Seite / page
        self._bild = _Seitenbild()
        self._scroll = QScrollArea()
        self._scroll.setWidget(self._bild)
        self._scroll.setWidgetResizable(False)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.viewport().installEventFilter(self)
        # DE: Kein grabGesture(Pinch): damit liefe die native Trackpad-Geste
        #     ueber Qts Gestenverwaltung, die sie ueber dem Seitenbild verschluckt.
        # EN: No grabGesture(Pinch): the native trackpad gesture would then go
        #     through Qt's gesture manager, which swallows it over the page image.
        # DE: Gesten landen beim Widget unter dem Finger (dem Seitenbild) --
        #     dort ebenfalls abfangen. Rechtsklick = Uebernahme-Menue.
        # EN: Gestures arrive at the widget under the finger (the page
        #     image) -- intercept there too. Right click = take-over menu.
        # DE: KEIN grabGesture auf dem Seitenbild: sonst findet Qts
        #     Gestenverwaltung neben der Seite (Viewport) kein Ziel mehr und
        #     verschluckt die Zoom-Geste. Native Gesten kommen auch ohne an.
        # EN: NO grabGesture on the page image: otherwise Qt's gesture
        #     manager finds no target next to the page (viewport) and
        #     swallows the zoom gesture. Native gestures arrive without it.
        self._bild.installEventFilter(self)
        self._bild.kontextmenu = self._auswahl_menue
        self._scroll.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._scroll.installEventFilter(self)

        splitter = QSplitter()
        splitter.addWidget(self._lesezeichen)
        splitter.addWidget(self._scroll)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([180, 800])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(leiste)
        layout.addWidget(splitter, 1)
        layout.addWidget(self._status)

        # DE: Im Hauptfenster kommen Zoom/Suchen/Ganze Seite seit 2.0 aus dem
        #     Ansicht-Menue (sichtbare Kuerzel, siehe main_window) -- eigene
        #     QShortcuts hier wuerden dort mehrdeutig und gar nicht mehr
        #     ausloesen. Nur das eigene Fenster (ohne Menue) bekommt sie.
        # EN: In the main window, zoom/find/fit page come from the View menu
        #     since 2.0 (visible shortcuts, see main_window) -- own QShortcuts
        #     here would be ambiguous there and not fire at all. Only the
        #     separate window (without a menu) gets them.
        if eigenes_fenster:
            for kuerzel, aktion in (
                (QKeySequence.StandardKey.ZoomIn, lambda: self.zoom_schritt(1)),
                (QKeySequence("Ctrl+="), lambda: self.zoom_schritt(1)),
                (QKeySequence.StandardKey.ZoomOut, lambda: self.zoom_schritt(-1)),
                (QKeySequence("Ctrl+0"), self.ganze_seite),
                (QKeySequence.StandardKey.Find, self.suchen_beginnen),
                (QKeySequence("Ctrl+G"), lambda: self.suchen(1)),
                (QKeySequence("Ctrl+Shift+G"), lambda: self.suchen(-1)),
            ):
                QShortcut(kuerzel, self, activated=aktion,
                          context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

        # -- Live-Aktualisierung / live updates (entprellt / debounced)
        self._neuzeichnen_timer = QTimer(self)
        self._neuzeichnen_timer.setSingleShot(True)
        self._neuzeichnen_timer.setInterval(60)
        self._neuzeichnen_timer.timeout.connect(self._aktualisieren)
        self.liste.geaendert.connect(self._liste_geaendert)
        self.liste.seiteGeaendert.connect(self._seite_geaendert)
        self.liste.currentRowChanged.connect(self._listenzeile_geaendert)
        einstellungen.schwaerzungsfarbeGeaendert.connect(lambda _f: self._spaeter_neu())

    # -- Steuerung / control -----------------------------------------------

    # -- Text uebernehmen / take over text ---------------------------------

    def _auswahl_menue(self, pos_global) -> None:
        """DE: Kontextmenue zum markierten Bereich: Text kopieren oder "In
            Metadaten übernehmen als …" (Archivfelder, Titel, Autor,
            Stichwoerter). Ohne Textebene wird der Bereich per Texterkennung
            des Betriebssystems gelesen.
        EN: Context menu for the selected area: copy text or "Take over into
            metadata as …" (archive fields, title, author, keywords). Without
            a text layer, the area is read by the operating system's text
            recognition."""
        from pdfkrams.gui.tools.metadaten_tool import UEBERNAHME_FELDER
        menue = QMenu(self)
        if self._bild.auswahl is None or self._wp() is None:
            hinweis = menue.addAction(self.tr("Erst Text mit gedrückter Maustaste markieren"))
            hinweis.setEnabled(False)
        else:
            kopieren = menue.addAction(self.tr("Text kopieren"), self._auswahl_kopieren)
            # DE: Kuerzel nur anzeigen (Befehl-C kopiert die Auswahl schon
            #     ueber Bearbeiten > Kopieren). EN: display only.
            kopieren.setShortcut(QKeySequence(QKeySequence.StandardKey.Copy))
            kopieren.setShortcutVisibleInContextMenu(True)
            unter = menue.addMenu(self.tr("In Metadaten übernehmen als"))
            for schluessel, bezeichnung in UEBERNAHME_FELDER:
                unter.addAction(self.tr(bezeichnung) + " …",
                                lambda k=schluessel, b=bezeichnung: self._auswahl_uebernehmen(k, b))
            menue.addSeparator()
            menue.addAction(self.tr("Markierung aufheben"), self._auswahl_aufheben)
        menue.exec(pos_global)

    def _auswahl_aufheben(self) -> None:
        self._bild.auswahl = None
        self._bild.update()

    def auswahl_text(self) -> tuple[str, str]:
        """DE: Text im markierten Bereich der aktuellen Seite: (text, quelle)
            mit quelle "textebene", "ocr" oder "" (nichts gefunden), bzw.
            ("", Hinweis) wenn keine Erkennung moeglich ist.
        EN: Text in the selected area of the current page: (text, source)
            with source "textebene", "ocr" or "" (nothing found), resp.
            ("", hint) if no recognition is possible."""
        wp = self._wp()
        if wp is None or self._bild.auswahl is None:
            return "", ""
        try:
            from pdfkrams.core.textebene import text_im_bereich
        except ImportError:
            return "", ""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return text_im_bereich(wp, self._bild.auswahl, einstellungen.ocr_sprachen()
                                   if hasattr(einstellungen, "ocr_sprachen") else None)
        except Exception as exc:  # noqa: BLE001 -- Hinweis statt Absturz / hint instead of crash
            return "", str(exc)
        finally:
            QApplication.restoreOverrideCursor()

    def _auswahl_kopieren(self) -> None:
        text, _quelle = self.auswahl_text()
        if text:
            QApplication.clipboard().setText(text)

    def _auswahl_uebernehmen(self, schluessel: str, bezeichnung: str) -> None:
        from pdfkrams.core import archivangaben
        from pdfkrams.gui.tools.metadaten_tool import metadatum_setzen
        text, quelle = self.auswahl_text()
        text = " ".join(text.split())
        if not text:
            einblenden(
                self, self.tr("Kein Text gefunden"),
                self.tr("Im markierten Bereich wurde kein Text gefunden.") + ("\n\n" + quelle if quelle else ""))
            return
        vorschlag = text
        if schluessel == "ausgabedatum":
            vorschlag = archivangaben.datum_deuten(text) or text
        elif schluessel == "sprachen":
            vorschlag = ", ".join(archivangaben.sprachen_erkennen([text])) or text
        herkunft = self.tr("aus der Textebene") if quelle == "textebene" else self.tr("per Texterkennung")
        wert, ok = QInputDialog.getText(
            self, self.tr("In Metadaten übernehmen"),
            self.tr("{0} ({1} gelesen, bitte prüfen und ggf. korrigieren):").format(self.tr(bezeichnung), herkunft),
            QLineEdit.EchoMode.Normal, vorschlag)
        if ok:
            metadatum_setzen(self.liste, schluessel, wert)
            self._status.setText(self.tr("{0} übernommen: {1}").format(self.tr(bezeichnung), wert.strip()))

    def doppelseiten_setzen(self, modus: str) -> None:
        """DE: Seitenanzeige umschalten ("", "ohne", "deckblatt").
        EN: Switch the page display ("", "ohne", "deckblatt")."""
        self._doppel = modus if modus in ("ohne", "deckblatt") else ""
        i = self._layoutfeld.findData(self._doppel)
        if i >= 0 and self._layoutfeld.currentIndex() != i:
            self._layoutfeld.setCurrentIndex(i)
        self._bild.auswahl = None
        self._aktualisieren()

    def paar(self, index: int) -> tuple[int, int | None]:
        """DE: (linke, rechte Seite) des Doppelseiten-Paares, in dem `index`
            liegt; rechts None, wenn die Seite allein steht.
        EN: (left, right page) of the two-up pair containing `index`; right
            is None if the page stands alone."""
        anzahl = self.liste.count()
        if not self._doppel or anzahl == 0:
            return index, None
        if self._doppel == "deckblatt":
            if index == 0:
                return 0, None
            links = index if index % 2 == 1 else index - 1
        else:
            links = index - index % 2
        rechts = links + 1 if links + 1 < anzahl else None
        return links, rechts

    def blaettern(self, richtung: int) -> None:
        """DE: Eine Seite bzw. (Doppelseiten) ein Paar weiter/zurueck.
        EN: One page resp. (two-up) one pair forward/back."""
        if not self._doppel:
            self.seite_zeigen(self._index + richtung)
            return
        links, rechts = self.paar(self._index)
        if richtung > 0:
            ziel = (rechts if rechts is not None else links) + 1
        else:
            ziel = self.paar(max(0, links - 1))[0] if links > 0 else 0
        if 0 <= ziel < self.liste.count():
            self.seite_zeigen(ziel)

    def _layout_aus_dokument(self) -> None:
        """DE: Seitenanzeige an die "Ansicht beim Oeffnen" des Dokuments
            anpassen, sobald sich diese (oder das Dokument) aendert.
        EN: Follow the document's "initial view" whenever it (or the
            document) changes."""
        eig = getattr(self.liste, "dokument_eigenschaften", None)
        if eig is None:
            return
        stand = (id(eig), eig.seitenlayout)
        if stand == self._layout_gesehen:
            return
        self._layout_gesehen = stand
        modus = {"TwoPageLeft": "ohne", "TwoColumnLeft": "ohne",
                 "TwoPageRight": "deckblatt", "TwoColumnRight": "deckblatt"}.get(eig.seitenlayout, "")
        self._doppel = modus
        i = self._layoutfeld.findData(modus)
        if i >= 0:
            self._layoutfeld.setCurrentIndex(i)

    def seite_zeigen(self, index: int) -> None:
        anzahl = self.liste.count()
        if anzahl == 0:
            self._index = 0
            self._aktualisieren()
            return
        index = max(0, min(anzahl - 1, index))
        geaendert = index != self._index
        self._index = index
        if geaendert:
            self._bild.auswahl = None
        if self._koppeln.isChecked() and self.liste.currentRow() != index:
            self.liste.setCurrentRow(index)
        self._aktualisieren()
        if geaendert:
            self._scroll.verticalScrollBar().setValue(0)

    def _listenzeile_geaendert(self, zeile: int) -> None:
        if self._koppeln.isChecked() and zeile >= 0 and zeile != self._index:
            self._index = zeile
            self._spaeter_neu()

    def _liste_geaendert(self) -> None:
        # DE: Quelldateien koennen nach dem Speichern andere Inhalte haben.
        # EN: Source files may have different content after saving.
        self._cache.clear()
        for doc in self._offene_pdfs.values():
            doc.close()
        self._offene_pdfs.clear()
        self._lesezeichen_aufbauen()
        self._spaeter_neu()

    def _seite_geaendert(self, item) -> None:
        if self.liste.row(item) == self._index:
            self._spaeter_neu()
        if self.isVisible():
            self._lesezeichen_aufbauen()

    def _spaeter_neu(self) -> None:
        if self.isVisible():
            self._neuzeichnen_timer.start()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._koppeln.isChecked() and self.liste.currentRow() >= 0:
            self._index = self.liste.currentRow()
        self._lesezeichen_aufbauen()
        self._aktualisieren()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._zoom_modus is not None:
            self._spaeter_neu()

    # -- Zoom ---------------------------------------------------------------

    def _zoom_setzen(self, zoom: float | None, modus: str | None = None) -> None:
        self._zoom_modus = modus
        if zoom is not None:
            self._zoom = max(_ZOOM_MIN, min(_ZOOM_MAX, zoom))
        self._aktualisieren()

    def _zoom_um_punkt(self, faktor: float, pos) -> None:
        """DE: Zoomen, so dass die Stelle unter `pos` (Viewport-Koordinaten,
            Finger- bzw. Mausposition) stehen bleibt -- fuer Zwei-Finger-Zoom
            und Befehl/Strg+Scrollen.
        EN: Zoom so the spot under `pos` (viewport coordinates, finger resp.
            mouse position) stays put -- for two-finger zoom and
            Cmd/Ctrl+scroll."""
        alt = self._zoom
        neu = max(_ZOOM_MIN, min(_ZOOM_MAX, alt * faktor))
        if abs(neu - alt) < 1e-6:
            return
        h, v = self._scroll.horizontalScrollBar(), self._scroll.verticalScrollBar()
        inhalt_x, inhalt_y = h.value() + pos.x(), v.value() + pos.y()
        self._zoom_setzen(neu)
        verhaeltnis = self._zoom / alt
        h.setValue(round(inhalt_x * verhaeltnis - pos.x()))
        v.setValue(round(inhalt_y * verhaeltnis - pos.y()))

    def _zoom_schritt(self, richtung: int) -> None:
        aktuell = self._zoom
        if richtung > 0:
            ziel = next((s for s in _ZOOM_STUFEN if s > aktuell + 1e-3), aktuell * 1.25)
        else:
            ziel = next((s for s in reversed(_ZOOM_STUFEN) if s < aktuell - 1e-3), aktuell / 1.25)
        self._zoom_setzen(ziel)

    # -- Oeffentlich fuer Menue-Befehle / public for menu commands -----------

    def zoom_schritt(self, richtung: int) -> None:
        """DE: Eine Zoomstufe groesser (1) bzw. kleiner (-1).
        EN: One zoom step larger (1) resp. smaller (-1)."""
        self._zoom_schritt(richtung)

    def ganze_seite(self) -> None:
        """DE: Zoom "Ganze Seite". / EN: Zoom "fit page"."""
        self._zoom_setzen(None, _GANZE_SEITE)

    def seitenbreite(self) -> None:
        """DE: Zoom "Seitenbreite". / EN: Zoom "fit width"."""
        self._zoom_setzen(None, _SEITENBREITE)

    def suchen_beginnen(self) -> None:
        """DE: Suchfeld fokussieren und markieren. / EN: Focus and select the search field."""
        self._suchfeld.setFocus()
        self._suchfeld.selectAll()

    def suchen(self, richtung: int) -> None:
        """DE: Naechster (1) bzw. voriger (-1) Treffer. / EN: Next (1) resp. previous (-1) hit."""
        self._suchen(richtung)

    def _zoom_gewaehlt(self, index: int) -> None:
        wert = self._zoomfeld.itemData(index)
        if wert in (_GANZE_SEITE, _SEITENBREITE):
            self._zoom_setzen(None, wert)
        elif wert is not None:
            self._zoom_setzen(float(wert))

    def _zoom_eingegeben(self) -> None:
        text = self._zoomfeld.currentText().replace("%", "").replace(",", ".").strip()
        try:
            self._zoom_setzen(float(text) / 100.0)
        except ValueError:
            self._zoomfeld_anzeigen()

    def _zoomfeld_anzeigen(self) -> None:
        self._zoomfeld.blockSignals(True)
        self._zoomfeld.setEditText(f"{round(self._zoom * 100)} %")
        self._zoomfeld.blockSignals(False)

    # -- Ereignisse / events -------------------------------------------------

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        typ = event.type()
        if typ == QEvent.Type.Wheel and obj is self._scroll.viewport():
            if ist_zoom_rad(event):
                self._zoom_um_punkt(mausrad_faktor(event), event.position())
                return True
            leiste = self._scroll.verticalScrollBar()
            delta = event.angleDelta().y()
            # DE: Ueber den Seitenrand hinaus scrollen blaettert weiter.
            # EN: Scrolling past the page edge turns the page.
            if delta < 0 and leiste.value() >= leiste.maximum() and self._index < self.liste.count() - 1:
                self.blaettern(1)
                return True
            if delta > 0 and leiste.value() <= leiste.minimum() and self._index > 0:
                self.blaettern(-1)
                leiste.setValue(leiste.maximum())
                return True
        if typ in (QEvent.Type.NativeGesture, QEvent.Type.Gesture) and obj is self._bild:
            # DE: Auf Viewport-Koordinaten umrechnen und wie dort behandeln.
            # EN: Convert to viewport coordinates and handle as there.
            vp = self._scroll.viewport()
            if typ == QEvent.Type.NativeGesture:
                pos = self._bild.mapTo(vp, event.position().toPoint())
                if event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                    self._zoom_um_punkt(1.0 + event.value(), QPointF(pos))
                    return True
                if event.gestureType() == Qt.NativeGestureType.SmartZoomNativeGesture:
                    self._zoom_setzen(None, _GANZE_SEITE)
                    return True
            else:
                geste = event.gesture(Qt.GestureType.PinchGesture)
                if geste is not None:
                    if geste.changeFlags() & QPinchGesture.ChangeFlag.ScaleFactorChanged:
                        self._zoom_um_punkt(geste.scaleFactor(), vp.mapFromGlobal(geste.centerPoint().toPoint()))
                    event.accept()
                    return True
        if typ == QEvent.Type.NativeGesture and obj is self._scroll.viewport():
            # DE: Zwei-Finger-Zoom um die Fingerposition; Doppeltipp mit zwei
            #     Fingern = ganze Seite.
            # EN: Two-finger zoom around the finger position; two-finger
            #     double tap = whole page.
            if event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                self._zoom_um_punkt(1.0 + event.value(), event.position())
                return True
            if event.gestureType() == Qt.NativeGestureType.SmartZoomNativeGesture:
                self._zoom_setzen(None, _GANZE_SEITE)
                return True
        if typ == QEvent.Type.Gesture and obj is self._scroll.viewport():
            geste = event.gesture(Qt.GestureType.PinchGesture)
            if geste is not None:
                if geste.changeFlags() & QPinchGesture.ChangeFlag.ScaleFactorChanged:
                    pos = self._scroll.viewport().mapFromGlobal(geste.centerPoint().toPoint())
                    self._zoom_um_punkt(geste.scaleFactor(), pos)
                event.accept()
                return True
        if typ == QEvent.Type.KeyPress and obj in (self._scroll, self._scroll.viewport()):
            taste = event.key()
            if taste in (Qt.Key.Key_PageDown, Qt.Key.Key_Right, Qt.Key.Key_Space):
                self.blaettern(1)
                return True
            if taste in (Qt.Key.Key_PageUp, Qt.Key.Key_Left):
                self.blaettern(-1)
                return True
            if taste == Qt.Key.Key_Home:
                self.seite_zeigen(0)
                return True
            if taste == Qt.Key.Key_End:
                self.seite_zeigen(self.liste.count() - 1)
                return True
        return super().eventFilter(obj, event)

    # -- Zeichnen / rendering ----------------------------------------------

    def _wp(self) -> WorkingPage | None:
        if 0 <= self._index < self.liste.count():
            return self.liste.item(self._index).data(Qt.ItemDataRole.UserRole)
        return None

    def _basisbild(self, wp: WorkingPage, max_dim: int) -> QPixmap:
        # DE: Auf 128er-Stufen runden, damit kleine Zoomaenderungen den
        #     Cache treffen.
        # EN: Round to steps of 128 so small zoom changes hit the cache.
        max_dim = max(256, min(9000, (max_dim + 127) // 128 * 128))
        schluessel = (wp.source, max_dim)
        if schluessel in self._cache:
            self._cache.move_to_end(schluessel)
            return self._cache[schluessel]
        rgb, breite, hoehe = render_rgb(wp.source, max_dim)
        pixmap = QPixmap.fromImage(QImage(rgb, breite, hoehe, breite * 3, QImage.Format.Format_RGB888).copy())
        self._cache[schluessel] = pixmap
        while len(self._cache) > _CACHE_GROESSE:
            self._cache.popitem(last=False)
        return pixmap

    def _aktualisieren(self) -> None:
        self._layout_aus_dokument()
        anzahl = self.liste.count()
        self._seitenfeld.blockSignals(True)
        self._seitenfeld.setRange(1, max(1, anzahl))
        self._seitenfeld.setValue(self._index + 1)
        self._seitenfeld.blockSignals(False)
        self._seiten_gesamt.setText(f"/ {anzahl}")
        links, rechts = self.paar(self._index)
        self._btn_zurueck.setEnabled(links > 0)
        self._btn_vor.setEnabled((rechts if rechts is not None else self._index) < anzahl - 1)
        self._bild.doppel = rechts is not None
        if rechts is not None:
            self._doppelt_zeichnen(links, rechts)
            return

        wp = self._wp()
        if wp is None:
            self._bild.pixmap = None
            self._bild.resize(self._scroll.viewport().size())
            self._bild.update()
            self._status.setText("")
            return
        try:
            breite_pt, hoehe_pt = seitengroesse_pt(wp.source)
        except Exception as exc:  # noqa: BLE001
            self._status.setText(str(exc))
            return
        # DE: Anzeigegroesse nach Drehung (Begrenzungsrahmen).
        # EN: Display size after rotation (bounding box).
        import math
        winkel = math.radians(wp.rotation)
        anz_b = abs(breite_pt * math.cos(winkel)) + abs(hoehe_pt * math.sin(winkel))
        anz_h = abs(breite_pt * math.sin(winkel)) + abs(hoehe_pt * math.cos(winkel))

        sicht = self._scroll.viewport().size()
        if self._zoom_modus == _GANZE_SEITE:
            self._zoom = max(_ZOOM_MIN, min((sicht.width() - 16) / (anz_b * _PT_ZU_PX),
                                            (sicht.height() - 16) / (anz_h * _PT_ZU_PX)))
        elif self._zoom_modus == _SEITENBREITE:
            self._zoom = max(_ZOOM_MIN, (sicht.width() - 24) / (anz_b * _PT_ZU_PX))
        self._zoomfeld_anzeigen()

        log_b = max(1, round(anz_b * _PT_ZU_PX * self._zoom))
        log_h = max(1, round(anz_h * _PT_ZU_PX * self._zoom))
        dpr = self.devicePixelRatioF()
        # DE: Basisbild ungedreht rendern -- laengste Kante in Geraetepixeln.
        # EN: Render the base image unrotated -- longest edge in device pixels.
        max_dim = round(max(breite_pt, hoehe_pt) * _PT_ZU_PX * self._zoom * dpr)
        basis = self._basisbild(wp, max_dim)
        self._bild.pixmap = vorschau_aus_basis(basis, wp)
        self._bild.logische_groesse = (log_b, log_h)
        self._bild.schnitte_v = list(wp.split.positionen_v) if wp.split else []
        self._bild.schnitte_h = list(wp.split.positionen_h) if wp.split else []
        self._bild.treffer = self._treffer if self._treffer_seite == self._index else []
        self._bild.resize(max(log_b + 16, sicht.width()), max(log_h + 16, sicht.height()))
        self._bild.update()

        teile = [wp.source.label]
        if wp.lesezeichen_titel:
            teile.append(self.tr("Lesezeichen: {0}").format(wp.lesezeichen_titel))
        if wp.schwaerzungen:
            teile.append(self.tr("{0} Schwärzung(en)").format(len(wp.schwaerzungen)))
        if wp.split:
            teile.append(self.tr("wird beim Speichern zerteilt (rote Linien)"))
        self._status.setText("  ·  ".join(teile))

    def _seitenmass(self, wp: WorkingPage) -> tuple[float, float, float, float]:
        """DE: (Breite, Hoehe ungedreht, Breite, Hoehe nach Drehung) in pt.
        EN: (width, height unrotated, width, height after rotation) in pt."""
        import math
        breite_pt, hoehe_pt = seitengroesse_pt(wp.source)
        winkel = math.radians(wp.rotation)
        return (breite_pt, hoehe_pt,
                abs(breite_pt * math.cos(winkel)) + abs(hoehe_pt * math.sin(winkel)),
                abs(breite_pt * math.sin(winkel)) + abs(hoehe_pt * math.cos(winkel)))

    def _doppelt_zeichnen(self, links: int, rechts: int) -> None:
        """DE: Zwei Seiten nebeneinander (gleiche Hoehe, kleiner Abstand)
            zu einem Bild zusammensetzen. Suchtreffer, Schnittlinien und
            Bereichsauswahl gibt es nur in der Einzelseitenansicht.
        EN: Compose two pages side by side (same height, small gap) into one
            image. Search hits, cut lines and area selection exist only in
            the single-page view."""
        seiten = [self.liste.item(i).data(Qt.ItemDataRole.UserRole) for i in (links, rechts)]
        try:
            masse = [self._seitenmass(wp) for wp in seiten]
        except Exception as exc:  # noqa: BLE001
            self._status.setText(str(exc))
            return
        hoehe_pt = max(m[3] for m in masse)
        breiten_pt = [m[2] * hoehe_pt / m[3] for m in masse]
        luecke_pt = 8.0
        gesamt_b = sum(breiten_pt) + luecke_pt
        sicht = self._scroll.viewport().size()
        if self._zoom_modus == _GANZE_SEITE:
            self._zoom = max(_ZOOM_MIN, min((sicht.width() - 16) / (gesamt_b * _PT_ZU_PX),
                                            (sicht.height() - 16) / (hoehe_pt * _PT_ZU_PX)))
        elif self._zoom_modus == _SEITENBREITE:
            self._zoom = max(_ZOOM_MIN, (sicht.width() - 24) / (gesamt_b * _PT_ZU_PX))
        self._zoomfeld_anzeigen()
        dpr = self.devicePixelRatioF()
        log_b = max(1, round(gesamt_b * _PT_ZU_PX * self._zoom))
        log_h = max(1, round(hoehe_pt * _PT_ZU_PX * self._zoom))
        bild = QPixmap(max(1, round(log_b * dpr)), max(1, round(log_h * dpr)))
        bild.fill(QColor("#5a5a5a"))
        maler = QPainter(bild)
        maler.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        x = 0.0
        for wp, m, b_pt in zip(seiten, masse, breiten_pt):
            skala = hoehe_pt / m[3]
            max_dim = round(max(m[0], m[1]) * skala * _PT_ZU_PX * self._zoom * dpr)
            vorschau = vorschau_aus_basis(self._basisbild(wp, max_dim), wp)
            ziel = QRectF(x * _PT_ZU_PX * self._zoom * dpr, 0, b_pt * _PT_ZU_PX * self._zoom * dpr, bild.height())
            maler.drawPixmap(ziel, vorschau, QRectF(vorschau.rect()))
            x += b_pt + luecke_pt
        maler.end()
        self._bild.pixmap = bild
        self._bild.logische_groesse = (log_b, log_h)
        self._bild.schnitte_v, self._bild.schnitte_h, self._bild.treffer = [], [], []
        self._bild.auswahl = None
        self._bild.resize(max(log_b + 16, sicht.width()), max(log_h + 16, sicht.height()))
        self._bild.update()
        self._status.setText(self.tr("Seiten {0} und {1}").format(links + 1, rechts + 1)
                             + "  ·  " + seiten[0].source.label)

    # -- Lesezeichen / bookmarks --------------------------------------------

    def _lesezeichen_aufbauen(self) -> None:
        self._lesezeichen.clear()
        eltern: dict[int, QTreeWidgetItem] = {}
        for zeile in range(self.liste.count()):
            wp = self.liste.item(zeile).data(Qt.ItemDataRole.UserRole)
            eintraege = ([(wp.lesezeichen_ebene, wp.lesezeichen_titel)] if wp.lesezeichen_titel else []) \
                + list(wp.weitere_lesezeichen)
            for ebene, titel in eintraege:
                knoten = QTreeWidgetItem([titel])
                knoten.setData(0, Qt.ItemDataRole.UserRole, zeile)
                vater = None
                for stufe in range(ebene - 1, 0, -1):
                    if stufe in eltern:
                        vater = eltern[stufe]
                        break
                if vater is None:
                    self._lesezeichen.addTopLevelItem(knoten)
                else:
                    vater.addChild(knoten)
                eltern[ebene] = knoten
                for tiefer in [e for e in eltern if e > ebene]:
                    del eltern[tiefer]
        self._lesezeichen.expandAll()
        if self._lesezeichen.topLevelItemCount() == 0:
            self._lesezeichen.addTopLevelItem(QTreeWidgetItem([self.tr("(keine Lesezeichen)")]))

    def _lesezeichen_gewaehlt(self, item: QTreeWidgetItem, _spalte: int = 0) -> None:
        zeile = item.data(0, Qt.ItemDataRole.UserRole)
        if zeile is not None:
            self.seite_zeigen(int(zeile))

    # -- Suche / search -------------------------------------------------------

    def _suche_zuruecksetzen(self, *_args) -> None:
        self._treffer = []
        self._treffer_seite = None
        self._bild.treffer = []
        self._bild.update()

    def _pdf(self, pfad):
        if pfad not in self._offene_pdfs:
            self._offene_pdfs[pfad] = fitz.open(pfad)
        return self._offene_pdfs[pfad]

    def _treffer_auf(self, wp: WorkingPage, begriff: str) -> list:
        if wp.source.kind != "pdf":
            return []
        try:
            seite = self._pdf(wp.source.path)[wp.source.index]
        except Exception:  # noqa: BLE001
            return []
        rechtecke = seite.search_for(begriff)
        if not rechtecke:
            return []
        b, h = seite.rect.width, seite.rect.height
        ergebnis = []
        grad = round(wp.rotation) % 360
        rechter_winkel = abs(wp.rotation - round(wp.rotation / 90) * 90) < 0.01
        for r in rechtecke:
            r = r * seite.rotation_matrix
            anteil = (r.x0 / b, r.y0 / h, r.x1 / b, r.y1 / h)
            if rechter_winkel:
                ergebnis.append(_anteil_drehen(anteil, grad, wp.spiegel_h, wp.spiegel_v))
        # DE: Bei freiem Winkel wird nur die Seite gefunden, ohne Markierung.
        # EN: With a free angle only the page is found, without highlight.
        return ergebnis or [(0, 0, 0, 0)]

    def _suchen(self, richtung: int) -> None:
        begriff = self._suchfeld.text().strip()
        anzahl = self.liste.count()
        if not begriff or anzahl == 0:
            return
        start = self._index if self._treffer_seite is None else self._index + richtung
        for schritt in range(anzahl):
            zeile = (start + schritt * richtung) % anzahl
            wp = self.liste.item(zeile).data(Qt.ItemDataRole.UserRole)
            treffer = self._treffer_auf(wp, begriff)
            if treffer:
                self._treffer = treffer
                self._treffer_seite = zeile
                self.seite_zeigen(zeile)
                self._aktualisieren()
                self._status.setText(self.tr("„{0}“ gefunden auf Seite {1} ({2} Treffer)").format(
                    begriff, zeile + 1, len(treffer)))
                return
        self._suche_zuruecksetzen()
        self._status.setText(self.tr("„{0}“ nicht gefunden (Suche nur in PDF-Seiten mit Textebene).").format(begriff))

    # -- Fenster / window ----------------------------------------------------

    def _eigenes_fenster_oeffnen(self) -> None:
        methode = getattr(self.window(), "betrachter_fenster_oeffnen", None)
        if callable(methode):
            methode()


class BetrachterToolWidget(BetrachterAnsicht):
    """DE: Betrachter als (erstes) Werkzeug im Hauptfenster.
    EN: Viewer as the (first) tool in the main window."""

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(liste, eigenes_fenster=False, parent=parent)


class BetrachterFenster(QWidget):
    """
    DE: Eigenes, nicht-modales Betrachterfenster -- bleibt offen (auch auf
        einem zweiten Monitor), merkt sich seine Position und zeichnet jede
        Aenderung an der Seitenliste live nach.
    EN: Separate, non-modal viewer window -- stays open (also on a second
        monitor), remembers its position and redraws every change to the
        page list live.
    """

    def __init__(self, liste: PageListWidget) -> None:
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle(self.tr("PDF-Betrachter"))
        self.ansicht = BetrachterAnsicht(liste, eigenes_fenster=True, parent=self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.ansicht)
        geometrie = einstellungen.betrachter_geometrie()
        if geometrie is None or not self.restoreGeometry(geometrie):
            self.resize(800, 1000)
        QShortcut(QKeySequence.StandardKey.Close, self, activated=self.close)

    def showEvent(self, event) -> None:  # noqa: N802
        """DE: Bei JEDEM Zeigen in den sichtbaren Bildschirmbereich einpassen (hohe Skalierung,
            auch nach Verschieben/Schliessen/Wiederoeffnen im selben Lauf).
        EN: on EVERY show, fit into the visible screen area (high scaling, also after
            moving/closing/reopening within the same run)."""
        super().showEvent(event)
        from pdfkrams.gui.fenster_einpassen import einpassen
        einpassen(self)

    def closeEvent(self, event) -> None:  # noqa: N802
        einstellungen.betrachter_geometrie_setzen(self.saveGeometry())
        super().closeEvent(event)

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self.isVisible():
            einstellungen.betrachter_geometrie_setzen(self.saveGeometry())
