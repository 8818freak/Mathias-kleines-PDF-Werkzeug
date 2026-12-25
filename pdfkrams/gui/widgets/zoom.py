"""
DE: Gemeinsamer Zoom fuer alle vergroesserbaren Seitenansichten:
    Zwei-Finger-Zoom auf dem Trackpad (macOS: QNativeGestureEvent
    "ZoomNativeGesture"; Touchscreens: QPinchGesture; Windows-Touchpads
    melden Pinch meist als Strg+Mausrad), Befehl/Strg+Scrollen, Doppeltipp
    mit zwei Fingern ("intelligenter Zoom") = einpassen. Immer zentriert um
    die Finger- bzw. Mausposition und mit festen Grenzen.

    `ZoomGestenMixin` wird VOR der Qt-Klasse in die Basisliste gesetzt
    (`class X(ZoomGestenMixin, QWidget)`) und erwartet von der Klasse:
    `self._zoom` (float) und `self._zoom_setzen(neuer_zoom, anker: QPointF)`
    -- optional `einpassen()`. `ZoomBildAnsicht` ist eine fertige,
    zoom- und verschiebbare Bildansicht (z. B. fuer Vorschauen, die vorher
    nur ein QLabel waren).

EN: Shared zoom for all zoomable page views: two-finger zoom on the
    trackpad (macOS: QNativeGestureEvent "ZoomNativeGesture"; touch
    screens: QPinchGesture; Windows touchpads mostly report pinch as
    Ctrl+mouse wheel), Cmd/Ctrl+scroll, two-finger double tap ("smart
    zoom") = fit. Always centred on the finger resp. mouse position and
    with fixed limits.

    `ZoomGestenMixin` goes BEFORE the Qt class in the base list
    (`class X(ZoomGestenMixin, QWidget)`) and expects from the class:
    `self._zoom` (float) and `self._zoom_setzen(new_zoom, anchor: QPointF)`
    -- optionally `einpassen()`. `ZoomBildAnsicht` is a ready-made
    zoomable and pannable image view (e.g. for previews that used to be a
    plain QLabel).
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QPinchGesture, QWidget

# DE: Gemeinsame Grenzen (1.0 = eingepasst).
# EN: Shared limits (1.0 = fitted).
ZOOM_MIN = 1.0
ZOOM_MAX = 40.0


def mausrad_faktor(event) -> float:
    """DE: Zoomfaktor fuer ein Strg/Befehl+Mausrad-Ereignis (auch Windows-
        Touchpad-Pinch). Feine Trackpad-Schritte ergeben kleine Faktoren.
    EN: Zoom factor for a Ctrl/Cmd+wheel event (also Windows touchpad
        pinch). Fine trackpad steps give small factors."""
    delta = event.angleDelta().y() or event.angleDelta().x()
    if not delta and not event.pixelDelta().isNull():
        delta = event.pixelDelta().y() * 2
    return 1.0015 ** delta


def ist_zoom_rad(event) -> bool:
    """DE: True, wenn ein Mausrad-Ereignis zoomen soll (Strg bzw. unter
        macOS Befehl -- Qt meldet Befehl dort als ControlModifier).
    EN: True if a wheel event should zoom (Ctrl, or Cmd on macOS -- Qt
        reports Cmd as ControlModifier there)."""
    return bool(event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier))


class ZoomGestenMixin:
    """DE: Fuegt Zwei-Finger-Zoom zu einem Widget mit `_zoom`/`_zoom_setzen`
        hinzu. `gesten_aktivieren()` im __init__ NACH super().__init__()
        aufrufen.
    EN: Adds two-finger zoom to a widget with `_zoom`/`_zoom_setzen`. Call
        `gesten_aktivieren()` in __init__ AFTER super().__init__()."""

    def gesten_aktivieren(self, ziel: QWidget | None = None) -> None:
        """DE: Pinch-Gesten fuer Touchscreens anfordern (`ziel` = Widget,
            das die Ereignisse bekommt, Vorgabe self).
        EN: Request pinch gestures for touch screens (`ziel` = widget that
            receives the events, default self)."""
        (ziel or self).grabGesture(Qt.GestureType.PinchGesture)

    def zoom_geste_behandeln(self, event, ursprung: QWidget | None = None) -> bool:
        """DE: Verarbeitet Gesten-Ereignisse; True = erledigt. `ursprung` =
            Widget, auf das sich Ereignis-Koordinaten beziehen (fuer
            Ereignisfilter auf einem Viewport), Vorgabe self.
        EN: Handles gesture events; True = done. `ursprung` = widget the
            event coordinates refer to (for event filters on a viewport),
            default self."""
        typ = event.type()
        ursprung = ursprung or self
        if typ == QEvent.Type.NativeGesture:
            art = event.gestureType()
            if art == Qt.NativeGestureType.ZoomNativeGesture:
                anker = ursprung.mapFromGlobal(event.globalPosition().toPoint())
                anker = ursprung.mapTo(self, anker) if ursprung is not self else anker
                self._zoom_setzen(self._zoom * (1.0 + event.value()), QPointF(anker))
                return True
            if art == Qt.NativeGestureType.SmartZoomNativeGesture:
                if hasattr(self, "einpassen"):
                    self.einpassen()
                return True
            if art in (Qt.NativeGestureType.BeginNativeGesture, Qt.NativeGestureType.EndNativeGesture):
                return True
        if typ == QEvent.Type.Gesture:
            geste = event.gesture(Qt.GestureType.PinchGesture)
            if isinstance(geste, QPinchGesture):
                if geste.changeFlags() & QPinchGesture.ChangeFlag.ScaleFactorChanged:
                    anker = ursprung.mapFromGlobal(geste.centerPoint().toPoint())
                    anker = ursprung.mapTo(self, anker) if ursprung is not self else anker
                    self._zoom_setzen(self._zoom * geste.scaleFactor(), QPointF(anker))
                event.accept()
                return True
        return False

    def event(self, event) -> bool:  # noqa: D401 (Qt-Ueberschreibung)
        if self.zoom_geste_behandeln(event):
            return True
        return super().event(event)


class ZoomBildAnsicht(ZoomGestenMixin, QWidget):
    """DE: Einfache Bildansicht mit Zoom (Pinch, Strg/Befehl+Rad, Doppel-
        klick = einpassen) und Verschieben (Rad/Ziehen).
    EN: Simple image view with zoom (pinch, Ctrl/Cmd+wheel, double click
        = fit) and panning (wheel/drag)."""

    zoomGeaendert = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self._pixmap: QPixmap | None = None
        self._text = ""
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self._zieh_start: QPointF | None = None
        self.gesten_aktivieren()

    def bild_setzen(self, pixmap: QPixmap | None, zoom_behalten: bool = True) -> None:
        """DE: Neues Bild; Zoom/Verschiebung bleiben auf Wunsch erhalten
            (Live-Vorschau beim Schieben eines Reglers).
        EN: New image; zoom/pan optionally kept (live preview while moving
            a slider)."""
        self._pixmap = pixmap
        self._text = ""
        if not zoom_behalten:
            self.einpassen()
        self.update()

    def text_setzen(self, text: str) -> None:
        """DE: Hinweistext statt Bild. EN: Hint text instead of an image."""
        self._pixmap = None
        self._text = text
        self.update()

    # DE: QLabel-kompatible Kurzformen. EN: QLabel-compatible shorthands.
    def setText(self, text: str) -> None:  # noqa: N802
        self.text_setzen(text)

    def setPixmap(self, pixmap: QPixmap) -> None:  # noqa: N802
        self.bild_setzen(pixmap)

    def clear(self) -> None:
        self.text_setzen("")

    def einpassen(self) -> None:
        self._zoom = ZOOM_MIN
        self._pan = QPointF(0, 0)
        self.zoomGeaendert.emit(self._zoom)
        self.update()

    def _bild_rechteck(self) -> QRectF:
        if self._pixmap is None or self._pixmap.isNull():
            return QRectF()
        faktor = min(self.width() / self._pixmap.width(), self.height() / self._pixmap.height()) * self._zoom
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

    def wheelEvent(self, event) -> None:  # noqa: N802
        if ist_zoom_rad(event):
            self._zoom_setzen(self._zoom * mausrad_faktor(event), event.position())
        elif self._zoom > ZOOM_MIN:
            delta = event.pixelDelta() if not event.pixelDelta().isNull() else event.angleDelta() / 8
            self._pan += QPointF(delta.x(), delta.y())
            self.update()
        else:
            event.ignore()
            return
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._zoom > ZOOM_MIN:
            self._zieh_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._zieh_start is not None:
            self._pan += event.position() - self._zieh_start
            self._zieh_start = event.position()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._zieh_start = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.einpassen()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#2b2b2b"))
        if self._pixmap is not None and not self._pixmap.isNull():
            painter.drawPixmap(self._bild_rechteck(), self._pixmap, QRectF(self._pixmap.rect()))
        elif self._text:
            painter.setPen(QColor("#aaaaaa"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._text)
