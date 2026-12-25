"""
DE: Wiederverwendbare Miniaturansicht-Liste fuer Seiten. Zeigt eine Reihe
    von WorkingPage-Objekten als Vorschaubilder (unter Beruecksichtigung
    ihrer Drehung/Spiegelung), per Drag&Drop innerhalb der Liste neu
    anordbar. Wird von jedem Werkzeug verwendet, das mit einer geordneten
    Seitenliste arbeitet, damit dieses Verhalten nur einmal gebaut wird.

    Enthaelt auch die Rueckgaengig/Wiederholen-Verwaltung fuer die gesamte
    App: statt feingranularer Befehlsobjekte pro Werkzeug wird jeweils der
    komplette Listenzustand (Reihenfolge + eine Kopie jeder WorkingPage) vor
    einer Aenderung gesichert. Fuer eine Seitenliste dieser Groessenordnung
    ist das einfach und robust, ohne dass jedes Werkzeug eigene
    Undo-Befehle schreiben muss -- ein Werkzeug ruft lediglich
    `vor_aenderung_sichern()` auf, bevor es etwas veraendert.

EN: Reusable thumbnail list widget for pages. Displays a sequence of
    WorkingPage objects as preview images (respecting their rotation/mirror
    state), reorderable via drag&drop within the list. Used by every tool
    that works with an ordered page list, so this behaviour is built
    exactly once.

    Also holds the undo/redo management for the whole app: instead of
    fine-grained command objects per tool, the complete list state (order
    + a copy of every WorkingPage) is saved before a change. For a page
    list of this scale that's simple and robust, without every tool having
    to write its own undo commands -- a tool just calls
    `vor_aenderung_sichern()` before it changes anything.
"""

from __future__ import annotations

import copy
from contextlib import contextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QCoreApplication, QEvent, QItemSelectionModel, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QImage, QPainter, QPalette, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (
    QApplication, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolTip,
)

from pdfkrams.core.dokumenteigenschaften import Dokumenteigenschaften, DokumentInfo, info_felder
from pdfkrams.core.pdf_struktur import struktur_uebernehmen
from pdfkrams.core.document import PageSource, WorkingPage, render_rgb, seitengroesse_pt
from pdfkrams.core.metadaten import dateiname_vorschlagen, leere_rohdaten, pdf_felder
from pdfkrams.einstellungen import einstellungen

# DE: Kantenlaenge der Miniaturbilder in Pixeln.
# EN: Edge length of thumbnail images in pixels.
THUMB_GROESSE = 160

# DE: Wie viele Schritte Rueckgaengig/Wiederholen vorgehalten werden.
# EN: How many undo/redo steps are kept.
_VERLAUF_LIMIT = 50


# DE: Cache-Groesse grosszuegig gewaehlt -- bei Dokumenten mit einigen
#     hundert Seiten (real vorkommend, siehe z. B. das 912-seitige
#     Testdokument) reicht ein kleiner Cache nicht, um wenigstens alle
#     Miniaturen gleichzeitig warm zu halten.
# EN: Cache size chosen generously -- for documents with a few hundred
#     pages (a real occurrence, see e.g. the 912-page test document), a
#     small cache isn't enough to keep even just all thumbnails warm at
#     the same time.
_BASIS_PIXMAP_CACHE_GROESSE = 1500


@lru_cache(maxsize=_BASIS_PIXMAP_CACHE_GROESSE)
def basis_pixmap(source: PageSource, max_dim: int) -> QPixmap:
    """DE: Unveraendertes Vorschaubild einer Seite erzeugen -- gecacht, da
        das Rendern aus der Quelldatei (PDF-Rasterung bzw. Bild-Dekodierung)
        der eigentlich teure Teil ist, nicht die anschliessende Drehung/
        Schwaerzung (die aendert sich haeufiger und bleibt daher bewusst
        UNgecacht, siehe vorschau_pixmap). `source` ist unveraenderlich
        (frozen dataclass) und referenziert nie eine nachtraeglich
        veraenderte Datei -- bearbeitete Seiten bekommen beim
        Materialisieren immer eine neue Datei mit neuem Pfad (siehe
        core/export_dateien.py's bild_materialisieren), nie denselben Pfad
        erneut. Der Cache kann also fuer die gesamte Programmlaufzeit
        gueltig bleiben.
    EN: Build the unmodified preview image of a page -- cached, since
        rendering from the source file (PDF rasterization resp. image
        decoding) is the actually expensive part, not the subsequent
        rotation/redaction (which changes more often and is therefore
        deliberately left UNcached, see vorschau_pixmap). `source` is
        immutable (frozen dataclass) and never references a file that
        gets modified afterward -- edited pages always get a new file
        with a new path when materialized (see core/export_dateien.py's
        bild_materialisieren), never the same path again. So the cache
        can stay valid for the entire program's runtime."""
    rgb_bytes, breite, hoehe = render_rgb(source, max_dim)
    bild = QImage(rgb_bytes, breite, hoehe, breite * 3, QImage.Format.Format_RGB888)
    # DE: Kopie noetig, da rgb_bytes nach Funktionsende freigegeben wird.
    # EN: Copy needed because rgb_bytes goes out of scope after this call.
    return QPixmap.fromImage(bild.copy())


def vorschau_pixmap(wp: WorkingPage, max_dim: int) -> QPixmap:
    """
    DE: Vorschaubild einer Arbeitsseite inkl. Drehung/Spiegelung erzeugen --
        also so, wie die Seite nach diesen beiden Bearbeitungen aussehen
        wird. Wird sowohl fuer die Listen-Miniaturen als auch fuer die
        grosse Vorschau anderer Werkzeuge (z. B. Seiten teilen) verwendet.

    EN: Build the preview image of a working page including rotation/mirror
        -- i.e. how the page will look after those two edits. Used both for
        the list thumbnails and for the large preview of other tools (e.g.
        Split Pages).
    """
    return vorschau_aus_basis(basis_pixmap(wp.source, max_dim), wp)


def vorschau_aus_basis(pixmap: QPixmap, wp: WorkingPage) -> QPixmap:
    """DE: Drehung/Spiegelung/Schwaerzungen von `wp` auf ein bereits
        gerendertes Basisbild anwenden -- getrennt von vorschau_pixmap(),
        damit der PDF-Betrachter in eigener (hoeherer) Aufloesung und mit
        eigenem kleinen Cache rendern kann, ohne den grossen Miniatur-
        Cache mit riesigen Bildern zu fuellen.
    EN: Apply `wp`'s rotation/mirroring/redactions onto an already
        rendered base image -- separate from vorschau_pixmap() so the PDF
        viewer can render at its own (higher) resolution with its own
        small cache, without filling the big thumbnail cache with huge
        images."""
    if wp.rotation == 0.0 and not wp.spiegel_h and not wp.spiegel_v:
        # DE: Auch ungedrehte Seiten brauchen die Schwaerzungen in der
        #     Vorschau -- frueher kehrte dieser Zweig vorher zurueck, so
        #     dass Miniaturen und Betrachter bei ungedrehten Seiten (der
        #     Normalfall!) gar keine Schwaerzung zeigten und es aussah,
        #     als funktioniere das Schwaerzen nicht.
        # EN: Unrotated pages need the redactions in the preview too --
        #     this branch used to return early, so thumbnails and the
        #     viewer showed no redaction at all for unrotated pages (the
        #     normal case!), making it look as if redaction didn't work.
        return _stempel_zeichnen(_schwaerzungen_zeichnen(pixmap, wp.schwaerzungen), wp)
    transform = QTransform()
    # DE: Reihenfolge passt zu core.rotate.bild_transformieren: erst spiegeln, dann drehen.
    # EN: Order matches core.rotate.bild_transformieren: mirror first, then rotate.
    if wp.spiegel_h:
        transform.scale(-1, 1)
    if wp.spiegel_v:
        transform.scale(1, -1)
    if wp.rotation:
        transform.rotate(wp.rotation)
    pixmap = pixmap.transformed(transform, Qt.TransformationMode.SmoothTransformation)
    return _stempel_zeichnen(_schwaerzungen_zeichnen(pixmap, wp.schwaerzungen), wp)


