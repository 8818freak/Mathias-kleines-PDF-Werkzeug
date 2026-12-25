"""
DE: Werkzeug "Seiten zuschneiden": Seiten von allen vier Raendern aus um
    ein frei waehlbares physisches Mass beschneiden -- z. B. um einen
    Lochrandstreifen, einen Heftrand oder ungewollten Rand-Inhalt
    praezise zu entfernen. Anders als "Seitenmaß normieren" wird dabei
    NICHT auf eine Zielgroesse skaliert, sondern genau das angegebene
    Mass abgeschnitten; die Ergebnisgroesse ergibt sich daraus und wird
    live in der eingestellten Maßeinheit angezeigt, inkl. Vorschlag des
    naheliegenden Papierformats. Wie bei den anderen Werkzeugen wahlweise
    auf die aktuelle Seite, eine Auswahl oder alle Seiten anwendbar -- die
    Randmasse bleiben dabei ueber einen Seitenwechsel hinweg erhalten,
    damit sich dasselbe feste Mass gezielt auf mehrere Seiten anwenden
    laesst ("im Block").

EN: "Crop pages" tool: trim pages from all four edges by a freely
    chosen physical amount -- e.g. to precisely remove a punch-hole
    strip, a binding margin, or unwanted content near an edge. Unlike
    "Normalize page size", this does NOT scale to a target size but cuts
    away exactly the specified amount; the resulting size follows from
    that and is shown live in the configured measurement unit, including
    a suggestion of the nearest paper format. Like the other tools,
    applicable to the current page, a selection, or all pages -- the
    margins persist across switching pages, so the same fixed amount can
    be applied to several pages on purpose ("in bulk").
"""

from __future__ import annotations

import copy
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import arbeitsordner
from pdfkrams.core.export_dateien import bild_materialisieren
from pdfkrams.core.seitenmass import aktuelle_groesse_mm, einheit_zu_mm, mm_zu_einheit, naheliegendes_format
from pdfkrams.core.rotate import normalisiert
from pdfkrams.core.zuschneiden import seite_raender_erkennen, seite_zuschneiden
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import PageListWidget, vorschau_pixmap
from pdfkrams.gui.widgets.zuschneiden_canvas import ZuschneidenCanvas
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

_VORSCHAU_GROESSE = 1000

_AKTUELLE_SEITE = "Aktuelle Seite"
_AUSGEWAEHLTE_SEITEN = "Ausgewählte Seiten"
_ALLE_SEITEN = "Alle Seiten"


