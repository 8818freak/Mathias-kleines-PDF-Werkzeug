"""
DE: Werkzeug "Texterkennung (OCR)": legt auf gescannte Seiten eine
    unsichtbare Textebene, damit sie sich in Acrobat & Co. durchsuchen,
    markieren und kopieren lassen. Erkannt wird mit Bordmitteln des
    Betriebssystems (macOS: Apple Vision, Windows: Windows-OCR, Linux:
    ein installiertes Tesseract), siehe core/ocr.py. Das Seitenbild bleibt
    unveraendert; Drehung/Spiegelung/Schwaerzung werden dabei eingebrannt
    (Schwaerzungen VOR der Erkennung), Stempel/Links/Lesezeichen bleiben
    an der Seite. Jede Seite wird 1:1 ersetzt, der ganze Lauf ist EIN
    Rueckgaengig-Schritt.

    Seiten mit vorhandenem Text:
      - sichtbarer Text (z. B. aus Word erzeugte PDF): immer uebersprungen
        -- eine zweite, unsichtbare Ebene wuerde nur doppelte Treffer
        liefern;
      - nur unsichtbarer Text (fruehere Texterkennung): Nachfrage
        "Ueberspringen / Neu erkennen / Abbrechen"; "Neu erkennen" ersetzt
        die alte Ebene (wird vorher entfernt, kein Doppeltext).

EN: "Text recognition (OCR)" tool: puts an invisible text layer onto
    scanned pages so they become searchable, selectable and copyable in
    Acrobat & co. Recognition uses the operating system's built-in means
    (macOS: Apple Vision, Windows: Windows OCR, Linux: an installed
    Tesseract), see core/ocr.py. The page image stays unchanged;
    rotation/mirroring/redaction get burned in (redactions BEFORE
    recognition), stamps/links/bookmarks stay with the page. Each page is
    replaced 1:1, the whole run is ONE undo step.

    Pages with existing text:
      - visible text (e.g. a PDF created from Word): always skipped -- a
        second, invisible layer would only produce duplicate hits;
      - invisible text only (earlier text recognition): asks "Skip /
        Recognize again / Cancel"; "Recognize again" replaces the old layer
        (removed first, no duplicate text).
"""

from __future__ import annotations

import copy
import threading

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGroupBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import ocr
from pdfkrams.core.textebene import seite_mit_textebene, textebene_art
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.page_list import PageListWidget

_ALLE_SEITEN = "Alle Seiten"
_AUSGEWAEHLTE_SEITEN = "Ausgewählte Seiten"

# DE: Antworten der Nachfrage bei vorhandener (unsichtbarer) Textebene.
# EN: Answers of the question about an existing (invisible) text layer.
UEBERSPRINGEN = "ueberspringen"
NEU_ERKENNEN = "neu"
ABBRECHEN = "abbrechen"


def sprachname(code: str) -> str:
    """DE: Anzeigename einer Sprache in ihrer eigenen Sprache (z. B. "Deutsch (de-DE)").
    EN: Display name of a language in its own language (e.g. "Deutsch (de-DE)")."""
    name = QLocale(code.replace("-", "_")).nativeLanguageName()
    if not name or QLocale(code.replace("-", "_")).language() == QLocale.Language.C:
        return code
    return f"{name[:1].upper()}{name[1:]} ({code})"