_QT_SCHRIFT = {"helv": ("Helvetica", False), "hebo": ("Helvetica", True), "tiro": ("Times", False),
               "tibo": ("Times", True), "cour": ("Courier", False), "cobo": ("Courier", True)}


def _stempel_zeichnen(pixmap: QPixmap, wp: WorkingPage) -> QPixmap:
    """DE: Aufdrucke (Seitenzahl/Stempel) ungefaehr so in die Vorschau
        zeichnen, wie sie beim Export als Vektortext erscheinen (siehe
        core/stempel.py) -- Groesse relativ zur Seitenhoehe in Punkt.
    EN: Draw imprints (page number/stamp) into the preview roughly as they
        will appear as vector text on export (see core/stempel.py) -- size
        relative to the page height in points."""
    if not wp.stempel:
        return pixmap
    from pdfkrams.core.stempel import stempel_text
    breite_pt, hoehe_pt = seitengroesse_pt(wp.source)
    if round(wp.rotation / 90) % 2:
        breite_pt, hoehe_pt = hoehe_pt, breite_pt
    ergebnis = QPixmap(pixmap)
    painter = QPainter(ergebnis)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    skala = ergebnis.height() / max(1.0, hoehe_pt)
    for st in wp.stempel:
        text = stempel_text(st.vorlage, st.nummer, 0).replace("  ", " ")
        familie, fett = _QT_SCHRIFT.get(st.schrift, ("Helvetica", False))
        schrift = QFont(familie)
        schrift.setBold(fett)
        schrift.setPixelSize(max(1, round(st.groesse * skala)))
        painter.setFont(schrift)
        painter.setPen(QColor(st.farbe))
        breite = painter.fontMetrics().horizontalAdvance(text)
        x = st.x * ergebnis.width()
        if st.ausrichtung == "mitte":
            x -= breite / 2
        elif st.ausrichtung == "rechts":
            x -= breite
        y = st.y * ergebnis.height() + st.groesse * skala * 0.35
        painter.drawText(QPointF(x, y), text)
    painter.end()
    return ergebnis


def _schwaerzungen_zeichnen(pixmap: QPixmap, schwaerzungen: list[tuple[float, float, float, float]]) -> QPixmap:
    """DE: Schwaerzungs-Rechtecke deckend schwarz auf eine Kopie von
        `pixmap` zeichnen -- damit Miniaturen UND die Vorschau anderer
        Werkzeuge immer zeigen, was beim Export tatsaechlich unkenntlich
        gemacht wird (siehe core/schwaerzung.py fuer die eigentliche,
        dauerhafte Anwendung beim Export).
    EN: Draw redaction rectangles fully opaque black onto a copy of
        `pixmap` -- so thumbnails AND other tools' previews always show
        what actually gets redacted on export (see core/schwaerzung.py
        for the actual, permanent application on export)."""
    if not schwaerzungen:
        return pixmap
    ergebnis = QPixmap(pixmap)
    painter = QPainter(ergebnis)
    breite, hoehe = ergebnis.width(), ergebnis.height()
    farbe = QColor(einstellungen.schwaerzungsfarbe())
    for x0, y0, x1, y1 in schwaerzungen:
        painter.fillRect(QRectF(x0 * breite, y0 * hoehe, (x1 - x0) * breite, (y1 - y0) * hoehe), farbe)
    painter.end()
    return ergebnis


def _thumbnail(wp: WorkingPage) -> QPixmap:
    return vorschau_pixmap(wp, THUMB_GROESSE)


def _text(wp: WorkingPage) -> str:
    """DE: Anzeigetext mit Hinweis auf Drehung/Spiegelung/Teilung, falls vorhanden.
    EN: Display text noting rotation/mirror/split, if any."""
    # DE: pyside6-lupdate extrahiert hier NICHTS automatisch -- der String
    #     im translate()-Aufruf innerhalb der Lambda ist die Variable
    #     "text", kein literales Argument. Uebersetzungen fuer die unten
    #     per t(...) verwendeten Textfragmente muessen von Hand in die
    #     .ts-Datei eingetragen werden (Kontext "PageListWidget").
    # EN: pyside6-lupdate extracts NOTHING here automatically -- the
    #     string in the translate() call inside the lambda is the
    #     variable "text", not a literal argument. Translations for the
    #     text fragments used via t(...) below must be added to the .ts
    #     file by hand (context "PageListWidget").
    t = lambda text: QCoreApplication.translate("PageListWidget", text)  # noqa: E731
    zusatz = []
    if wp.rotation:
        zusatz.append(f"{wp.rotation:+.1f}°")
    if wp.spiegel_h:
        zusatz.append(t("horiz. gespiegelt"))
    if wp.spiegel_v:
        zusatz.append(t("vert. gespiegelt"))
    if wp.split:
        spalten = len(wp.split.positionen_v) + 1
        zeilen = len(wp.split.positionen_h) + 1
        if zeilen == 1:
            zusatz.append(t("{0} Teile (senkrecht)").format(spalten))
        elif spalten == 1:
            zusatz.append(t("{0} Teile (waagerecht)").format(zeilen))
        else:
            zusatz.append(t("{0}×{1} Raster").format(zeilen, spalten))
    if wp.ziel_nummer is not None:
        zusatz.append(t("→ Ziel {0}").format(wp.ziel_nummer))
    if wp.schwaerzungen:
        zusatz.append(
            t("1 Schwärzung") if len(wp.schwaerzungen) == 1
            else t("{0} Schwärzungen").format(len(wp.schwaerzungen))
        )
    if not zusatz:
        return wp.source.label
    return f"{wp.source.label} ({', '.join(zusatz)})"


# DE: Farben der Markierung "aktuelle Seite" (Orange, kraeftig; Hinter-
#     grund halbtransparent, damit es hell und dunkel funktioniert).
# EN: Colours of the "current page" marker (strong orange; background
#     semi-transparent so it works in light and dark mode).
_AKTUELL_FARBE = QColor(255, 140, 0)
_AKTUELL_HINTERGRUND = QColor(255, 140, 0, 55)