class ZuschneidenToolWidget(QWidget):
    """
    DE: GUI-Seite fuer das Zuschneiden von Seiten an allen vier Raendern.
    EN: GUI page for cropping pages on all four edges.
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste

        # DE: Kanonische Randmasse in mm -- unabhaengig von der gerade
        #     angezeigten Masseinheit UND von der gerade ausgewaehlten
        #     Seite. Bleiben beim Wechsel der aktuellen Seite bewusst
        #     erhalten, damit sich dasselbe feste Mass auf mehrere Seiten
        #     anwenden laesst.
        # EN: Canonical margins in mm -- independent of the currently
        #     displayed measurement unit AND of the currently selected
        #     page. Deliberately preserved when the current page changes,
        #     so the same fixed amount can be applied to several pages.
        self._links_mm = 0.0
        self._oben_mm = 0.0
        self._rechts_mm = 0.0
        self._unten_mm = 0.0
        # DE: Volle physische Groesse der aktuell angezeigten Seite, ohne
        #     jeden Beschnitt -- Referenz fuer die Umrechnung mm <-> Anteil.
        # EN: Full physical size of the currently displayed page, without
        #     any cropping -- reference for converting mm <-> fraction.
        self._breite_mm = 210.0
        self._hoehe_mm = 297.0
        # DE: Sicherheitsabstand der automatischen Randerkennung in mm
        #     (0..3), der um das erkannte Motiv stehen bleibt.
        # EN: Safety margin of the automatic border detection in mm
        #     (0..3), left standing around the detected motif.
        # DE: Seit 2.0 gemerkt (Einstellungen "autorand/…").
        # EN: Remembered since 2.0 (settings "autorand/…").
        self._sicherheit_mm = einstellungen.autorand()["sicherheit_mm"]

        self.liste.itemSelectionChanged.connect(self._auswahl_geaendert)
        self.liste.currentItemChanged.connect(lambda *_: self._auswahl_geaendert())
        einstellungen.masseinheitGeaendert.connect(self._masseinheit_aktualisieren)

        hinweis = QLabel(
            self.tr("Schneidet Seiten von allen vier Rändern aus um ein frei wählbares Maß "
                   "zu -- z. B. um einen Lochrandstreifen oder Heftrand präzise zu "
                   "entfernen. Anders als „Seitenmaß normieren“ wird dabei nicht auf eine "
                   "Zielgröße skaliert, sondern genau das angegebene Maß abgeschnitten. "
                   "Die Linien in der Vorschau lassen sich auch direkt mit der Maus "
                   "ziehen; der abgeschnittene Bereich wird abgedunkelt dargestellt.")
        )
        hinweis.setWordWrap(True)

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
        btn_einpassen.clicked.connect(self._canvas_einpassen)
        zoom_zeile.addWidget(btn_zoom_aus)
        zoom_zeile.addWidget(self._zoom_label)
        zoom_zeile.addWidget(btn_zoom_ein)
        zoom_zeile.addWidget(btn_einpassen)
        zoom_zeile.addStretch(1)

        self._canvas = ZuschneidenCanvas()
        self._canvas.raenderGeaendert.connect(self._raender_von_canvas)
        self._canvas.zoomGeaendert.connect(self._zoom_anzeige_aktualisieren)
        self._canvas.ziehenBegonnen.connect(self.liste.vor_aenderung_sichern)

        self._geltungsbereich = QComboBox()
        self._geltungsbereich.addItem(self.tr(_AKTUELLE_SEITE), _AKTUELLE_SEITE)
        self._geltungsbereich.addItem(self.tr(_AUSGEWAEHLTE_SEITEN), _AUSGEWAEHLTE_SEITEN)
        self._geltungsbereich.addItem(self.tr(_ALLE_SEITEN), _ALLE_SEITEN)

        gruppe = QGroupBox(self.tr("Zuschneiden – anwenden auf:"))
        gruppe_layout = QVBoxLayout(gruppe)
        gruppe_layout.addWidget(self._geltungsbereich)

        raender_zeile1 = QHBoxLayout()
        self._links_feld = self._randfeld(self.tr("Links: "))
        self._rechts_feld = self._randfeld(self.tr("Rechts: "))
        raender_zeile1.addWidget(self._links_feld)
        raender_zeile1.addWidget(self._rechts_feld)
        raender_zeile2 = QHBoxLayout()
        self._oben_feld = self._randfeld(self.tr("Oben: "))
        self._unten_feld = self._randfeld(self.tr("Unten: "))
        raender_zeile2.addWidget(self._oben_feld)
        raender_zeile2.addWidget(self._unten_feld)
        gruppe_layout.addLayout(raender_zeile1)
        gruppe_layout.addLayout(raender_zeile2)

        btn_zuruecksetzen = QPushButton(self.tr("Ränder zurücksetzen"))
        btn_zuruecksetzen.clicked.connect(self._raender_zuruecksetzen)
        gruppe_layout.addWidget(btn_zuruecksetzen)

        # DE: Automatische Randerkennung (seit 2.0): Scannerhintergrund
        #     (schwarz/weiss/gemischt) um kleine Vorlagen erkennen. Fuer die
        #     aktuelle Seite nur ein VORSCHLAG in den vier Feldern; bei
        #     mehreren Seiten erkennt "Anwenden" mit dem Ankreuzfeld
        #     "je Seite" jede Seite einzeln.
        # EN: Automatic border detection (since 2.0): detect scanner
        #     background (black/white/mixed) around small originals. For the
        #     current page only a SUGGESTION in the four fields; for several
        #     pages "Apply" with the "per page" checkbox detects each page
        #     individually.
        auto_gruppe = QGroupBox(self.tr("Ränder automatisch erkennen"))
        auto_layout = QVBoxLayout(auto_gruppe)
        self._sicherheit_feld = QDoubleSpinBox()
        self._sicherheit_feld.setPrefix(self.tr("Sicherheitsabstand: "))
        self._sicherheit_feld.setToolTip(
            self.tr("So viel bleibt an jeder erkannten Kante um das Motiv herum stehen (0 bis 3 mm).")
        )
        self._sicherheit_feld.valueChanged.connect(self._sicherheit_geaendert)
        auto_layout.addWidget(self._sicherheit_feld)
        self._schieflage_feld = QCheckBox(self.tr("Schieflage mit erkennen und geraderücken"))
        self._schieflage_feld.setToolTip(
            self.tr("Misst die Schieflage an den Kanten des Motivs und dreht die Seite gerade "
                    "(wie im Werkzeug „Seiten drehen“), bevor der Rand erkannt wird.")
        )
        auto_layout.addWidget(self._schieflage_feld)
        self._je_seite_feld = QCheckBox(self.tr("Ränder je Seite automatisch (beim Anwenden)"))
        self._je_seite_feld.setToolTip(
            self.tr("Beim „Anwenden“ wird für jede Seite im gewählten Bereich der Rand einzeln "
                    "erkannt, statt die vier Felder oben zu verwenden. Seiten ohne erkennbaren "
                    "Rand bleiben unverändert.")
        )
        self._je_seite_feld.toggled.connect(self._je_seite_umgeschaltet)
        auto_layout.addWidget(self._je_seite_feld)
        self._btn_automatisch = QPushButton(self.tr("Ränder automatisch erkennen"))
        self._btn_automatisch.setToolTip(
            self.tr("Erkennt den Scannerhintergrund (schwarz, weiß oder gemischt) um das Motiv der "
                    "aktuellen Seite und trägt ihn als Vorschlag in die vier Felder ein -- noch "
                    "nicht angewendet. Bei mehreren Seiten im Bereich wird zusätzlich „Ränder je "
                    "Seite automatisch“ eingeschaltet.")
        )
        self._btn_automatisch.clicked.connect(self._automatisch_erkennen)
        auto_layout.addWidget(self._btn_automatisch)
        gruppe_layout.addWidget(auto_gruppe)
        # DE: Gemerkte Ankreuzfelder wiederherstellen, Aenderungen merken.
        # EN: Restore remembered checkboxes, remember changes.
        gemerkt = einstellungen.autorand()
        self._schieflage_feld.setChecked(gemerkt["schieflage"])
        self._je_seite_feld.setChecked(gemerkt["je_seite"])
        self._schieflage_feld.toggled.connect(self._autorand_merken)
        self._je_seite_feld.toggled.connect(self._autorand_merken)
        self._masseinheit_feldformat_setzen(einstellungen.masseinheit())

        self._ergebnis_info = QLabel()
        self._ergebnis_info.setWordWrap(True)
        gruppe_layout.addWidget(self._ergebnis_info)

        self._btn_anwenden = QPushButton(self.tr("Anwenden"))
        self._btn_anwenden.clicked.connect(self._anwenden)
        gruppe_layout.addWidget(self._btn_anwenden)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addLayout(zoom_zeile)
        layout.addWidget(self._canvas, 1)
        layout.addWidget(gruppe)
        layout.addStretch(0)

        self._auswahl_geaendert()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        # DE: Vorschau auch beim Werkzeugwechsel aktualisieren, nicht nur
        #     bei geaenderter Auswahl -- siehe rotate_tool.py fuer die
        #     ausfuehrliche Begruendung (gleiches Muster ueberall). Genau
        #     das war der vom Nutzer gemeldete Fehler: nach Drehen+
        #     Speichern zeigte das Zuschneiden-Werkzeug weiter die alte,
        #     schiefe Seite, bis eine andere Seite ausgewaehlt wurde.
        # EN: Also refresh the preview when switching tools, not just on
        #     selection change -- see rotate_tool.py for the full
        #     rationale (same pattern everywhere). This was exactly the
        #     bug the user reported: after rotating+saving, the crop tool
        #     kept showing the old, skewed page until a different page
        #     was selected.
        super().showEvent(event)
        self._auswahl_geaendert()

    def _randfeld(self, beschriftung: str) -> QDoubleSpinBox:
        feld = QDoubleSpinBox()
        feld.setPrefix(beschriftung)
        feld.valueChanged.connect(self._benutzerdefiniert_geaendert)
        return feld

    # -- Masseinheit / measurement unit ------------------------------------

    def _masseinheit_feldformat_setzen(self, einheit: str) -> None:
        """DE: Nur Dezimalstellen/Schrittweite/Bereich/Suffix der Felder
            setzen -- ohne Werte zu aktualisieren (fuer __init__, bevor
            die Canvas ihren Zustand hat).
        EN: Only set the fields' decimals/step/range/suffix -- without
            refreshing values (for __init__, before the canvas has its
            state)."""
        if einheit == "in":
            dezimalstellen, schritt, maximum = 2, 0.05, 20.0
        else:
            dezimalstellen, schritt, maximum = 1, 0.5, 500.0
        # DE: Sicherheitsabstand: 0..3 mm in der eingestellten Einheit.
        # EN: Safety margin: 0..3 mm in the configured unit.
        self._sicherheit_feld.blockSignals(True)
        self._sicherheit_feld.setDecimals(2 if einheit == "in" else 1)
        self._sicherheit_feld.setSingleStep(0.01 if einheit == "in" else 0.5)
        self._sicherheit_feld.setRange(0.0, round(mm_zu_einheit(3.0, einheit), 2 if einheit == "in" else 1))
        self._sicherheit_feld.setSuffix(f" {einheit}")
        self._sicherheit_feld.setValue(mm_zu_einheit(self._sicherheit_mm, einheit))
        self._sicherheit_feld.blockSignals(False)
        for feld in (self._links_feld, self._oben_feld, self._rechts_feld, self._unten_feld):
            feld.blockSignals(True)
            feld.setDecimals(dezimalstellen)
            feld.setSingleStep(schritt)
            feld.setRange(0.0, maximum)
            feld.setSuffix(f" {einheit}")
            feld.blockSignals(False)

    def _masseinheit_aktualisieren(self, einheit: str) -> None:
        self._masseinheit_feldformat_setzen(einheit)
        self._felder_anzeigen()
        self._ergebnis_anzeigen()

    def _felder_anzeigen(self) -> None:
        """DE: Zahlenfelder aus den kanonischen mm-Werten in der aktuellen
        Masseinheit anzeigen, ohne Signale auszuloesen.
        EN: Display the number fields from the canonical mm values in the
        current measurement unit, without firing signals."""
        einheit = einstellungen.masseinheit()
        for feld, mm_wert in (
            (self._links_feld, self._links_mm), (self._oben_feld, self._oben_mm),
            (self._rechts_feld, self._rechts_mm), (self._unten_feld, self._unten_mm),
        ):
            feld.blockSignals(True)
            feld.setValue(mm_zu_einheit(mm_wert, einheit))
            feld.blockSignals(False)

    def _canvas_anzeigen(self) -> None:
        """DE: Canvas-Rand-Anteile aus den kanonischen mm-Werten und der
        aktuellen Seitengroesse berechnen und anzeigen.
        EN: Compute and display the canvas edge fractions from the
        canonical mm values and the current page size."""
        self._canvas.raender_setzen(
            self._links_mm / self._breite_mm if self._breite_mm else 0.0,
            self._oben_mm / self._hoehe_mm if self._hoehe_mm else 0.0,
            self._rechts_mm / self._breite_mm if self._breite_mm else 0.0,
            self._unten_mm / self._hoehe_mm if self._hoehe_mm else 0.0,
        )

    def _benutzerdefiniert_geaendert(self, _wert: float) -> None:
        einheit = einstellungen.masseinheit()
        self._links_mm = einheit_zu_mm(self._links_feld.value(), einheit)
        self._oben_mm = einheit_zu_mm(self._oben_feld.value(), einheit)
        self._rechts_mm = einheit_zu_mm(self._rechts_feld.value(), einheit)
        self._unten_mm = einheit_zu_mm(self._unten_feld.value(), einheit)
        self._canvas_anzeigen()
        self._ergebnis_anzeigen()

    def _raender_von_canvas(self, links: float, oben: float, rechts: float, unten: float) -> None:
        self._links_mm = links * self._breite_mm
        self._oben_mm = oben * self._hoehe_mm
        self._rechts_mm = rechts * self._breite_mm
        self._unten_mm = unten * self._hoehe_mm
        self._felder_anzeigen()
        self._ergebnis_anzeigen()

    def _sicherheit_geaendert(self, wert: float) -> None:
        self._sicherheit_mm = max(0.0, min(3.0, einheit_zu_mm(wert, einstellungen.masseinheit())))
        self._autorand_merken()

    def _autorand_merken(self, *_args) -> None:
        """DE: Einstellungen der Randerkennung dauerhaft merken.
        EN: Remember the border detection settings permanently."""
        einstellungen.autorand_setzen(self._sicherheit_mm, self._schieflage_feld.isChecked(),
                                      self._je_seite_feld.isChecked())

    def _je_seite_umgeschaltet(self, an: bool) -> None:
        """DE: Bei "je Seite" gelten die vier Felder nicht fuer "Anwenden" --
            sie zeigen dann nur den Vorschlag fuer die aktuelle Seite und
            werden gesperrt, damit keine Verwechslung entsteht.
        EN: With "per page", the four fields don't apply to "Apply" -- they
            then only show the suggestion for the current page and are
            disabled to avoid confusion."""
        for feld in (self._links_feld, self._oben_feld, self._rechts_feld, self._unten_feld):
            feld.setEnabled(not an)

    def _automatisch_erkennen(self) -> None:
        """
        DE: Rand der AKTUELLEN Seite automatisch erkennen und als Vorschlag
            in die vier Felder und die Vorschaulinien uebernehmen (nicht
            anwenden). Mit "Schieflage ..." wird die aktuelle Seite vorher
            geraderueckt (nur `WorkingPage.rotation`, rueckgaengig machbar).
            Umfasst der Geltungsbereich mehrere Seiten, wird zusaetzlich
            "Ränder je Seite automatisch" eingeschaltet -- "Anwenden"
            erkennt dann jede Seite einzeln (eine einzige feste Randangabe
            passt bei Scans kleiner Vorlagen selten auf alle Seiten).

        EN: Automatically detect the border of the CURRENT page and take it
            as a suggestion into the four fields and the preview lines (not
            applied). With "skew ...", the current page is straightened
            first (only `WorkingPage.rotation`, undoable). If the scope
            covers several pages, "per page" is switched on as well --
            "Apply" then detects every page individually (a single fixed
            margin rarely fits all pages for scans of small originals).
        """
        item = self.liste.currentItem()
        if item is None:
            einblenden(
                self, self.tr("Keine Auswahl"), self.tr("Bitte zuerst Seiten in der Liste links auswählen.")
            )
            return
        wp = item.data(Qt.ItemDataRole.UserRole)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            vorschlag = seite_raender_erkennen(wp, self._sicherheit_mm, self._schieflage_feld.isChecked())
        finally:
            QApplication.restoreOverrideCursor()

        gedreht = bool(vorschlag.schieflage)
        if gedreht:
            self.liste.vor_aenderung_sichern()
            wp.rotation = normalisiert(wp.rotation + vorschlag.schieflage)
            self.liste.item_aktualisieren(item)
        if vorschlag.erkannt:
            self._links_mm, self._oben_mm, self._rechts_mm, self._unten_mm = vorschlag.raender()
        # DE: Vorschau neu (Drehung kann sich geaendert haben), Felder und
        #     Linien aus den mm-Werten. EN: Refresh preview (rotation may have
        #     changed), fields and lines from the mm values.
        self._auswahl_geaendert()
        self._felder_anzeigen()

        mehrere = len(self._ziel_elemente()) > 1
        if mehrere:
            self._je_seite_feld.setChecked(True)
        einheit = einstellungen.masseinheit()
        dez = 2 if einheit == "in" else 1
        teile = []
        if gedreht:
            teile.append(self.tr("Schieflage um {0}° korrigiert.").format(f"{vorschlag.schieflage:+.1f}"))
        if vorschlag.erkannt:
            werte = " / ".join(f"{mm_zu_einheit(v, einheit):.{dez}f}" for v in vorschlag.raender())
            teile.append(self.tr("Vorschlag (links / oben / rechts / unten): {0} {1} -- noch nicht "
                                 "angewendet.").format(werte, einheit))
        else:
            teile.append(self.tr("Auf der aktuellen Seite wurde kein Rand erkannt; die Felder bleiben "
                                 "unverändert."))
        if mehrere:
            teile.append(self.tr("„Anwenden“ erkennt die Ränder für jede der {0} Seiten einzeln.").format(
                len(self._ziel_elemente())))
        einblenden(self, self.tr("Ränder erkannt") if vorschlag.erkannt else self.tr("Kein Rand erkannt"),
                " ".join(teile))

    def _raender_zuruecksetzen(self) -> None:
        self._links_mm = self._oben_mm = self._rechts_mm = self._unten_mm = 0.0
        self._felder_anzeigen()
        self._canvas_anzeigen()
        self._ergebnis_anzeigen()

    # -- Geltungsbereich / scope resolution --------------------------------

    def _ziel_elemente(self) -> list[QListWidgetItem]:
        modus = self._geltungsbereich.currentData()
        if modus == _ALLE_SEITEN:
            return [self.liste.item(i) for i in range(self.liste.count())]
        if modus == _AUSGEWAEHLTE_SEITEN:
            gewaehlt = self.liste.selectedItems()
            if gewaehlt:
                return gewaehlt
        aktuell = self.liste.currentItem()
        return [aktuell] if aktuell else []

    # -- Vorschau / preview -------------------------------------------------

    def _auswahl_geaendert(self) -> None:
        # DE: Ueberspringen, wenn nicht sichtbar -- siehe die ausfuehrliche
        #     Begruendung in rotate_tool.py's _auswahl_geaendert(). showEvent()
        #     holt die Vorschau nach, sobald das Werkzeug wieder sichtbar wird.
        # EN: Skip when not visible -- see the detailed rationale in
        #     rotate_tool.py's _auswahl_geaendert(). showEvent() catches the
        #     preview up once the tool becomes visible again.
        if not self.isVisible():
            return
        wp = self.liste.aktuelle_seite()
        if wp is None:
            self._canvas.seite_setzen(None, 0.0, 0.0, 0.0, 0.0)
            self._ergebnis_info.setText("")
            return
        self._breite_mm, self._hoehe_mm = aktuelle_groesse_mm(wp, rand_abschneiden=False)
        pixmap = vorschau_pixmap(wp, _VORSCHAU_GROESSE)
        self._canvas.seite_setzen(
            pixmap,
            self._links_mm / self._breite_mm if self._breite_mm else 0.0,
            self._oben_mm / self._hoehe_mm if self._hoehe_mm else 0.0,
            self._rechts_mm / self._breite_mm if self._breite_mm else 0.0,
            self._unten_mm / self._hoehe_mm if self._hoehe_mm else 0.0,
        )
        self._ergebnis_anzeigen()

    def _canvas_einpassen(self) -> None:
        self._canvas.einpassen()

    def _zoom_anzeige_aktualisieren(self, zoom: float) -> None:
        self._zoom_label.setText(self.tr("{0} %").format(round(zoom * 100)))

    def _ergebnis_anzeigen(self) -> None:
        einheit = einstellungen.masseinheit()
        dezimalstellen = 2 if einheit == "in" else 1
        ziel_breite_mm = max(0.0, self._breite_mm - self._links_mm - self._rechts_mm)
        ziel_hoehe_mm = max(0.0, self._hoehe_mm - self._oben_mm - self._unten_mm)
        b = mm_zu_einheit(ziel_breite_mm, einheit)
        h = mm_zu_einheit(ziel_hoehe_mm, einheit)
        text = self.tr("Ergebnisgröße der aktuellen Seite: {0} × {1} {2}").format(
            f"{b:.{dezimalstellen}f}", f"{h:.{dezimalstellen}f}", einheit
        )
        vorschlag = naheliegendes_format(ziel_breite_mm, ziel_hoehe_mm)
        if vorschlag:
            text += self.tr(" (≈ {0})").format(vorschlag)
        self._ergebnis_info.setText(text)

    # -- Anwenden / apply ----------------------------------------------------

    def _anwenden(self) -> None:
        ziel = self._ziel_elemente()
        if not ziel:
            einblenden(
                self, self.tr("Keine Auswahl"), self.tr("Bitte zuerst Seiten in der Liste links auswählen.")
            )
            return

        links_mm, oben_mm = self._links_mm, self._oben_mm
        rechts_mm, unten_mm = self._rechts_mm, self._unten_mm
        je_seite = self._je_seite_feld.isChecked()
        schieflage = self._schieflage_feld.isChecked()
        sicherheit_mm = self._sicherheit_mm
        arbeits_unterordner = arbeitsordner.pfad() / uuid.uuid4().hex
        zugeschnitten = 0
        ohne_rand = 0

        anzeige = Fortschrittsanzeige(self, self.tr("Seiten werden zugeschnitten …"), len(ziel))
        try:
            with self.liste.stapelverarbeitung():
                for i, item in enumerate(ziel, start=1):
                    wp = item.data(Qt.ItemDataRole.UserRole)
                    if je_seite:
                        # DE: Jede Seite einzeln erkennen; ggf. vorher gerade-
                        #     ruecken. Ohne erkennbaren Rand bleibt die Seite
                        #     unberuehrt (hoechstens geraderueckt).
                        # EN: Detect every page individually; straighten first
                        #     if requested. Without a detectable border the
                        #     page stays untouched (at most straightened).
                        vorschlag = seite_raender_erkennen(wp, sicherheit_mm, schieflage)
                        seite = wp
                        if vorschlag.schieflage:
                            seite = copy.copy(wp)
                            seite.rotation = normalisiert(wp.rotation + vorschlag.schieflage)
                        if not vorschlag.erkannt:
                            ohne_rand += 1
                            if seite is not wp:
                                wp.rotation = seite.rotation
                                self.liste.item_aktualisieren(item)
                            anzeige.callback(i, len(ziel))
                            continue
                        bild, dpi = seite_zuschneiden(seite, *vorschlag.raender())
                    else:
                        bild, dpi = seite_zuschneiden(wp, links_mm, oben_mm, rechts_mm, unten_mm)
                    source = bild_materialisieren(bild, dpi, arbeits_unterordner, f"zugeschnitten_{uuid.uuid4().hex[:8]}")
                    self.liste.ersetzen(item, [source])
                    zugeschnitten += 1
                    anzeige.callback(i, len(ziel))
        except Abgebrochen:
            return
        finally:
            anzeige.schliessen()

        # DE: Aktuelle Seite je nach Einstellung weiterruecken (nicht bei
        #     "Alle Seiten"); die Markierung bleibt erhalten.
        # EN: Move the current page on per setting (not for "All pages");
        #     the selection is kept.
        if self._geltungsbereich.currentData() != _ALLE_SEITEN:
            self.liste.weiterspringen("zuschneiden")
        self._auswahl_geaendert()
        text = self.tr("{0} Seite(n) zugeschnitten.").format(zugeschnitten)
        if ohne_rand:
            text += " " + self.tr("Bei {0} Seite(n) wurde kein Rand erkannt (unverändert).").format(ohne_rand)
        einblenden(self, self.tr("Fertig"), text)