class TexterkennungToolWidget(QWidget):
    """
    DE: GUI-Seite fuer die Texterkennung ganzer Seiten.
    EN: GUI page for text recognition of whole pages.
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        verfuegbar, info = ocr.verfuegbar()

        hinweis = QLabel(self.tr(
            "Legt auf gescannte Seiten eine unsichtbare Textebene: Das Seitenbild bleibt "
            "unverändert, aber der Text lässt sich danach in Acrobat und anderen Programmen "
            "durchsuchen, markieren und kopieren. Erkannt wird mit den Bordmitteln des "
            "Betriebssystems, ganz ohne Internet. Geschwärzte Stellen werden vorher "
            "unwiderruflich entfernt und tauchen nie im Text auf."))
        hinweis.setWordWrap(True)

        self._status = QLabel()
        self._status.setWordWrap(True)
        if verfuegbar:
            self._status.setText(self.tr("Texterkennung: {0}").format(info))
        else:
            self._status.setText(self.tr("Texterkennung ist auf diesem Rechner nicht verfügbar: {0}").format(info))
            self._status.setStyleSheet("color: #b00020;")

        self._geltungsbereich = QComboBox()
        self._geltungsbereich.addItem(self.tr(_ALLE_SEITEN), _ALLE_SEITEN)
        self._geltungsbereich.addItem(self.tr(_AUSGEWAEHLTE_SEITEN), _AUSGEWAEHLTE_SEITEN)

        self._sprachliste = QListWidget()
        self._sprachliste.setToolTip(self.tr(
            "Sprachen der Vorlage ankreuzen – die erste angekreuzte hat Vorrang. "
            "Unter Windows wird nur die erste verwendet."))
        gemerkt = einstellungen.ocr_sprachen()
        codes = ocr.sprachen()
        # DE: Gemerkte zuerst (in ihrer Reihenfolge), dann der Rest.
        # EN: Remembered ones first (in their order), then the rest.
        reihenfolge = [c for c in gemerkt if c in codes] + [c for c in codes if c not in gemerkt]
        for code in reihenfolge:
            eintrag = QListWidgetItem(sprachname(code))
            eintrag.setData(Qt.ItemDataRole.UserRole, code)
            eintrag.setFlags(eintrag.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            eintrag.setCheckState(Qt.CheckState.Checked if code in gemerkt else Qt.CheckState.Unchecked)
            self._sprachliste.addItem(eintrag)
        self._sprachliste.itemChanged.connect(self._sprachen_merken)

        gruppe = QGroupBox(self.tr("Texterkennung – anwenden auf:"))
        gruppe_layout = QVBoxLayout(gruppe)
        gruppe_layout.addWidget(self._geltungsbereich)
        gruppe_layout.addWidget(QLabel(self.tr("Sprachen der Vorlage:")))
        gruppe_layout.addWidget(self._sprachliste, 1)

        self._btn_start = QPushButton(self.tr("Text erkennen"))
        self._btn_start.clicked.connect(self._starten)
        self._btn_start.setEnabled(verfuegbar)
        gruppe_layout.addWidget(self._btn_start)

        layout = QVBoxLayout(self)
        layout.addWidget(hinweis)
        layout.addWidget(self._status)
        layout.addWidget(gruppe, 1)

    # -- Sprachen / languages --------------------------------------------------

    def gewaehlte_sprachen(self) -> list[str]:
        """DE: Angekreuzte Sprachen in Listenreihenfolge.
        EN: Checked languages in list order."""
        return [self._sprachliste.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self._sprachliste.count())
                if self._sprachliste.item(i).checkState() == Qt.CheckState.Checked]

    def _sprachen_merken(self, *_args) -> None:
        gewaehlt = self.gewaehlte_sprachen()
        if gewaehlt:
            einstellungen.ocr_sprachen_setzen(gewaehlt)

    # -- Ablauf / flow -----------------------------------------------------------

    def _ziel_elemente(self) -> list[QListWidgetItem]:
        if self._geltungsbereich.currentData() == _AUSGEWAEHLTE_SEITEN:
            return list(self.liste.selectedItems())
        return [self.liste.item(i) for i in range(self.liste.count())]

    def _vorhandene_abfragen(self, anzahl: int) -> str:
        """DE: Nachfrage bei Seiten mit schon vorhandener unsichtbarer
            Textebene -- eigene Methode, damit Tests sie ersetzen koennen.
            Liefert UEBERSPRINGEN, NEU_ERKENNEN oder ABBRECHEN.
        EN: Question for pages that already have an invisible text layer --
            its own method so tests can replace it. Returns UEBERSPRINGEN,
            NEU_ERKENNEN or ABBRECHEN."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(self.tr("Schon erkannt"))
        box.setText(self.tr(
            "{0} der gewählten Seiten haben schon eine unsichtbare Textebene "
            "(vermutlich von einer früheren Texterkennung).").format(anzahl))
        box.setInformativeText(self.tr(
            "Überspringen lässt sie unverändert. Neu erkennen ersetzt die alte Textebene."))
        btn_ueber = box.addButton(self.tr("Überspringen"), QMessageBox.ButtonRole.AcceptRole)
        btn_neu = box.addButton(self.tr("Neu erkennen"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(self.tr("Abbrechen"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_ueber)
        box.exec()
        geklickt = box.clickedButton()
        if geklickt is btn_ueber:
            return UEBERSPRINGEN
        if geklickt is btn_neu:
            return NEU_ERKENNEN
        return ABBRECHEN

    def _starten(self) -> None:
        ok, info = ocr.verfuegbar()
        if not ok:
            QMessageBox.warning(self, self.tr("Texterkennung"), info)
            return
        ziel = self._ziel_elemente()
        if not ziel:
            einblenden(
                self, self.tr("Keine Auswahl"), self.tr("Bitte zuerst Seiten in der Liste links auswählen."))
            return
        sprachen = self.gewaehlte_sprachen()
        if not sprachen:
            einblenden(self, self.tr("Texterkennung"),
                                    self.tr("Bitte mindestens eine Sprache ankreuzen."))
            return

        # DE: Vorhandenen Text zaehlen und ALLE Fragen VOR der Fortschritts-
        #     anzeige stellen (Lektion 1). Werkzeuge merken sich WorkingPages,
        #     nie Items (Rueckgaengig baut die Liste neu).
        # EN: Count existing text and ask ALL questions BEFORE the progress
        #     display (lesson 1). Tools remember WorkingPages, never items
        #     (undo rebuilds the list).
        seiten = [item.data(Qt.ItemDataRole.UserRole) for item in ziel]
        arten = [textebene_art(wp.source) for wp in seiten]
        sichtbar = arten.count("sichtbar")
        unsichtbar = arten.count("unsichtbar")
        neu_erkennen = False
        if unsichtbar:
            antwort = self._vorhandene_abfragen(unsichtbar)
            if antwort == ABBRECHEN:
                return
            neu_erkennen = antwort == NEU_ERKENNEN
        auftrag = [wp for wp, art in zip(seiten, arten)
                   if art == "" or (art == "unsichtbar" and neu_erkennen)]
        if not auftrag:
            einblenden(self, self.tr("Texterkennung"),
                                    self.tr("Alle gewählten Seiten haben schon Text – nichts zu tun."))
            return

        anzeige = Fortschrittsanzeige(self, self.tr("Text wird erkannt …"), len(auftrag))
        erledigt = 0
        fehler: str | None = None
        abgebrochen = False

        def im_hintergrund(funktion):
            """DE: Erkennung im Thread, Oberflaeche bleibt bedienbar (Lektion 2).
            EN: Recognition in a thread, interface stays responsive (lesson 2)."""
            ergebnis: dict = {}

            def lauf() -> None:
                try:
                    ergebnis["wert"] = funktion()
                except BaseException as exc:  # noqa: BLE001
                    ergebnis["fehler"] = exc

            faden = threading.Thread(target=lauf, daemon=True)
            faden.start()
            while faden.is_alive():
                anzeige.callback(erledigt, len(auftrag))  # DE: wirft Abgebrochen / EN: raises Abgebrochen
                faden.join(0.05)
            if "fehler" in ergebnis:
                raise ergebnis["fehler"]
            return ergebnis.get("wert")

        try:
            with self.liste.stapelverarbeitung():
                for wp in auftrag:
                    items = self.liste.items_fuer([wp])
                    if not items:
                        continue
                    neue_quelle = seite_mit_textebene(wp, sprachen, alte_textebene_ersetzen=True,
                                                      ausfuehren=im_hintergrund)
                    zeile = self.liste.row(items[0])
                    self.liste.mehrere_ersetzen([items[0]], [neue_quelle])
                    if wp.split is not None:
                        # DE: Teilung bezieht sich auf die angezeigte Seite, die
                        #     unveraendert aussieht -> auf die neue Seite uebernehmen.
                        # EN: The split refers to the displayed page, which looks
                        #     unchanged -> carry it over to the new page.
                        neu_item = self.liste.item(zeile)
                        neu_wp = neu_item.data(Qt.ItemDataRole.UserRole)
                        neu_wp.split = copy.deepcopy(wp.split)
                        self.liste.item_aktualisieren(neu_item)
                    erledigt += 1
                    anzeige.callback(erledigt, len(auftrag))
        except Abgebrochen:
            abgebrochen = True
        except ocr.OcrFehler as exc:
            fehler = str(exc)
        except Exception as exc:  # noqa: BLE001 -- DE: Meldung statt Absturz / EN: message instead of crash
            fehler = f"{type(exc).__name__}: {exc}"
        finally:
            anzeige.schliessen()
        QApplication.processEvents()

        # DE: Meldungen erst NACH dem Schliessen der Fortschrittsanzeige (Lektion 1).
        # EN: Messages only AFTER closing the progress display (lesson 1).
        if fehler:
            QMessageBox.warning(self, self.tr("Texterkennung"),
                                self.tr("Die Texterkennung ist fehlgeschlagen:\n{0}").format(fehler))
            if not erledigt:
                return
        if abgebrochen and not erledigt:
            return
        teile = [self.tr("{0} Seite(n) mit Textebene versehen.").format(erledigt)]
        if sichtbar:
            teile.append(self.tr("{0} Seite(n) mit sichtbarem Text wurden übersprungen.").format(sichtbar))
        if unsichtbar and not neu_erkennen:
            teile.append(self.tr("{0} schon erkannte Seite(n) wurden übersprungen.").format(unsichtbar))
        einblenden(self, self.tr("Fertig"), "\n".join(teile))