class _GestapelteDarstellung(QStyledItemDelegate):
    """
    DE: Zeichnet Miniatur und Beschriftungstext UNTEREINANDER (Text unter
        dem Bild), statt wie es Qts ListMode-Standarddarstellung sonst tut
        -- Text rechts neben dem Icon. ListMode wird fuer die Liste
        gebraucht, damit Drag&Drop zum Neuordnen funktioniert (siehe
        PageListWidget.__init__): IconMode+Movement.Static war auf dieser
        Qt/PySide6/macOS-Kombination nachweislich kaputt fuer internes
        Drag&Drop. Damit die Beschriftung trotzdem wie gewohnt UNTER der
        Miniatur erscheint (wie vor diesem Drag&Drop-Fix), zeichnet dieses
        Delegate Icon und Text selbst, gestapelt, statt Qts eingebautes
        Nebeneinander-Layout von ListMode zu verwenden.

    EN: Draws thumbnail and caption text STACKED (text below the image),
        instead of Qt's ListMode default -- text to the right of the icon.
        ListMode is needed for the list so drag&drop reordering works (see
        PageListWidget.__init__): IconMode+Movement.Static was demonstrably
        broken for internal drag&drop on this Qt/PySide6/macOS combination.
        So the caption still appears UNDERNEATH the thumbnail as before
        (pre drag&drop fix), this delegate draws icon and text itself,
        stacked, instead of using ListMode's built-in side-by-side layout.
    """

    # DE: Abstand zwischen Miniatur und Text sowie Rand um die Zelle, in Pixeln.
    # EN: Gap between thumbnail and text, and margin around the cell, in pixels.
    _ABSTAND = 4
    # DE: Auch der Abstand ZWISCHEN Kacheln, nicht nur der Rand innerhalb
    #     einer einzelnen Zelle -- siehe die Begruendung bei setSpacing()
    #     weiter unten, warum dieser Abstand hier statt ueber Qts eigenes
    #     setSpacing() erzeugt wird.
    # EN: Also the gap BETWEEN tiles, not just the margin inside a single
    #     cell -- see the rationale at setSpacing() below for why this gap
    #     is produced here instead of via Qt's own setSpacing().
    _RAND = 10
    # DE: Maximale Texthoehe (mehrzeilig, bei langer Beschriftung), in Pixeln.
    # EN: Maximum text height (multi-line, for a long caption), in pixels.
    _TEXT_HOEHE_MAX = 54

    def _text_rect_breite(self, option: QStyleOptionViewItem) -> int:
        return max(option.decorationSize.width(), THUMB_GROESSE) + 2 * self._RAND

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        painter.save()
        # DE: Auswahl-/Hover-Hintergrund normal ueber die ganze Zelle
        #     zeichnen lassen, aber OHNE Icon/Text -- die zeichnen wir
        #     selbst, gestapelt, direkt danach.
        # EN: Let the normal selection/hover background be drawn over the
        #     whole cell, but WITHOUT icon/text -- we draw those ourselves,
        #     stacked, right after.
        nackte_optionen = QStyleOptionViewItem(option)
        nackte_optionen.text = ""
        nackte_optionen.icon = QIcon()
        # DE: Auswahl immer in den Farben des aktiven Fensters zeichnen --
        #     sonst wird sie blass/grau, sobald die Liste den Fokus verliert
        #     (Klick in die Vorschau), und man sieht nicht mehr, welche
        #     Seiten markiert sind.
        # EN: Always draw the selection in the active window's colours --
        #     otherwise it turns pale/grey as soon as the list loses focus
        #     (click into the preview), and the marked pages are no longer
        #     visible.
        nackte_optionen.state |= QStyle.StateFlag.State_Active
        nackte_optionen.palette.setCurrentColorGroup(QPalette.ColorGroup.Active)
        nackte_optionen.state &= ~QStyle.StateFlag.State_HasFocus
        stil = option.widget.style() if option.widget else QApplication.style()
        stil.drawControl(QStyle.ControlElement.CE_ItemViewItem, nackte_optionen, painter, option.widget)

        rect = option.rect
        # DE: Aktuell bearbeitete Seite (die in Vorschau/Betrachter gezeigte)
        #     ZUSAETZLICH zur Markierung hervorheben: dicker Rahmen in
        #     Orange (gut von der blauen Markierung unterscheidbar, auch bei
        #     Rot-Gruen-Schwaeche) + Ecken-Dreieck + fette Beschriftung --
        #     also nicht nur ueber die Farbe erkennbar.
        # EN: Highlight the page currently being edited (the one shown in
        #     the preview/viewer) IN ADDITION to the selection: thick frame
        #     in orange (easy to tell from the blue selection, also with
        #     red-green deficiency) + corner triangle + bold caption -- so
        #     not recognisable by colour alone.
        aktuell = bool(option.widget is not None and option.widget.currentIndex() == index)
        if aktuell:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not option.state & QStyle.StateFlag.State_Selected:
                painter.fillRect(rect.adjusted(2, 2, -2, -2), _AKTUELL_HINTERGRUND)
            painter.setPen(QPen(_AKTUELL_FARBE, 4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(rect).adjusted(3, 3, -3, -3), 6, 6)
            ecke = QPolygonF([QPointF(rect.left() + 3, rect.top() + 3), QPointF(rect.left() + 21, rect.top() + 3),
                              QPointF(rect.left() + 3, rect.top() + 21)])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_AKTUELL_FARBE)
            painter.drawPolygon(ecke)
            painter.restore()
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if icon:
            pixmap = icon.pixmap(option.decorationSize)
            x = rect.x() + (rect.width() - pixmap.width()) // 2
            y = rect.y() + self._RAND
            painter.drawPixmap(x, y, pixmap)

        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        text_rect = QRect(
            rect.x() + self._RAND, rect.y() + option.decorationSize.height() + self._ABSTAND,
            rect.width() - 2 * self._RAND, self._TEXT_HOEHE_MAX,
        )
        ausgewaehlt = bool(option.state & QStyle.StateFlag.State_Selected)
        farbrolle = option.palette.ColorRole.HighlightedText if ausgewaehlt else option.palette.ColorRole.Text
        painter.setPen(option.palette.color(QPalette.ColorGroup.Active, farbrolle))
        schrift = QFont(option.font)
        schrift.setBold(aktuell)
        painter.setFont(schrift)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                         self._mittig_kuerzen(text, QFontMetrics(schrift), text_rect.width()))
        painter.restore()

    @staticmethod
    def _mittig_kuerzen(text: str, metrik: QFontMetrics, breite: int) -> str:
        """DE: Woerter, die nicht in eine Zeile passen (lange Dateinamen wie
            "zugeschnitten_42a95d03.png"), MITTIG mit "…" kuerzen -- bisher
            schnitt Qt sie vorne ab. Der volle Text steht im Tooltip.
        EN: Shorten words that don't fit on one line (long file names like
            "zugeschnitten_42a95d03.png") in the MIDDLE with "…" -- Qt used
            to cut them off at the front. The full text is in the tooltip."""
        zeilen = []
        for zeile in text.split("\n"):
            woerter = [metrik.elidedText(w, Qt.TextElideMode.ElideMiddle, breite)
                       if metrik.horizontalAdvance(w) > breite else w for w in zeile.split(" ")]
            zeilen.append(" ".join(woerter))
        return "\n".join(zeilen)

    def helpEvent(self, event, view, option, index) -> bool:  # noqa: N802
        """DE: Tooltip: voller Beschriftungstext plus Quelldatei und Seite.
        EN: Tooltip: full caption text plus source file and page."""
        if event.type() == QEvent.Type.ToolTip and index.isValid():
            wp = index.data(Qt.ItemDataRole.UserRole)
            text = index.data(Qt.ItemDataRole.DisplayRole) or ""
            if wp is not None:
                quelle = QCoreApplication.translate("PageListWidget", "{0}, Seite {1}").format(
                    wp.source.path.name, wp.source.index + 1) if wp.source.kind == "pdf" else wp.source.path.name
                if quelle not in text:
                    text = f"{text}\n{quelle}" if text else quelle
            QToolTip.showText(event.globalPos(), text, view)
            return True
        return super().helpEvent(event, view, option, index)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        breite = self._text_rect_breite(option)
        text_rect = option.fontMetrics.boundingRect(
            QRect(0, 0, breite - 2 * self._RAND, 1000),
            Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap, text,
        )
        text_hoehe = min(text_rect.height(), self._TEXT_HOEHE_MAX)
        hoehe = option.decorationSize.height() + self._ABSTAND + text_hoehe + 2 * self._RAND
        return QSize(breite, hoehe)


class PageListWidget(QListWidget):
    """
    DE: Liste von Seiten mit Miniaturansicht, Mehrfachauswahl,
        Drag&Drop-Neuordnung innerhalb der Liste und Rueckgaengig/
        Wiederholen.

    EN: List of pages with thumbnail preview, multi-selection, drag&drop
        reordering within the list, and undo/redo.
    """

    # DE: Wird gesendet, wenn sich Inhalt oder Reihenfolge geaendert haben.
    # EN: Emitted whenever content or ordering has changed.
    geaendert = Signal()
    # DE: Wird gesendet, wenn sich verfuegbares Rueckgaengig/Wiederholen aendert.
    # EN: Emitted whenever available undo/redo changes.
    verlaufGeaendert = Signal()
    # DE: Wird gesendet, wenn ein Werkzeug die KOMPLETTE aktuelle Seitenliste
    #     erfolgreich als eine PDF-Datei exportiert hat (siehe
    #     gui/widgets/pdf_export.py) -- das Hauptfenster nutzt das, um
    #     diese Datei als neues Speicherziel fuer "Speichern" (Cmd+S) zu
    #     merken und die Markierung "ungespeicherte Aenderungen"
    #     zurueckzusetzen. Ohne das dachte das Hauptfenster nach einem
    #     Export ueber ein Werkzeug-eigenes "Als PDF exportieren" faelsch-
    #     licherweise weiterhin, es gaebe ungespeicherte Aenderungen, und
    #     Cmd+S schrieb nicht in die frisch exportierte Datei, sondern
    #     fragte wieder nach einem Speicherort.
    # EN: Emitted when a tool has successfully exported the ENTIRE current
    #     page list as one PDF file (see gui/widgets/pdf_export.py) -- the
    #     main window uses this to remember that file as the new save
    #     target for "Save" (Cmd+S) and to clear the "unsaved changes"
    #     flag. Without this, the main window kept incorrectly thinking
    #     there were unsaved changes after an export via a tool's own "Save
    #     as PDF" button, and Cmd+S asked for a save location again
    #     instead of writing into the freshly exported file.
    alsExportiertMarkiert = Signal(Path)
    # DE: Wird gesendet, wenn eine EINZELNE Seite inhaltlich veraendert
    #     wurde (Drehung, Schwaerzung, Teilung, Lesezeichen, ...), siehe
    #     item_aktualisieren(). Traegt das QListWidgetItem. Das
    #     Hauptfenster markiert damit "ungespeichert" (fehlte frueher --
    #     Schwaerzen/Drehen loeste keine Rueckfrage beim Schliessen aus),
    #     der PDF-Betrachter zeichnet damit live neu.
    # EN: Emitted when a SINGLE page's content was changed (rotation,
    #     redaction, split, bookmark, ...), see item_aktualisieren().
    #     Carries the QListWidgetItem. The main window uses it to mark
    #     "unsaved" (was missing -- redacting/rotating didn't trigger the
    #     prompt on close), the PDF viewer uses it to redraw live.
    seiteGeaendert = Signal(object)
    # DE: Dokumentweite Eigenschaften (Werkzeug "Dokumenteigenschaften")
    #     wurden geaendert -- nur fuer "ungespeichert", loest bewusst
    #     KEINEN Neuaufbau von Vorschauen aus (anders als `geaendert`).
    # EN: Document-wide properties ("Document properties" tool) changed
    #     -- only for "unsaved", deliberately triggers NO preview rebuild
    #     (unlike `geaendert`).
    eigenschaftenGeaendert = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        # DE: ListMode + Flow(LeftToRight) + Wrapping statt ViewMode.IconMode
        #     -- sieht optisch identisch aus (Miniaturen fliessen zeilenweise
        #     um, wie ein Kachelraster), aber IconMode+Movement.Static war
        #     auf dieser Qt/PySide6/macOS-Kombination nachweislich kaputt
        #     fuer interne Drag&Drop-Neuordnung: selbst eine voellig nackte
        #     QListWidget mit exakt dieser Kombination liess sich per Maus
        #     nicht umsortieren (per isoliertem Minimaltest bestaetigt,
        #     ausserhalb jedes eigenen Codes) -- der Drop wurde nirgends im
        #     Programm zugestellt, drag.exec() lieferte immer IgnoreAction.
        #     Dieselbe nackte Liste mit ListMode+LeftToRight+Wrapping
        #     funktionierte dagegen sofort mit Qts eingebauter Behandlung,
        #     ohne jeden eigenen Code.
        # EN: ListMode + Flow(LeftToRight) + Wrapping instead of
        #     ViewMode.IconMode -- looks visually identical (thumbnails
        #     wrap row by row, like a tile grid), but IconMode+
        #     Movement.Static was demonstrably broken on this Qt/PySide6/
        #     macOS combination for internal drag&drop reordering: even a
        #     completely bare QListWidget with exactly this combination
        #     couldn't be reordered by mouse (confirmed via an isolated
        #     minimal test, outside any of our own code) -- the drop was
        #     never delivered anywhere in the program, drag.exec() always
        #     returned IgnoreAction. The same bare list with ListMode+
        #     LeftToRight+Wrapping worked immediately with Qt's built-in
        #     handling, without any code of our own.
        self.setViewMode(QListWidget.ViewMode.ListMode)
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(True)
        self.setIconSize(QSize(THUMB_GROESSE, THUMB_GROESSE))
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        # DE: Eigenes Delegate, damit die Beschriftung UNTER der Miniatur
        #     erscheint statt (ListMode-Standard) daneben -- siehe
        #     _GestapelteDarstellung.
        # EN: Custom delegate so the caption appears BELOW the thumbnail
        #     instead of (ListMode's default) beside it -- see
        #     _GestapelteDarstellung.
        self.setItemDelegate(_GestapelteDarstellung(self))
        self.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        # DE: BEWUSST kein setSpacing() -- genau diese Kombination
        #     (ListMode+Flow(LeftToRight)+Wrapping UND setSpacing()>0)
        #     verfaelscht Shift-Klick-Bereichsauswahl: ein Klick auf Seite
        #     N, dann Shift-Klick auf Seite M markiert zusaetzlich Seite 1
        #     mit, obwohl currentIndex/currentRow beide korrekt N zeigen
        #     (per isoliertem Minimaltest bestaetigt, ausserhalb jedes
        #     eigenen Codes -- ein nacktes QListWidget mit exakt dieser
        #     Kombination reproduziert den Fehler ebenso; ohne
        #     setSpacing() verschwindet er). Der optische Abstand zwischen
        #     Kacheln kommt stattdessen ueber den Rand im eigenen Delegate
        #     (_GestapelteDarstellung._RAND).
        # EN: DELIBERATELY no setSpacing() -- this exact combination
        #     (ListMode+Flow(LeftToRight)+Wrapping AND setSpacing()>0)
        #     corrupts Shift-click range selection: clicking page N, then
        #     Shift-clicking page M also marks page 1, even though
        #     currentIndex/currentRow both correctly show N (confirmed via
        #     an isolated minimal test, outside any of our own code -- a
        #     bare QListWidget with exactly this combination reproduces it
        #     just the same; without setSpacing() it disappears). The
        #     visual gap between tiles instead comes from the margin in
        #     our own delegate (_GestapelteDarstellung._RAND).
        self.setWordWrap(True)
        self.model().rowsMoved.connect(self._per_drag_verschoben)

        self._rueckgaengig_verlauf: list[list[WorkingPage]] = []
        self._wiederholen_verlauf: list[list[WorkingPage]] = []
        self._verlauf_gesperrt = False

        # DE: Dokumentweite PDF-Metadaten (Titel, Autor, Anbieter, ...) --
        #     anders als alles andere hier gilt das fuer das gesamte
        #     Dokument, nicht pro Seite, daher kein WorkingPage-Feld,
        #     sondern ein einzelnes geteiltes dict (siehe
        #     core/metadaten.py, gui/tools/metadaten_tool.py). Bewusst
        #     nicht im Rueckgaengig-Verlauf erfasst, wie die
        #     Einstellungen auch.
        # EN: Document-wide PDF metadata (title, author, provider, ...)
        #     -- unlike everything else here, this applies to the whole
        #     document, not per page, so it's not a WorkingPage field but
        #     a single shared dict (see core/metadaten.py,
        #     gui/tools/metadaten_tool.py). Deliberately not covered by
        #     undo/redo, same as Preferences.
        self.dokument_metadaten: dict[str, str] = leere_rohdaten()
        # DE: Dokumenteigenschaften wie Acrobats Befehl-D (siehe
        #     core/dokumenteigenschaften.py, Werkzeug "Dokument-
        #     eigenschaften"). Beim Oeffnen EINER PDF aus dieser gelesen,
        #     damit "Speichern" Titel, Ansicht beim Oeffnen, eigene Felder
        #     usw. nicht verliert. `dokument_info` = nur-lesbare Angaben
        #     der Quelldatei (oder None).
        # EN: Document properties like Acrobat's Cmd-D (see
        #     core/dokumenteigenschaften.py, "Document properties" tool).
        #     Read from the file when opening ONE PDF, so "Save" doesn't
        #     lose title, initial view, custom fields etc. `dokument_info`
        #     = read-only facts of the source file (or None).
        self.dokument_eigenschaften = Dokumenteigenschaften()
        self.dokument_info: DokumentInfo | None = None

    def geaendert_ohne_neuaufbau(self) -> None:
        """DE: Meldet eine Aenderung der Dokumenteigenschaften, siehe
            eigenschaftenGeaendert.
        EN: Reports a change of the document properties, see
            eigenschaftenGeaendert."""
        self.eigenschaftenGeaendert.emit()

    def _releasedatum_formatiert(self) -> str:
        # DE: Seit 2.0 auch Teil-Daten ("1998-05", "1998") -- als Text formatieren.
        # EN: Since 2.0 also partial dates ("1998-05", "1998") -- format as text.
        wert = self.dokument_metadaten["releasedatum"]
        return einstellungen.datum_formatieren(wert) if wert else ""

    def pdf_metadaten_felder(self) -> dict[str, str]:
        """DE: Fasst die dokumentweiten Metadaten-Rohfelder (Titel, Autor,
            Anbieter, ...) zu den vier PDF-Standardfeldern zusammen --
            siehe core/metadaten.py's pdf_felder().
        EN: Merges the document-wide raw metadata fields (title, author,
            provider, ...) into the four standard PDF fields -- see
            core/metadaten.py's pdf_felder()."""
        # DE: Grundlage: die Dokumenteigenschaften (aus der Datei bzw. im
        #     Werkzeug "Dokumenteigenschaften" bearbeitet); was dort leer
        #     ist, fuellt das zusammengesetzte Ergebnis von "Metadaten
        #     bearbeiten" (z. B. der voreingestellte Anbieter als Autor).
        # EN: Basis: the document properties (from the file resp. edited
        #     in the "Document properties" tool); whatever is empty there
        #     gets filled from the composed result of "Edit metadata"
        #     (e.g. the preset provider as author).
        ergebnis = pdf_felder(self.dokument_metadaten, self._releasedatum_formatiert())
        ergebnis.update(info_felder(self.dokument_eigenschaften))
        return ergebnis

    def dateiname_vorschlag(self) -> str:
        """DE: Dateinamensvorschlag aus den Metadaten-Rohfeldern -- siehe
            core/metadaten.py's dateiname_vorschlagen().
        EN: Filename suggestion from the raw metadata fields -- see
            core/metadaten.py's dateiname_vorschlagen()."""
        return dateiname_vorschlagen(self.dokument_metadaten, self._releasedatum_formatiert())

    def _per_drag_verschoben(self, *_args) -> None:
        # DE: Drag&Drop-Umsortierung in der Liste selbst ist ebenfalls eine
        #     Aenderung, die rueckgaengig gemacht werden koennen soll --
        #     die Sicherung muss aber VOR der Verschiebung passiert sein,
        #     was rowsMoved (danach ausgeloest) nicht mehr leisten kann.
        #     Deshalb wird hier nur "geaendert" gemeldet; die Sicherung
        #     selbst passiert in startDrag().
        # EN: Drag&drop reordering within the list is also a change that
        #     should be undoable -- but the snapshot must happen BEFORE
        #     the move, which rowsMoved (fired afterwards) can no longer
        #     provide. So this only emits "changed" here; the actual
        #     snapshot happens in startDrag().
        self.geaendert.emit()

    def startDrag(self, supportedActions) -> None:  # noqa: N802 (Qt-Ueberschreibung)
        self.vor_aenderung_sichern()
        super().startDrag(supportedActions)

    # -- Rueckgaengig / Wiederholen ------------------------------------

    @staticmethod
    def _schnappschuss(seiten: list[WorkingPage]) -> list[WorkingPage]:
        return [copy.copy(wp) for wp in seiten]

    def vor_aenderung_sichern(self) -> None:
        """DE: Vor einer Aenderung aufrufen, um den aktuellen Zustand fuer
        Rueckgaengig zu sichern. Loescht den Wiederholen-Verlauf, wie bei
        jedem gewoehnlichen Undo/Redo-System. Waehrend einer
        `stapelverarbeitung()` ein No-Op, damit mehrere strukturelle
        Aenderungen als EIN Rueckgaengig-Schritt zaehlen.
        EN: Call before making a change, to save the current state for
        undo. Clears the redo history, as usual for undo/redo systems. A
        no-op during a `stapelverarbeitung()`, so several structural
        changes count as ONE undo step."""
        if self._verlauf_gesperrt:
            return
        self._rueckgaengig_verlauf.append(self._schnappschuss(self.seiten()))
        if len(self._rueckgaengig_verlauf) > _VERLAUF_LIMIT:
            self._rueckgaengig_verlauf.pop(0)
        self._wiederholen_verlauf.clear()
        self.verlaufGeaendert.emit()

    @contextmanager
    def stapelverarbeitung(self):
        """DE: Mehrere strukturelle Aenderungen (z. B. mehrere `ersetzen()`-
        Aufrufe in einer Schleife) als EINEN Rueckgaengig-Schritt buendeln.
        EN: Bundle several structural changes (e.g. several `ersetzen()`
        calls in a loop) into ONE undo step."""
        self.vor_aenderung_sichern()
        self._verlauf_gesperrt = True
        try:
            yield
        finally:
            self._verlauf_gesperrt = False

    def kann_rueckgaengig(self) -> bool:
        return bool(self._rueckgaengig_verlauf)

    def kann_wiederholen(self) -> bool:
        return bool(self._wiederholen_verlauf)

    def rueckgaengig(self) -> None:
        if not self._rueckgaengig_verlauf:
            return
        self._wiederholen_verlauf.append(self._schnappschuss(self.seiten()))
        self._zustand_setzen(self._rueckgaengig_verlauf.pop())
        self.verlaufGeaendert.emit()

    def wiederholen(self) -> None:
        if not self._wiederholen_verlauf:
            return
        self._rueckgaengig_verlauf.append(self._schnappschuss(self.seiten()))
        self._zustand_setzen(self._wiederholen_verlauf.pop())
        self.verlaufGeaendert.emit()

    def _zustand_setzen(self, seiten: list[WorkingPage]) -> None:
        """DE: Liste komplett aus einem gesicherten Zustand wiederherstellen.
        EN: Fully rebuild the list from a saved state."""
        markiert, aktuell = self._markierung_merken()
        self.blockSignals(True)
        try:
            self.clear()
            for wp in seiten:
                item = QListWidgetItem(QIcon(_thumbnail(wp)), _text(wp))
                item.setData(Qt.ItemDataRole.UserRole, wp)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDropEnabled)
                self.addItem(item)
        finally:
            self.blockSignals(False)
        # DE: Markierung ueber die Kennungen wiederherstellen; fehlt die
        #     aktuelle Seite, die erste markierte bzw. die erste Seite.
        # EN: Restore the selection via identities; if the current page is
        #     missing, the first selected resp. the first page.
        vorhanden = {wp.uid for wp in seiten}
        if aktuell not in vorhanden:
            aktuell = next((wp.uid for wp in seiten if wp.uid in markiert), seiten[0].uid if seiten else None)
        self._markierung_wiederherstellen(markiert & vorhanden, aktuell)
        self.geaendert.emit()

    # -- Inhalt aendern / changing content ---------------------------------

    @staticmethod
    def _erzeuge_item(source: PageSource) -> QListWidgetItem:
        wp = WorkingPage(source=source)
        # DE: Vorhandene Lesezeichen/Seitenbeschriftungen der Quell-PDF
        #     uebernehmen, sonst gingen sie beim Speichern verloren.
        # EN: Take over existing bookmarks/page labels of the source PDF,
        #     otherwise they'd be lost on saving.
        struktur_uebernehmen(wp)
        item = QListWidgetItem(QIcon(_thumbnail(wp)), _text(wp))
        item.setData(Qt.ItemDataRole.UserRole, wp)
        # DE: Frisch erzeugte Eintraege haben standardmaessig zwar
        #     ItemIsDragEnabled, aber NICHT ItemIsDropEnabled -- ohne
        #     dieses Flag lehnt Qt den Drop auf/neben einem bestehenden
        #     Eintrag ab (die gezogene Miniatur folgt der Maus, springt
        #     beim Loslassen aber zur urspruenglichen Position zurueck,
        #     statt die Liste umzusortieren). Explizit ergaenzen, damit
        #     Drag&Drop-Neuordnung ueberall in der Liste funktioniert, nicht
        #     nur an eine eventuell leere Stelle am Ende.
        # EN: Freshly created entries have ItemIsDragEnabled by default, but
        #     NOT ItemIsDropEnabled -- without that flag, Qt rejects the
        #     drop on/near an existing entry (the dragged thumbnail follows
        #     the mouse but snaps back to its original position on release
        #     instead of reordering the list). Add it explicitly so
        #     drag&drop reordering works throughout the list, not just onto
        #     a possibly-empty spot at the end.
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDropEnabled)
        return item

    def seiten_anhaengen(
        self, sources: list[PageSource],
        fortschritt: Callable[[int, int], None] | None = None,
    ) -> None:
        """DE: Seiten am Ende der Liste einfuegen und Miniaturen rendern.
            `fortschritt`, falls angegeben, wird nach jeder gerenderten
            Miniatur mit (erledigt, gesamt) aufgerufen -- das Rendern
            einer Miniatur pro Seite ist der eigentlich langsame Teil
            beim Laden vielseitiger Dateien.
        EN: Append pages at the end of the list and render their
            thumbnails. `fortschritt`, if given, is called with (done,
            total) after each rendered thumbnail -- rendering one
            thumbnail per page is the actually slow part when loading
            many-page files."""
        self.vor_aenderung_sichern()
        for i, source in enumerate(sources, start=1):
            self.addItem(self._erzeuge_item(source))
            if fortschritt is not None:
                fortschritt(i, len(sources))
        self.geaendert.emit()

    def seiten_einfuegen(
        self, sources: list[PageSource], index: int,
        fortschritt: Callable[[int, int], None] | None = None,
    ) -> None:
        """DE: Seiten an einer bestimmten Stelle einfuegen (statt am Ende
            anzuhaengen, siehe seiten_anhaengen) -- fuer per Drag&Drop an
            eine konkrete Position in der bereits geoeffneten Liste
            gezogene Dateien.
        EN: Insert pages at a specific position (instead of appending at
            the end, see seiten_anhaengen) -- for files dragged & dropped
            at a specific position within the already-open list."""
        self.vor_aenderung_sichern()
        for i, source in enumerate(sources):
            self.insertItem(index + i, self._erzeuge_item(source))
            if fortschritt is not None:
                fortschritt(i + 1, len(sources))
        self.geaendert.emit()

    # -- Markierung erhalten / keep selection ---------------------------

    def _markierung_merken(self) -> tuple[set[int], int | None]:
        """DE: Markierte Seiten und aktuelle Seite ueber ihre stabile
            Kennung (WorkingPage.uid) merken -- QListWidgetItems ueberleben
            Ersetzen/Rueckgaengig nicht.
        EN: Remember selected pages and the current page by their stable
            identity (WorkingPage.uid) -- QListWidgetItems don't survive
            replace/undo."""
        markiert = {it.data(Qt.ItemDataRole.UserRole).uid for it in self.selectedItems()}
        aktuell = self.currentItem()
        return markiert, (aktuell.data(Qt.ItemDataRole.UserRole).uid if aktuell is not None else None)

    def _markierung_wiederherstellen(self, markiert: set[int], aktuell: int | None,
                                     ersatz: dict[int, list[int]] | None = None) -> None:
        """DE: Gemerkte Markierung wiederherstellen. `ersatz` bildet die
            Kennung einer ersetzten Seite auf die Kennungen ihrer neuen
            Seiten ab (z. B. Teilen: 1 -> 2 Seiten), damit auch diese
            markiert bzw. aktuell sind.
        EN: Restore a remembered selection. `ersatz` maps the identity of a
            replaced page to the identities of its new pages (e.g. split:
            1 -> 2 pages), so those are selected resp. current as well."""
        ersatz = ersatz or {}
        def erweitern(uids):
            ergebnis = set()
            for u in uids:
                ergebnis.update(ersatz.get(u, [u]))
            return ergebnis
        markiert = erweitern(markiert)
        aktuell_uids = ersatz.get(aktuell, [aktuell]) if aktuell is not None else []
        aktuell_uid = aktuell_uids[0] if aktuell_uids else None
        modell = self.selectionModel()
        modell.blockSignals(True)
        try:
            self.clearSelection()
            aktuell_zeile = None
            for i in range(self.count()):
                uid = self.item(i).data(Qt.ItemDataRole.UserRole).uid
                if uid in markiert:
                    self.item(i).setSelected(True)
                if uid == aktuell_uid:
                    aktuell_zeile = i
            if aktuell_zeile is not None:
                modell.setCurrentIndex(self.model().index(aktuell_zeile, 0),
                                       QItemSelectionModel.SelectionFlag.NoUpdate)
        finally:
            modell.blockSignals(False)
        # DE: Werkzeuge haengen an currentRowChanged/itemSelectionChanged --
        #     einmal gesammelt benachrichtigen.
        # EN: Tools listen to currentRowChanged/itemSelectionChanged --
        #     notify once, collectively.
        self.currentRowChanged.emit(self.currentRow())
        self.itemSelectionChanged.emit()
        self.viewport().update()

    def seite_ansteuern(self, zeile: int) -> None:
        """DE: Die AKTUELLE Seite auf `zeile` setzen (begrenzt auf die Liste),
            ohne die Mehrfachmarkierung zu veraendern -- fuer die Menue-
            Befehle Gehe zu Seite / naechste / vorige / erste / letzte Seite.
        EN: Set the CURRENT page to `zeile` (clamped to the list) without
            changing the multi-selection -- for the menu commands Go to
            page / next / previous / first / last page."""
        if self.count() == 0:
            return
        zeile = max(0, min(self.count() - 1, zeile))
        if not self.selectedItems():
            # DE: Ohne Markierung wie ein normaler Klick (Seite wird markiert).
            # EN: Without a selection like a normal click (page gets selected).
            self.setCurrentRow(zeile)
        else:
            self.selectionModel().setCurrentIndex(self.model().index(zeile, 0),
                                                  QItemSelectionModel.SelectionFlag.NoUpdate)
        self.scrollToItem(self.item(zeile))
        self.viewport().update()

    def weiterspringen(self, werkzeug: str, art: str | None = None, ueberspringen: int = 0) -> None:
        """DE: Nach dem Bearbeiten einer Seite die AKTUELLE Seite weiter-
            ruecken -- je nach Einstellung des Werkzeugs (siehe
            einstellungen.weiterspringen): naechste, vorige oder naechste
            markierte Seite. Die Mehrfachmarkierung bleibt dabei unberuehrt.
        EN: After editing a page, move the CURRENT page on -- depending on
            the tool's setting (see einstellungen.weiterspringen): next,
            previous or next selected page. The multi-selection stays
            untouched. `ueberspringen`: so viele Seiten zusaetzlich (z. B.
            die weiteren Teile einer gerade geteilten Seite) / that many
            additional pages (e.g. the further parts of a page just split)."""
        art = art or einstellungen.weiterspringen(werkzeug)
        zeile = self.currentRow()
        if art == "aus" or zeile < 0 or self.count() == 0:
            return
        ziel = zeile
        if art == "naechste":
            ziel = min(self.count() - 1, zeile + 1 + ueberspringen)
        elif art == "vorige":
            ziel = max(0, zeile - 1)
        elif art == "naechste_markierte":
            markierte = sorted(self.row(it) for it in self.selectedItems())
            spaeter = [z for z in markierte if z > zeile + ueberspringen]
            ziel = spaeter[0] if spaeter else zeile
        if ziel != zeile:
            self.selectionModel().setCurrentIndex(self.model().index(ziel, 0),
                                                  QItemSelectionModel.SelectionFlag.NoUpdate)
            self.scrollToItem(self.item(ziel))
            self.viewport().update()

    def ersetzen(self, item: QListWidgetItem, sources: list[PageSource]) -> None:
        """DE: Einen Eintrag durch eine oder mehrere neue Seiten an derselben
        Stelle ersetzen -- z. B. um eine konfigurierte Teilung tatsaechlich
        auszufuehren und die Teile als eigene, weiter bearbeitbare Seiten
        in die Liste einzusetzen.
        EN: Replace one entry with one or more new pages at the same spot
        -- e.g. to actually carry out a configured split and insert the
        parts as independent, further-editable pages into the list."""
        self.mehrere_ersetzen([item], sources)

    def mehrere_ersetzen(self, items: list[QListWidgetItem], sources: list[PageSource]) -> None:
        """DE: Mehrere (typischerweise aufeinanderfolgende) Eintraege durch
        eine neue Sequenz ersetzen, eingefuegt an der Stelle des ersten
        entfernten Eintrags -- z. B. um mehrere ausgewaehlte Doppelseiten-
        Scans durch ihre bereits geteilten und in Lesereihenfolge
        sortierten Einzelseiten zu ersetzen (Heftseiten-Werkzeug).
        EN: Replace several (typically consecutive) entries with a new
        sequence, inserted at the position of the first removed entry --
        e.g. to replace several selected double-page spread scans with
        their already split and reading-order-sorted single pages
        (booklet tool)."""
        if not items:
            return
        self.vor_aenderung_sichern()
        markiert, aktuell = self._markierung_merken()
        zeilen = sorted(self.row(it) for it in items)
        alte_seiten = [self.item(z).data(Qt.ItemDataRole.UserRole) for z in zeilen]
        einfuegeposition = zeilen[0]
        self.blockSignals(True)
        try:
            for zeile in reversed(zeilen):
                self.takeItem(zeile)
        finally:
            self.blockSignals(False)
        neue_items = [self._erzeuge_item(source) for source in sources]
        if neue_items:
            self._struktur_uebertragen(alte_seiten, neue_items[0].data(Qt.ItemDataRole.UserRole))
            if len(alte_seiten) == 1 and len(neue_items) == 1:
                # DE: 1:1-Ersetzung (Zuschneiden, Bildbereinigung,
                #     Texterkennung ...): Kennung, Aufdrucke und Links
                #     bleiben an der Seite -- sonst zeigten Links anderer
                #     Seiten danach ins Leere.
                # EN: 1:1 replacement (crop, image cleanup, text
                #     recognition ...): identity, imprints and links stay
                #     with the page -- otherwise links from other pages
                #     would point nowhere afterwards.
                neu = neue_items[0].data(Qt.ItemDataRole.UserRole)
                alt = alte_seiten[0]
                neu.uid = alt.uid
                neu.stempel = list(alt.stempel)
                neu.links = list(alt.links)
            neue_items[0].setText(_text(neue_items[0].data(Qt.ItemDataRole.UserRole)))
        for versatz, item in enumerate(neue_items):
            self.insertItem(einfuegeposition + versatz, item)
        # DE: Markierung und aktuelle Seite erhalten (Fehler bis 1.15: nach
        #     "Anwenden" war die Markierung weg und die aktuelle Seite
        #     sprang auf die vorige). Ersetzte Seiten -> ihre neuen Seiten.
        # EN: Keep selection and current page (bug up to 1.15: after
        #     "Apply" the selection was gone and the current page jumped to
        #     the previous one). Replaced pages -> their new pages.
        neue_uids = [it.data(Qt.ItemDataRole.UserRole).uid for it in neue_items]
        ersatz = {wp.uid: [] for wp in alte_seiten}
        if neue_uids:
            ersatz[alte_seiten[0].uid] = neue_uids
            for wp in alte_seiten[1:]:
                ersatz[wp.uid] = neue_uids[:1] if wp.uid == aktuell else []
        self._markierung_wiederherstellen(markiert, aktuell, ersatz)
        self.geaendert.emit()

    @staticmethod
    def _struktur_uebertragen(alte: list[WorkingPage], neu: WorkingPage) -> None:
        """DE: Lesezeichen und Seitenbeschriftung der ersetzten Seiten auf
            die erste neue Seite uebertragen -- frueher gingen sie bei jedem
            "Anwenden" (Zuschneiden, Seitenmass, Bildbereinigung, Teilen,
            Heftseiten, Zusammenfuegen) verloren. Hat die neue Seite schon
            eigene (aus ihrer Quelldatei, z. B. beim Neuaufbau nach dem
            Speichern), bleiben diese unangetastet.
        EN: Transfer bookmarks and page label of the replaced pages onto
            the first new page -- they used to get lost on every "Apply"
            (crop, page size, image cleanup, split, booklet, merge). If the
            new page already has its own (from its source file, e.g. on
            the rebuild after saving), those stay untouched."""
        if neu.lesezeichen_titel or neu.weitere_lesezeichen or neu.beschriftung_stil is not None:
            return
        eintraege: list[tuple[int, str]] = []
        for wp in alte:
            if wp.lesezeichen_titel:
                eintraege.append((wp.lesezeichen_ebene, wp.lesezeichen_titel))
            eintraege.extend(wp.weitere_lesezeichen)
        if eintraege:
            ebene, titel = eintraege[0]
            if ebene <= 2:
                neu.lesezeichen_ebene, neu.lesezeichen_titel = ebene, titel
                neu.weitere_lesezeichen = eintraege[1:]
            else:
                neu.weitere_lesezeichen = eintraege
        erste = next((wp for wp in alte if wp.beschriftung_stil is not None), None)
        if erste is not None and alte and erste is alte[0]:
            neu.beschriftung_stil = erste.beschriftung_stil
            neu.beschriftung_praefix = erste.beschriftung_praefix
            neu.beschriftung_start = erste.beschriftung_start
        if len(alte) == 1:
            neu.ziel_nummer = alte[0].ziel_nummer

    def neu_anordnen(self, neue_reihenfolge: list[QListWidgetItem]) -> None:
        """DE: Alle vorhandenen Eintraege (dieselben Objekte, keine neuen
        WorkingPages) in eine neue Reihenfolge bringen -- z. B. um eine
        durcheinandergeratene Seitenfolge nach zugewiesenen Zielnummern neu
        zu sortieren, ohne Drehung/Spiegelung/Teilung der einzelnen Seiten
        zu verlieren. `neue_reihenfolge` muss genau die aktuellen Eintraege
        enthalten, nur in der gewuenschten Reihenfolge.
        EN: Rearrange all existing entries (the same objects, no new
        WorkingPages) into a new order -- e.g. to re-sort a scrambled page
        sequence by assigned target numbers, without losing each page's
        rotation/mirror/split. `neue_reihenfolge` must contain exactly the
        current entries, just in the desired order."""
        self.vor_aenderung_sichern()
        for zeile in reversed(range(self.count())):
            self.takeItem(zeile)
        for item in neue_reihenfolge:
            self.addItem(item)
        self.geaendert.emit()

    def reihenfolge_umkehren(self) -> None:
        """DE: Kehrt die Reihenfolge der Seiten um. Sind mindestens zwei
        Eintraege markiert, wird nur deren Block umgekehrt -- die
        unmarkierten Eintraege bleiben an ihrer Stelle, nur die Plaetze
        der markierten tauschen die Reihenfolge (z. B. um nur einen
        eingefuegten Abschnitt umzudrehen). Ohne (ausreichende) Markierung
        wird die gesamte Liste umgekehrt.
        EN: Reverses the page order. If two or more entries are selected,
        only that block is reversed -- unselected entries stay in place,
        only the selected ones swap their order among themselves (e.g. to
        flip just an inserted section). Without a (sufficient) selection,
        the whole list is reversed."""
        alle = [self.item(i) for i in range(self.count())]
        # DE: Als id()-Menge vergleichen, nicht als Menge der Items selbst
        #     -- QListWidgetItem ist nicht hashbar (kein __hash__), ein
        #     direktes set(...) daraus wirft TypeError.
        # EN: Compare via a set of id()s, not a set of the items
        #     themselves -- QListWidgetItem isn't hashable (no __hash__),
        #     a direct set(...) of them raises TypeError.
        ausgewaehlt = {id(item) for item in self.selectedItems()}
        if len(ausgewaehlt) >= 2:
            positionen = [i for i, item in enumerate(alle) if id(item) in ausgewaehlt]
            block = [alle[i] for i in reversed(positionen)]
            neue_reihenfolge = list(alle)
            for position, item in zip(positionen, block):
                neue_reihenfolge[position] = item
        else:
            neue_reihenfolge = list(reversed(alle))
        self.neu_anordnen(neue_reihenfolge)

    def item_aktualisieren(self, item: QListWidgetItem) -> None:
        """DE: Miniaturbild und Text eines Eintrags neu erzeugen, z. B.
        nachdem seine WorkingPage veraendert wurde (Drehung/Spiegelung).
        Sichert selbst NICHT den Rueckgaengig-Zustand -- das muss der
        Aufrufer VOR der eigentlichen Aenderung per
        `vor_aenderung_sichern()` erledigen, da diese Methode oft nach
        mehreren Einzeleingaben (z. B. waehrend eines Maus-Drags) gerufen wird.
        EN: Regenerate an entry's thumbnail and text, e.g. after its
        WorkingPage was changed (rotation/mirror). Does NOT itself save
        undo state -- the caller must do that BEFORE the actual change via
        `vor_aenderung_sichern()`, since this method is often called after
        several individual inputs (e.g. during a mouse drag)."""
        wp = item.data(Qt.ItemDataRole.UserRole)
        item.setIcon(QIcon(_thumbnail(wp)))
        item.setText(_text(wp))
        self.seiteGeaendert.emit(item)

    def items_fuer(self, seiten: list[WorkingPage], nach_quelle: bool = False) -> list[QListWidgetItem]:
        """DE: Die AKTUELLEN Listeneintraege zu WorkingPage-Objekten finden
            (per Identitaet). Werkzeuge sollen sich WorkingPages merken, nie
            QListWidgetItems -- Rueckgaengig/Wiederholen baut die Liste mit
            neuen Items neu auf, ein gemerktes altes Item ist dann bereits
            von Qt geloescht (Absturz, so in "Seiten entfernen" gefunden).
            Nicht mehr vorhandene Seiten fehlen im Ergebnis einfach.
        EN: Find the CURRENT list entries for WorkingPage objects (by
            identity). Tools should remember WorkingPages, never
            QListWidgetItems -- undo/redo rebuilds the list with new items,
            a remembered old item is then already deleted by Qt (crash,
            found this way in "Remove pages"). Pages no longer present are
            simply missing from the result."""
        if nach_quelle:
            # DE: Rueckgaengig legt flache Kopien an -- die PageSource bleibt
            #     dasselbe Objekt. Fuer Werkzeuge, die nur WELCHE Seite
            #     brauchen, nicht deren Bearbeitungszustand.
            # EN: Undo creates shallow copies -- the PageSource stays the
            #     same object. For tools that only need WHICH page, not its
            #     editing state.
            gesucht = {id(wp.source) for wp in seiten}
            return [self.item(i) for i in range(self.count())
                    if id(self.item(i).data(Qt.ItemDataRole.UserRole).source) in gesucht]
        gesucht = {id(wp) for wp in seiten}
        return [self.item(i) for i in range(self.count())
                if id(self.item(i).data(Qt.ItemDataRole.UserRole)) in gesucht]

    def aktuelle_seite(self) -> WorkingPage | None:
        """DE: WorkingPage des fokussierten Eintrags liefern, falls vorhanden.
        EN: Return the WorkingPage of the focused entry, if any."""
        item = self.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def ausgewaehlte_entfernen(self) -> None:
        """DE: Markierte Eintraege aus der Liste loeschen.
        EN: Remove the currently selected entries from the list."""
        if not self.selectedItems():
            return
        self.vor_aenderung_sichern()
        for item in self.selectedItems():
            self.takeItem(self.row(item))
        self.geaendert.emit()

    def alle_entfernen(self) -> None:
        """DE: Gesamte Liste leeren. EN: Clear the entire list."""
        if self.count() == 0:
            return
        self.vor_aenderung_sichern()
        self.clear()
        self.geaendert.emit()

    def dokument_schliessen(self) -> None:
        """
        DE: Wie alle_entfernen(), zusaetzlich aber auch der Rueckgaengig-
            Verlauf und die dokumentweiten Metadaten (Titel, Autor, ...)
            werden zurueckgesetzt -- fuer "Datei schliessen", wo ein
            wirklich frischer Start gewuenscht ist (sonst koennte "Rueck-
            gaengig" die alte Datei zurueckholen, oder ihr Titel/Autor in
            das naechste, eigentlich neue Dokument durchsickern).
        EN: Like alle_entfernen(), but also resets the undo/redo history
            and the document-wide metadata (title, author, ...) -- for
            "Close file", where a genuinely fresh start is wanted
            (otherwise "Undo" could bring the old file back, or its
            title/author could leak into the next, supposedly new
            document).
        """
        self.clear()
        self._rueckgaengig_verlauf.clear()
        self._wiederholen_verlauf.clear()
        self.dokument_metadaten = leere_rohdaten()
        self.dokument_eigenschaften = Dokumenteigenschaften()
        self.dokument_info = None
        self.geaendert.emit()
        self.verlaufGeaendert.emit()

    def seiten(self) -> list[WorkingPage]:
        """DE: Aktuelle Seitenreihenfolge als Liste liefern.
        EN: Return the current page ordering as a list."""
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]
