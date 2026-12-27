"""
DE: Hauptfenster der Anwendung. Drei Spalten: links die Werkzeug-Auswahl,
    in der Mitte die gemeinsame Dateiliste (gilt fuer alle Werkzeuge --
    einmal laden, mit mehreren Werkzeugen nacheinander bearbeiten), rechts
    die Steuerung des jeweils aktiven Werkzeugs. Neue Werkzeuge werden ueber
    _WERKZEUGE registriert -- fertige bekommen eine echte Klasse, kuenftige
    vorerst None (werden dann als "bald verfuegbar" angezeigt).

    Dazu ein normales Menü (Datei/Bearbeiten) mit den ueblichen
    Systembefehlen -- Oeffnen, Speichern, Speichern unter, Rueckgaengig,
    Wiederholen -- inklusive der ueblichen Tastenkuerzel (Cmd+O, Cmd+S,
    Cmd+Z, …), die unter macOS automatisch im nativen Menu greifen.

EN: Main application window. Three columns: tool selection on the left, the
    shared file list in the middle (applies to every tool -- load once,
    work through several tools one after another), the active tool's
    controls on the right. New tools are registered via _WERKZEUGE --
    finished ones get a real class, upcoming ones get None for now (shown
    as "coming soon").

    Plus a normal menu (File/Edit) with the usual system commands -- Open,
    Save, Save As, Undo, Redo -- including the usual keyboard shortcuts
    (Cmd+O, Cmd+S, Cmd+Z, …), which automatically work via the native menu
    on macOS.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QWidget,
)

from pdfkrams.core.combine import export_pdf
from pdfkrams.core.dokumenteigenschaften import lesen as dokumenteigenschaften_lesen
from pdfkrams.core.document import datei_aufschluesseln
from pdfkrams.core.update_check import neueste_version_pruefen
from pdfkrams import kontakt
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.einstellungen_dialog import EinstellungenDialog
from pdfkrams.gui.hilfe_fenster import HilfeFenster
from pdfkrams.gui.tools.bildbereinigung_tool import BildbereinigungToolWidget
from pdfkrams.gui.tools.combine_tool import CombineToolWidget
from pdfkrams.gui.tools.heftseiten_tool import HeftseitenToolWidget
from pdfkrams.gui.tools.leerseiten_tool import LeerseitenToolWidget
from pdfkrams.gui.tools.lesezeichen_tool import LesezeichenToolWidget
from pdfkrams.gui.tools.eigenschaften_tool import EigenschaftenToolWidget
from pdfkrams.gui.tools.metadaten_tool import MetadatenToolWidget
from pdfkrams.gui.tools.nummerieren_tool import NummerierenToolWidget
from pdfkrams.gui.tools.passwortschutz_tool import PasswortschutzToolWidget
from pdfkrams.gui.tools.pdf_zu_bildern_tool import PdfZuBildernToolWidget
from pdfkrams.gui.tools.reparatur_tool import ReparaturToolWidget
from pdfkrams.gui.tools.rotate_tool import RotateToolWidget
from pdfkrams.gui.tools.schwaerzung_tool import SchwaerzungToolWidget
from pdfkrams.gui.tools.seitenbeschriftung_tool import SeitenbeschriftungToolWidget
from pdfkrams.gui.tools.seitenmass_tool import SeitenmassToolWidget
from pdfkrams.gui.tools.split_tool import SplitToolWidget
from pdfkrams.gui.tools.verkleinern_tool import VerkleinernToolWidget
from pdfkrams.gui.tools.verlustfrei_tool import VerlustfreiToolWidget
from pdfkrams.gui.tools.textschicht_tool import TextschichtToolWidget
from pdfkrams.gui.tools.zuschneiden_tool import ZuschneidenToolWidget
from pdfkrams.gui.tools.zusammenfuegen_tool import ZusammenfuegenToolWidget
from pdfkrams.gui.widgets.betrachter import BetrachterFenster, BetrachterToolWidget
from pdfkrams.gui.tools.stempel_tool import StempelToolWidget
from pdfkrams.gui.tools.texterkennung_tool import TexterkennungToolWidget
from pdfkrams.gui.tools.verzeichnis_tool import VerzeichnisToolWidget
from pdfkrams.gui.widgets.datei_dialoge import speichern_dialog
from pdfkrams.gui.widgets.file_tool_base import DateiListenPanel
from pdfkrams.gui.widgets.fortschritt import Abgebrochen, Fortschrittsanzeige
from pdfkrams.gui.widgets.hintergrund import im_hintergrund_ausfuehren, im_hintergrund_still_ausfuehren
from pdfkrams.gui.widgets.page_list import PageListWidget, basis_pixmap
from pdfkrams.gui.widgets import sicherheit_speichern
from pdfkrams.info import ANBIETER, AUTOR, VERSION, WEBSITE, copyright_zeile, voller_programmname
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

# DE: Logo des Anbieters (Telefonanleitungen.de) -- im Ueber-Dialog
#     gezeigt, damit direkt erkennbar ist, wer dieses Programm
#     bereitstellt. Gebuendelter Pfad, siehe build_mac.sh/
#     build_windows.bat (--add-data fuer pdfkrams/logo).
# EN: Provider's logo (Telefonanleitungen.de) -- shown in the About
#     dialog, so it's immediately visible who provides this program.
#     Bundled path, see build_mac.sh/build_windows.bat (--add-data for
#     pdfkrams/logo).
from pdfkrams.ressourcen import ressource  # noqa: E402

_LOGO_PFAD = ressource("logo", "telefonanleitungen.png")

# DE: Reihenfolge und Beschriftung der Werkzeuge in der Seitenleiste.
#     None = noch nicht implementiert, wird als Platzhalter angezeigt.
#     Jede Klasse muss (liste: PageListWidget, parent=None) entgegennehmen.
# EN: Order and label of tools in the sidebar.
#     None = not implemented yet, shown as a placeholder.
#     Every class must accept (liste: PageListWidget, parent=None).
_WERKZEUGE: list[tuple[str, type[QWidget] | None]] = [
    # DE: Betrachter bewusst ZUERST -- normales Ansehen ist der haeufigste
    #     Einstieg; zusaetzlich als eigenes Fenster (Ansicht-Menue).
    # EN: Viewer deliberately FIRST -- plain viewing is the most common
    #     entry point; also available as a separate window (View menu).
    ("PDF-Betrachter", BetrachterToolWidget),
    ("PDF erstellen", CombineToolWidget),
    ("Seiten drehen", RotateToolWidget),
    ("Seiten zerteilen", SplitToolWidget),
    ("Heftseiten teilen und neu sortieren", HeftseitenToolWidget),
    ("Seiten zusammenfügen", ZusammenfuegenToolWidget),
    ("Seiten zuschneiden", ZuschneidenToolWidget),
    ("Seitenreihenfolge ändern", NummerierenToolWidget),
    ("Seiten benennen", SeitenbeschriftungToolWidget),
    ("Seitenzahlen und Stempel", StempelToolWidget),
    ("Bildbereinigung", BildbereinigungToolWidget),
    ("Seiten entfernen", LeerseitenToolWidget),
    ("Seitenmaß normieren", SeitenmassToolWidget),
    ("Lesezeichen setzen", LesezeichenToolWidget),
    ("Texterkennung (OCR)", TexterkennungToolWidget),
    ("Verzeichniseditor", VerzeichnisToolWidget),
    ("Text und Bilder Schwärzen", SchwaerzungToolWidget),
    ("PDF in Bilder und PDFs zerteilen", PdfZuBildernToolWidget),
    ("PDF verkleinern & PDF/A", VerkleinernToolWidget),
    # DE: Seit 2.1: arbeiten auf Dateien/Ordnern (Stapel), nicht auf der Seitenliste.
    # EN: Since 2.1: work on files/folders (batch), not on the page list.
    ("Verlustfrei verkleinern (JBIG2)", VerlustfreiToolWidget),
    ("Textschicht übertragen", TextschichtToolWidget),
    ("PDF reparieren & entsperren", ReparaturToolWidget),
    ("Passwortschutz", PasswortschutzToolWidget),
    ("Metadaten bearbeiten", MetadatenToolWidget),
    ("Dokumenteigenschaften", EigenschaftenToolWidget),
]


# DE: Hauptkuerzel je Werkzeug (Qt-Schreibweise: Ctrl = Befehl auf dem Mac,
#     Alt = Wahl). Wo Adobe Acrobat (Mac) fuer dieselbe Funktion je ein
#     Kuerzel hatte, wird es verwendet; sonst ein eigenes, merkbares mit
#     Befehl-Wahl (⌥⌘) + Anfangsbuchstabe. Vermieden: macOS-Systemkuerzel
#     (⌥⌘D Dock, ⌥⌘H, ⌥⌘M, ⌥⌘W, ⌥⌘Q, ⌥⌘Esc) und Buchstaben, die unter
#     Windows mit Strg+Alt = AltGr Sonderzeichen ergeben (Q @, E €, M µ,
#     Ziffern). Die ersten neun Werkzeuge behalten Befehl-1 … 9 zusaetzlich.
#     Quelle steht in der Kuerzeltabelle der Hilfe.
# EN: Main shortcut per tool (Qt notation: Ctrl = Command on the Mac, Alt =
#     Option). Where Adobe Acrobat (Mac) ever had a shortcut for the same
#     function it is used; otherwise an own memorable one with Cmd-Option +
#     initial letter. Avoided: macOS system shortcuts and letters that give
#     special characters with Ctrl+Alt = AltGr on Windows. The first nine
#     tools additionally keep Cmd-1 … 9.
WERKZEUG_KUERZEL: dict[str, str] = {
    "Seiten drehen": "Ctrl+Shift+R",           # Acrobat bis XI: Seiten drehen
    "Seiten zuschneiden": "Ctrl+Shift+T",      # Acrobat bis XI: Seiten beschneiden
    "Lesezeichen setzen": "Ctrl+B",            # Acrobat: Neues Lesezeichen
    "Dokumenteigenschaften": "Ctrl+D",         # Acrobat: Dokumenteigenschaften
    "Seitenzahlen und Stempel": "Ctrl+Alt+Z",  # eigenes (Zahlen)
    "Bildbereinigung": "Ctrl+Alt+G",           # eigenes (Grafik)
    "Seiten entfernen": "Ctrl+Alt+X",          # eigenes (⇧⌘D = markierte Seiten loeschen)
    "Seitenmaß normieren": "Ctrl+Alt+N",       # eigenes (Normieren)
    "Texterkennung (OCR)": "Ctrl+Alt+O",       # eigenes (OCR)
    "Verzeichniseditor": "Ctrl+Alt+V",         # eigenes (Verzeichnis)
    "Text und Bilder Schwärzen": "Ctrl+Alt+S", # eigenes (Schwaerzen)
    "PDF in Bilder und PDFs zerteilen": "Ctrl+Alt+J",  # eigenes (JPEG)
    "PDF verkleinern & PDF/A": "Ctrl+Alt+K",   # eigenes (Kleiner)
    "Verlustfrei verkleinern (JBIG2)": "Ctrl+Alt+U",  # eigenes (Umpacken)
    "Textschicht übertragen": "Ctrl+Alt+T",    # eigenes (Text)
    "PDF reparieren & entsperren": "Ctrl+Alt+R",  # eigenes (Reparieren)
    "Passwortschutz": "Ctrl+Alt+P",            # eigenes (Passwort)
    "Metadaten bearbeiten": "Ctrl+Alt+I",      # eigenes (Info)
}


def werkzeug_kuerzel(i: int, name: str) -> list[QKeySequence]:
    """DE: Kuerzel eines Werkzeugs, Hauptkuerzel zuerst (das zeigt das Menue),
        Befehl-1 … 9 fuer die ersten neun zusaetzlich.
    EN: Shortcuts of a tool, main one first (shown in the menu), Cmd-1 … 9
        for the first nine additionally."""
    liste = []
    if name in WERKZEUG_KUERZEL:
        liste.append(QKeySequence(WERKZEUG_KUERZEL[name]))
    if i < 9:
        liste.append(QKeySequence(f"Ctrl+{i + 1}"))
    return liste


class _WerkzeugStack(QStackedWidget):
    """
    DE: QStackedWidget berechnet seine Mindestgroesse standardmaessig aus
        dem GROESSTEN aller enthaltenen Werkzeuge -- auch der gerade
        unsichtbaren. Ein einziges besonders breites Werkzeug (z. B. eine
        Zeile mit mehreren Kontrollkaestchen ohne Zeilenumbruch) blockiert
        dadurch den Splitter zwischen Dateiliste und Werkzeugbereich fuer
        ALLE Werkzeuge, nicht nur fuer sich selbst -- genau das hat der
        Nutzer als "Verschieben der Spaltenbreite geht nicht" gemeldet.
        Diese Unterklasse berichtet stattdessen nur die Groesse des
        AKTUELL sichtbaren Werkzeugs.
    EN: QStackedWidget computes its minimum size from the LARGEST of all
        contained tools by default -- even ones currently invisible. One
        single especially wide tool (e.g. a row of several checkboxes
        with no line wrap) therefore blocks the splitter between the
        file list and the tool area for ALL tools, not just itself --
        exactly what the user reported as "moving the column width
        doesn't work". This subclass instead reports only the size of
        the CURRENTLY visible tool.
    """

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt-Namenskonvention)
        aktuell = self.currentWidget()
        return aktuell.sizeHint() if aktuell is not None else super().sizeHint()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt-Namenskonvention)
        aktuell = self.currentWidget()
        return aktuell.minimumSizeHint() if aktuell is not None else super().minimumSizeHint()


def _platzhalter(name: str) -> QWidget:
    """DE: Hinweisseite fuer ein noch nicht gebautes Werkzeug.
    EN: Placeholder page for a tool that hasn't been built yet."""
    text = QCoreApplication.translate("MainWindow", "„{0}“ kommt in einem der nächsten Schritte.").format(name)
    label = QLabel(text)
    label.setStyleSheet("color: gray; padding: 24px;")
    return label


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(voller_programmname())
        self.resize(1300, 750)

        self._letzter_pdf_pfad: Path | None = None
        self._hilfe_fenster: HilfeFenster | None = None
        self._betrachter_fenster: BetrachterFenster | None = None
        # DE: Ob es seit dem letzten erfolgreichen Speichern (bzw. seit dem
        #     Start/letzten "Datei schliessen") Aenderungen an der Liste
        #     gab -- fuer die Rueckfrage bei "Datei schliessen" und beim
        #     Beenden der App (siehe _als_ungespeichert_markieren,
        #     _datei_schliessen, closeEvent).
        # EN: Whether there have been changes to the list since the last
        #     successful save (resp. since startup/the last "Close file")
        #     -- for the confirmation prompt on "Close file" and on
        #     quitting the app (see _als_ungespeichert_markieren,
        #     _datei_schliessen, closeEvent).
        self._ungespeicherte_aenderungen = False

        self._dateiliste_panel = DateiListenPanel()
        self._liste: PageListWidget = self._dateiliste_panel.liste
        self._dateiliste_panel.einzelneDateiGeoeffnet.connect(self._dokument_geoeffnet)
        self._dateiliste_panel.andereDateienHinzugefuegt.connect(self._speicherziel_verwerfen)
        self._dateiliste_panel.erstePdfMehrererDateien.connect(self._ansicht_der_ersten_datei)
        self._liste.geaendert.connect(self._als_ungespeichert_markieren)
        self._liste.seiteGeaendert.connect(lambda _item: self._als_ungespeichert_markieren())
        self._liste.eigenschaftenGeaendert.connect(self._als_ungespeichert_markieren)
        self._liste.alsExportiertMarkiert.connect(self._exportziel_uebernehmen)

        self._seitenleiste = QListWidget()
        self._werkzeuge = _WerkzeugStack()

        for name, widget_klasse in _WERKZEUGE:
            # DE: self.tr(name) statt eines literalen Strings -- pyside6-lupdate
            #     kann das nicht automatisch extrahieren, da `name` eine
            #     Variable ist; die Uebersetzungen fuer diese neun Namen
            #     werden von Hand in der .ts-Datei ergaenzt (siehe
            #     uebersetzungen/README bzw. Kommentar dort).
            # EN: self.tr(name) instead of a literal string -- pyside6-lupdate
            #     can't auto-extract this since `name` is a variable; the
            #     translations for these nine names are added by hand to
            #     the .ts file (see uebersetzungen/README resp. the
            #     comment there).
            self._seitenleiste.addItem(self.tr(name))
            # DE: Alle Kuerzel des Werkzeugs als Tooltip an der Werkzeugliste.
            # EN: All of the tool's shortcuts as a tooltip on the tool list.
            zeile = self._seitenleiste.count() - 1
            kuerzel = " / ".join(k.toString(QKeySequence.SequenceFormat.NativeText)
                                 for k in werkzeug_kuerzel(zeile, name))
            if kuerzel:
                self._seitenleiste.item(zeile).setToolTip(f"{self.tr(name)}  ({kuerzel})")
            self._werkzeuge.addWidget(widget_klasse(self._liste) if widget_klasse else _platzhalter(name))

        self._seitenleiste.currentRowChanged.connect(self._werkzeuge.setCurrentIndex)
        # DE: Qt merkt von selbst nicht, dass sich minimumSizeHint() durch
        #     den Wechsel des sichtbaren Werkzeugs geaendert hat (siehe
        #     _WerkzeugStack) -- updateGeometry() stoesst die Neuberechnung
        #     im Splitter darueber an.
        # EN: Qt doesn't notice on its own that minimumSizeHint() changed
        #     because the visible tool changed (see _WerkzeugStack) --
        #     updateGeometry() triggers the splitter's recalculation above it.
        self._werkzeuge.currentChanged.connect(lambda _i: self._werkzeuge.updateGeometry())
        self._seitenleiste.setCurrentRow(0)
        self._seitenleiste.setFixedWidth(180)

        splitter = QSplitter()
        splitter.addWidget(self._seitenleiste)
        splitter.addWidget(self._dateiliste_panel)
        splitter.addWidget(self._werkzeuge)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 2)
        # DE: Breitere Griffflaeche -- der Standard (1 px) ist auf macOS
        #     kaum zu treffen, was den Eindruck erweckt, die mittlere
        #     Spalte (Dateiliste) liesse sich gar nicht in der Breite
        #     anpassen. setChildrenCollapsible(False) verhindert zudem,
        #     dass ein zu weiter Zug eine Spalte versehentlich auf 0 px
        #     zusammenschiebt.
        # EN: Wider grab area -- the default (1 px) is hard to hit on
        #     macOS, which gives the impression that the middle column
        #     (file list) can't be resized at all. setChildrenCollapsible
        #     (False) also prevents an over-eager drag from accidentally
        #     collapsing a column to 0 px.
        splitter.setHandleWidth(6)
        splitter.setChildrenCollapsible(False)
        gemerkte_groessen = einstellungen.splitter_groessen()
        if gemerkte_groessen and len(gemerkte_groessen) == 3:
            splitter.setSizes(gemerkte_groessen)
        splitter.splitterMoved.connect(lambda *_: einstellungen.splitter_groessen_setzen(splitter.sizes()))

        self._splitter = splitter
        self._seitenleiste.setVisible(einstellungen.werkzeugliste_sichtbar())

        self.setCentralWidget(splitter)
        self._menu_erstellen()
        # DE: currentChanged feuert nur bei einem WECHSEL -- fuer das
        #     anfaenglich sichtbare (erste) Werkzeug einmal von Hand
        #     anstossen, sonst fehlten dessen Aktionen im Bearbeiten-Menu
        #     bis zum ersten Werkzeugwechsel.
        # EN: currentChanged only fires on a CHANGE -- trigger it once by
        #     hand for the initially visible (first) tool, otherwise its
        #     actions would be missing from the Edit menu until the first
        #     tool switch.
        self._werkzeug_menu_aktualisieren(self._werkzeuge.currentIndex())
        # DE: Siehe eventFilter() weiter unten -- faengt Befehl-Z/-Umschalt-Z
        #     ab, solange ein Zahlenfeld den Fokus haelt.
        # EN: See eventFilter() below -- intercepts Cmd-Z/-Shift-Z while a
        #     numeric field holds focus.
        QApplication.instance().installEventFilter(self)

    # -- Menü / menu ------------------------------------------------------

    def _menu_erstellen(self) -> None:
        menu = self.menuBar()

        # DE: Werkzeug-Aktionen vorab anlegen: dieselbe QAction steht im
        #     Menue Werkzeuge UND (bei Acrobat-Entsprechung) in Datei bzw.
        #     Dokument -- so zeigen beide Stellen das Kuerzel, ohne dass es
        #     doppelt (mehrdeutig) belegt ist.
        # EN: Create the tool actions up front: the same QAction sits in the
        #     Tools menu AND (if Acrobat has it) in File resp. Document -- both
        #     places show the shortcut without it being bound twice.
        self._werkzeug_aktionen_menue: dict[str, QAction] = {}
        werkzeuge_gruppe = QActionGroup(self)
        werkzeuge_gruppe.setExclusive(True)
        for i, (name, _widget_klasse) in enumerate(_WERKZEUGE):
            action = QAction(self.tr(name), self)
            action.setCheckable(True)
            action.setChecked(i == self._seitenleiste.currentRow())
            action.setShortcuts(werkzeug_kuerzel(i, name))
            action.triggered.connect(lambda _checked=False, i=i: self._seitenleiste.setCurrentRow(i))
            werkzeuge_gruppe.addAction(action)
            self._werkzeug_aktionen_menue[name] = action
        self._seitenleiste.currentRowChanged.connect(
            lambda zeile: werkzeuge_gruppe.actions()[zeile].setChecked(True)
        )

        datei_menu = menu.addMenu(self.tr("Datei"))

        action_oeffnen = QAction(self.tr("Dateien öffnen …"), self)
        action_oeffnen.setShortcut(QKeySequence.StandardKey.Open)
        action_oeffnen.triggered.connect(self._dateiliste_panel.dateien_hinzufuegen_dialog)
        datei_menu.addAction(action_oeffnen)

        self._action_schliessen = QAction(self.tr("Datei schließen"), self)
        self._action_schliessen.setShortcut(QKeySequence.StandardKey.Close)
        self._action_schliessen.triggered.connect(self._datei_schliessen)
        self._action_schliessen.setEnabled(False)
        self._liste.geaendert.connect(
            lambda: self._action_schliessen.setEnabled(self._liste.count() > 0)
        )
        datei_menu.addAction(self._action_schliessen)

        datei_menu.addSeparator()

        # DE: Befehl-D wie in Acrobat -- dieselbe Aktion wie im Menue Werkzeuge.
        # EN: Cmd-D as in Acrobat -- the same action as in the Tools menu.
        datei_menu.addAction(self._werkzeug_aktionen_menue["Dokumenteigenschaften"])

        datei_menu.addSeparator()

        self._action_speichern = QAction(self.tr("Speichern"), self)
        self._action_speichern.setShortcut(QKeySequence.StandardKey.Save)
        self._action_speichern.triggered.connect(self._speichern)
        datei_menu.addAction(self._action_speichern)

        action_speichern_unter = QAction(self.tr("Speichern unter …"), self)
        action_speichern_unter.setShortcut(QKeySequence.StandardKey.SaveAs)
        action_speichern_unter.triggered.connect(self._speichern_unter)
        datei_menu.addAction(action_speichern_unter)

        bearbeiten_menu = menu.addMenu(self.tr("Bearbeiten"))
        self._bearbeiten_menu = bearbeiten_menu

        self._action_rueckgaengig = QAction(self.tr("Rückgängig"), self)
        self._action_rueckgaengig.setShortcut(QKeySequence.StandardKey.Undo)
        self._action_rueckgaengig.triggered.connect(self._liste.rueckgaengig)
        bearbeiten_menu.addAction(self._action_rueckgaengig)

        self._action_wiederholen = QAction(self.tr("Wiederholen"), self)
        self._action_wiederholen.setShortcut(QKeySequence.StandardKey.Redo)
        self._action_wiederholen.triggered.connect(self._liste.wiederholen)
        bearbeiten_menu.addAction(self._action_wiederholen)

        self._liste.verlaufGeaendert.connect(self._verlauf_aktualisieren)
        self._verlauf_aktualisieren()

        bearbeiten_menu.addSeparator()

        # DE: Ausschneiden/Kopieren/Einfuegen/Alles auswaehlen -- auf macOS
        #     NOETIG, damit Cmd+X/C/V/A ueberhaupt funktionieren: ohne ein
        #     Menue mit diesen Standard-Tastenkuerzeln registriert AppKit
        #     sie nirgends, wodurch Cmd+V (u. a.) selbst in normalen
        #     Textfeldern -- etwa dem Dateinamen-Feld im Speichern-Dialog
        #     -- ins Leere lief; ueber das Rechtsklick-Kontextmenue ging
        #     Einfuegen dagegen immer, da das direkt am Pasteboard
        #     vorbeigeht, nicht ueber die Menuleiste. QApplication.
        #     focusWidget() traegt die eigentliche Aktion, falls das
        #     fokussierte Feld sie unterstuetzt (QLineEdit/QTextEdit fuer
        #     Ausschneiden/Kopieren/Einfuegen; zusaetzlich QAbstractItemView
        #     -- also auch die gemeinsame Seitenliste selbst -- fuer Alles
        #     auswaehlen: Cmd+A dort sollte natuerlich alle Seiten
        #     markieren, nicht wirkungslos bleiben).
        # EN: Cut/Copy/Paste/Select All -- NECESSARY on macOS for
        #     Cmd+X/C/V/A to work at all: without a menu registering these
        #     standard shortcuts, AppKit doesn't route them anywhere,
        #     which meant Cmd+V (among others) did nothing even in plain
        #     text fields -- e.g. the filename field in the Save dialog --
        #     while right-click paste always worked there, since that
        #     goes straight through the pasteboard rather than the menu
        #     bar. QApplication.focusWidget() carries out the actual
        #     action, if the focused field supports it (QLineEdit/
        #     QTextEdit for Cut/Copy/Paste; also QAbstractItemView -- i.e.
        #     the shared page list itself -- for Select All: Cmd+A there
        #     should naturally select all pages, not do nothing).
        def _fokus_aktion(methode: str) -> None:
            feld = QApplication.focusWidget()
            if isinstance(feld, (QLineEdit, QTextEdit, QAbstractItemView)) and hasattr(feld, methode):
                getattr(feld, methode)()

        action_ausschneiden = QAction(self.tr("Ausschneiden"), self)
        action_ausschneiden.setShortcut(QKeySequence.StandardKey.Cut)
        action_ausschneiden.triggered.connect(lambda: _fokus_aktion("cut"))
        bearbeiten_menu.addAction(action_ausschneiden)

        action_kopieren = QAction(self.tr("Kopieren"), self)
        action_kopieren.setShortcut(QKeySequence.StandardKey.Copy)
        action_kopieren.triggered.connect(lambda: _fokus_aktion("copy"))
        bearbeiten_menu.addAction(action_kopieren)

        action_einfuegen = QAction(self.tr("Einfügen"), self)
        action_einfuegen.setShortcut(QKeySequence.StandardKey.Paste)
        action_einfuegen.triggered.connect(lambda: _fokus_aktion("paste"))
        bearbeiten_menu.addAction(action_einfuegen)

        action_alles_auswaehlen = QAction(self.tr("Alles auswählen"), self)
        action_alles_auswaehlen.setShortcut(QKeySequence.StandardKey.SelectAll)
        action_alles_auswaehlen.triggered.connect(lambda: _fokus_aktion("selectAll"))
        bearbeiten_menu.addAction(action_alles_auswaehlen)

        # DE: Fester Trennstrich als Einfuegepunkt fuer die Aktionen des
        #     GERADE SICHTBAREN Werkzeugs (siehe _werkzeug_menu_aktualisieren)
        #     -- ein Werkzeug kann optional eine bearbeiten_aktionen()-Methode
        #     anbieten, deren QActions hier eingefuegt werden, solange es
        #     sichtbar ist, und beim Wechsel zum naechsten Werkzeug wieder
        #     entfernt werden. Werkzeuge ohne diese Methode zeigen hier
        #     einfach nichts zusaetzliches.
        # EN: Fixed separator as the insertion point for the actions of the
        #     CURRENTLY VISIBLE tool (see _werkzeug_menu_aktualisieren) -- a
        #     tool can optionally offer a bearbeiten_aktionen() method,
        #     whose QActions get inserted here while it's visible, and
        #     removed again when switching to the next tool. Tools without
        #     that method simply show nothing extra here.
        self._werkzeug_menu_trenner = bearbeiten_menu.addSeparator()
        self._werkzeug_aktionen: list[QAction] = []
        self._werkzeuge.currentChanged.connect(self._werkzeug_menu_aktualisieren)

        bearbeiten_menu.addSeparator()

        # DE: Kehrt die Reihenfolge der Seiten um -- bei markiertem Block
        #     nur dessen Reihenfolge, sonst die ganze Liste (siehe
        #     PageListWidget.reihenfolge_umkehren() fuer die genaue
        #     Semantik). Wirkt auf die gemeinsame Seitenliste, ist also
        #     unabhaengig vom gerade offenen Werkzeug immer verfuegbar.
        # EN: Reverses the page order -- just the selected block if one
        #     is marked, otherwise the whole list (see PageListWidget.
        #     reihenfolge_umkehren() for the exact semantics). Acts on the
        #     shared page list, so it's always available regardless of
        #     which tool is currently open.
        action_reihenfolge_umkehren = QAction(self.tr("Reihenfolge umkehren"), self)
        action_reihenfolge_umkehren.triggered.connect(self._liste.reihenfolge_umkehren)
        bearbeiten_menu.addAction(action_reihenfolge_umkehren)

        # DE: Entfernt die markierten Seiten -- per Menu-Eintrag oder per
        #     Entfernen-Taste, auch wenn gerade ein anderes Werkzeug im
        #     Fokus ist (WindowShortcut-Kontext, Vorgabe fuer eine QAction
        #     am Hauptfenster: greift, solange kein fokussiertes Feld -- z.
        #     B. ein Textfeld -- die Taste selbst zuerst konsumiert). Zwei
        #     Tasten gebunden, da macOS-Tastaturen ohne separate
        #     "Entf"-Taste physisch nur eine Rueckloeschen-Taste haben, die
        #     als Key_Backspace ankommt, waehrend StandardKey.Delete die
        #     (bei manchen Tastaturen zusaetzlich per Fn erreichbare)
        #     Vorwaerts-Entfernen-Taste abdeckt.
        # EN: Removes the marked pages -- via menu entry or the Delete
        #     key, even while a different tool currently has focus
        #     (WindowShortcut context, the default for a QAction on the
        #     main window: fires as long as no focused widget -- e.g. a
        #     text field -- consumes the key itself first). Two keys
        #     bound, since Mac keyboards without a separate "Del" key
        #     physically only have one backspace-style key, which arrives
        #     as Key_Backspace, while StandardKey.Delete covers the
        #     (on some keyboards additionally reachable via Fn) forward-
        #     delete key.
        action_seiten_entfernen = QAction(self.tr("Markierte Seiten entfernen"), self)
        action_seiten_entfernen.setShortcuts([QKeySequence(Qt.Key.Key_Backspace), QKeySequence.StandardKey.Delete])
        action_seiten_entfernen.triggered.connect(self._liste.ausgewaehlte_entfernen)
        bearbeiten_menu.addAction(action_seiten_entfernen)

        bearbeiten_menu.addSeparator()

        action_einstellungen = QAction(self.tr("Einstellungen …"), self)
        action_einstellungen.setShortcut(QKeySequence.StandardKey.Preferences)
        # DE: PreferencesRole -- macOS verschiebt diesen Eintrag automatisch
        #     in das native Anwendungsmenü (Cmd+,).
        # EN: PreferencesRole -- macOS automatically moves this entry into
        #     the native application menu (Cmd+,).
        action_einstellungen.setMenuRole(QAction.MenuRole.PreferencesRole)
        action_einstellungen.triggered.connect(self._einstellungen_anzeigen)
        bearbeiten_menu.addAction(action_einstellungen)

        ansicht_menu = menu.addMenu(self.tr("Ansicht"))

        self._action_werkzeugliste = QAction(self.tr("Werkzeugliste einblenden"), self)
        self._action_werkzeugliste.setCheckable(True)
        # DE: NICHT self._seitenleiste.isVisible() -- das Fenster wurde an
        #     dieser Stelle noch nicht angezeigt (show() passiert erst
        #     spaeter von aussen), weshalb isVisible() hier IMMER False
        #     liefert, ganz unabhaengig vom tatsaechlich per setVisible()
        #     gesetzten Zustand. Direkt aus der Einstellung lesen.
        # EN: NOT self._seitenleiste.isVisible() -- the window hasn't been
        #     shown yet at this point (show() only happens later from the
        #     outside), so isVisible() ALWAYS returns False here,
        #     regardless of the state actually set via setVisible(). Read
        #     directly from the setting instead.
        self._action_werkzeugliste.setChecked(einstellungen.werkzeugliste_sichtbar())
        # DE: NICHT F4 (macOS faengt das systemweit fuer Spotlight ab,
        #     bevor es die App je erreicht) und NICHT Cmd+\ (Symbol-
        #     Tasten wie "\" liegen auf nicht-US-Tastaturlayouts an ganz
        #     anderen physischen Positionen bzw. brauchen andere
        #     Zusatztasten, wodurch QKeySequence("Ctrl+\\") dort ins
        #     Leere lief -- beides nutzerseitig bestaetigt). Eine reine
        #     Buchstaben-Kombination ist ueber alle Tastaturlayouts hinweg
        #     zuverlaessig.
        # EN: NOT F4 (macOS intercepts that system-wide for Spotlight
        #     before it ever reaches the app) and NOT Cmd+\ (symbol keys
        #     like "\" sit at entirely different physical positions on
        #     non-US keyboard layouts resp. need different modifier keys,
        #     which made QKeySequence("Ctrl+\\") a no-op there -- both
        #     confirmed by the user). A plain letter combination is
        #     reliable across every keyboard layout.
        self._action_werkzeugliste.setShortcut(QKeySequence("Ctrl+Alt+L"))
        self._action_werkzeugliste.toggled.connect(self._werkzeugliste_umschalten)
        ansicht_menu.addAction(self._action_werkzeugliste)

        action_betrachter_fenster = QAction(self.tr("PDF-Betrachter in eigenem Fenster"), self)
        action_betrachter_fenster.setShortcut(QKeySequence("Ctrl+Alt+B"))
        action_betrachter_fenster.triggered.connect(self.betrachter_fenster_oeffnen)
        ansicht_menu.addAction(action_betrachter_fenster)

        # DE: Tastenkuerzel ab 2.0: wo Adobe Acrobat (Mac) fuer dieselbe
        #     Funktion ein Kuerzel hat oder hatte, wird dieses verwendet
        #     (Uebersicht in der Bedienungsanleitung, Abschnitt
        #     "Tastenkuerzel"). Alle stehen sichtbar im Menue. Ausnahme:
        #     Acrobats Befehl-1/-2 (Originalgroesse/Seitenbreite) -- die sind
        #     hier seit jeher die Werkzeuge 1 und 2.
        # EN: Shortcuts since 2.0: where Adobe Acrobat (Mac) has or had a
        #     shortcut for the same function, that one is used (overview in
        #     the manual, section "Keyboard shortcuts"). All are visible in
        #     the menu. Exception: Acrobat's Cmd-1/-2 (actual size/fit
        #     width) -- here those have always been tools 1 and 2.
        def _aktion(ziel_menu, text: str, kuerzel, slot) -> QAction:
            aktion = QAction(text, self)
            if isinstance(kuerzel, list):
                aktion.setShortcuts(kuerzel)
            elif kuerzel is not None:
                aktion.setShortcut(kuerzel)
            aktion.triggered.connect(slot)
            ziel_menu.addAction(aktion)
            return aktion

        ansicht_menu.addSeparator()
        _aktion(ansicht_menu, self.tr("Vergrößern"),
                [QKeySequence(QKeySequence.StandardKey.ZoomIn), QKeySequence("Ctrl+=")],
                lambda: self._im_betrachter("zoom_schritt", 1))
        _aktion(ansicht_menu, self.tr("Verkleinern"), QKeySequence(QKeySequence.StandardKey.ZoomOut),
                lambda: self._im_betrachter("zoom_schritt", -1))
        _aktion(ansicht_menu, self.tr("Ganze Seite"), QKeySequence("Ctrl+0"),
                lambda: self._im_betrachter("ganze_seite"))
        _aktion(ansicht_menu, self.tr("Seitenbreite"), None, lambda: self._im_betrachter("seitenbreite"))
        ansicht_menu.addSeparator()
        _aktion(ansicht_menu, self.tr("Suchen …"), QKeySequence(QKeySequence.StandardKey.Find),
                lambda: self._im_betrachter("suchen_beginnen"))
        _aktion(ansicht_menu, self.tr("Weitersuchen"), QKeySequence("Ctrl+G"),
                lambda: self._im_betrachter("suchen", 1))
        _aktion(ansicht_menu, self.tr("Rückwärts suchen"), QKeySequence("Ctrl+Shift+G"),
                lambda: self._im_betrachter("suchen", -1))
        ansicht_menu.addSeparator()
        _aktion(ansicht_menu, self.tr("Gehe zu Seite …"), QKeySequence("Ctrl+Shift+N"), self._gehe_zu_seite)
        _aktion(ansicht_menu, self.tr("Nächste Seite"), QKeySequence("Ctrl+PgDown"),
                lambda: self._liste.seite_ansteuern(self._liste.currentRow() + 1))
        _aktion(ansicht_menu, self.tr("Vorige Seite"), QKeySequence("Ctrl+PgUp"),
                lambda: self._liste.seite_ansteuern(self._liste.currentRow() - 1))
        _aktion(ansicht_menu, self.tr("Erste Seite"), QKeySequence("Ctrl+Shift+Up"),
                lambda: self._liste.seite_ansteuern(0))
        _aktion(ansicht_menu, self.tr("Letzte Seite"), QKeySequence("Ctrl+Shift+Down"),
                lambda: self._liste.seite_ansteuern(self._liste.count() - 1))
        ansicht_menu.addSeparator()
        # DE: Vollbild mit dem System-Standardkuerzel (Mac Control-Befehl-F,
        #     Windows F11) -- Acrobats Befehl-L ist hier seit jeher "links
        #     drehen" im Drehen-Werkzeug.
        # EN: Full screen with the system standard shortcut (Mac
        #     Control-Cmd-F, Windows F11) -- Acrobat's Cmd-L has always been
        #     "rotate left" in the rotate tool here.
        _aktion(ansicht_menu, self.tr("Vollbild ein/aus"), QKeySequence(QKeySequence.StandardKey.FullScreen),
                self._vollbild_umschalten)

        # DE: Menue "Dokument" wie in Acrobat bis XI (Seiten einfuegen/
        #     loeschen/drehen/zuschneiden, Lesezeichen).
        # EN: "Document" menu as in Acrobat up to XI (insert/delete/rotate/
        #     crop pages, bookmarks).
        dokument_menu = menu.addMenu(self.tr("Dokument"))
        _aktion(dokument_menu, self.tr("Seiten einfügen …"), QKeySequence("Ctrl+Shift+I"),
                self._dateiliste_panel.dateien_einfuegen_dialog)
        _aktion(dokument_menu, self.tr("Seiten löschen"), QKeySequence("Ctrl+Shift+D"),
                self._liste.ausgewaehlte_entfernen)
        dokument_menu.addSeparator()
        dokument_menu.addAction(self._werkzeug_aktionen_menue["Seiten drehen"])
        dokument_menu.addAction(self._werkzeug_aktionen_menue["Seiten zuschneiden"])
        dokument_menu.addSeparator()
        dokument_menu.addAction(self._werkzeug_aktionen_menue["Lesezeichen setzen"])

        werkzeuge_menu = menu.addMenu(self.tr("Werkzeuge"))
        # DE: self.tr(name) -- dieselben Zeichenketten wie in der Seitenleiste,
        #     daher bereits uebersetzt. Kuerzel siehe WERKZEUG_KUERZEL.
        # EN: self.tr(name) -- same strings as the sidebar, already
        #     translated. Shortcuts see WERKZEUG_KUERZEL.
        for name, _widget_klasse in _WERKZEUGE:
            werkzeuge_menu.addAction(self._werkzeug_aktionen_menue[name])

        werkzeuge_menu.addSeparator()

        def _werkzeug_weiter(schritt: int) -> None:
            anzahl = self._seitenleiste.count()
            if anzahl == 0:
                return
            neue_zeile = (self._seitenleiste.currentRow() + schritt) % anzahl
            self._seitenleiste.setCurrentRow(neue_zeile)

        action_naechstes_werkzeug = QAction(self.tr("Nächstes Werkzeug"), self)
        # DE: Mac: ⌥⌘↓/⌥⌘↑ (gut lesbar; Befehl-]/[ erschien auf deutscher
        #     Tastatur als ⌘Ä/⌘Ö und bleibt nur als Zweitkuerzel). Windows:
        #     Strg+Tab / Strg+Umschalt+Tab (Strg+Alt+Pfeil dreht bei manchen
        #     Grafiktreibern den Bildschirm).
        # EN: Mac: Opt-Cmd-Down/Up (readable; Cmd-]/[ showed as Cmd-Ä/Ö on a
        #     German keyboard and stays only as a secondary shortcut).
        #     Windows: Ctrl+Tab / Ctrl+Shift+Tab (Ctrl+Alt+arrow rotates the
        #     screen with some graphics drivers).
        if sys.platform == "darwin":
            naechstes, voriges = "Ctrl+Alt+Down", "Ctrl+Alt+Up"
        else:
            naechstes, voriges = "Ctrl+Tab", "Ctrl+Shift+Tab"
        action_naechstes_werkzeug.setShortcuts([QKeySequence(naechstes), QKeySequence("Ctrl+]")])
        action_naechstes_werkzeug.triggered.connect(lambda: _werkzeug_weiter(1))
        werkzeuge_menu.addAction(action_naechstes_werkzeug)

        action_vorheriges_werkzeug = QAction(self.tr("Vorheriges Werkzeug"), self)
        action_vorheriges_werkzeug.setShortcuts([QKeySequence(voriges), QKeySequence("Ctrl+[")])
        action_vorheriges_werkzeug.triggered.connect(lambda: _werkzeug_weiter(-1))
        werkzeuge_menu.addAction(action_vorheriges_werkzeug)

        hilfe_menu = menu.addMenu(self.tr("Hilfe"))

        action_anleitung = QAction(self.tr("Bedienungsanleitung"), self)
        # DE: StandardKey.HelpContents -- auf macOS automatisch Cmd+?,
        #     unter Windows automatisch F1 (Qt kennt die jeweils
        #     uebliche Systemtaste fuer "Hilfe anzeigen").
        # EN: StandardKey.HelpContents -- automatically Cmd+? on macOS,
        #     F1 on Windows (Qt knows each platform's conventional
        #     "show help" key).
        action_anleitung.setShortcut(QKeySequence.StandardKey.HelpContents)
        action_anleitung.triggered.connect(self._anleitung_anzeigen)
        hilfe_menu.addAction(action_anleitung)
        hilfe_menu.addSeparator()

        action_ueber = QAction(self.tr("Über {0} …").format(voller_programmname()), self)
        # DE: AboutRole -- macOS verschiebt diesen Eintrag automatisch in
        #     das native Anwendungsmenü ("Über Mathias' kleines ...").
        # EN: AboutRole -- macOS automatically moves this entry into the
        #     native application menu ("About Mathias' kleines ...").
        action_ueber.setMenuRole(QAction.MenuRole.AboutRole)
        action_ueber.triggered.connect(self._ueber_anzeigen)
        hilfe_menu.addAction(action_ueber)

        action_update_suchen = QAction(self.tr("Nach Updates suchen …"), self)
        # DE: ApplicationSpecificRole -- macOS ordnet diesen Eintrag
        #     ebenfalls im nativen Anwendungsmenü ein, direkt neben
        #     "Über ..." (macOS-uebliche Stelle fuer manuelle Update-
        #     Pruefungen, z. B. bei allen Sparkle-basierten Apps).
        # EN: ApplicationSpecificRole -- macOS also places this entry in
        #     the native application menu, right next to "About ..."
        #     (the macOS-conventional spot for manual update checks,
        #     e.g. in all Sparkle-based apps).
        action_update_suchen.setMenuRole(QAction.MenuRole.ApplicationSpecificRole)
        action_update_suchen.triggered.connect(self._update_manuell_pruefen)
        hilfe_menu.addAction(action_update_suchen)

    def _update_manuell_pruefen(self) -> None:
        """DE: Manuelle, vom Nutzer angestossene Update-Pruefung (Menue
            "Nach Updates suchen …") -- anders als
            update_pruefen_falls_aktiviert() UNABHAENGIG von der
            Einstellung "Beim Start nach neuen Versionen suchen" (die
            betrifft nur die stille Pruefung beim Programmstart) und MIT
            sichtbarer Fortschrittsanzeige sowie einer Rueckmeldung auch
            dann, wenn keine neuere Version gefunden wurde.
        EN: Manual, user-initiated update check (menu "Check for
            updates …") -- unlike update_pruefen_falls_aktiviert(),
            INDEPENDENT of the "Check for new versions on startup" setting
            (which only concerns the silent check on program start) and
            WITH a visible progress indicator plus feedback even when no
            newer version was found."""
        try:
            info = im_hintergrund_ausfuehren(self, self.tr("Suche nach Updates …"), neueste_version_pruefen)
        except Exception as exc:  # noqa: BLE001 -- Fehler dem Nutzer verstaendlich zeigen
            QMessageBox.warning(self, self.tr("Prüfung fehlgeschlagen"), str(exc))
            return
        if info is None:
            einblenden(
                self, self.tr("Kein Update verfügbar"),
                self.tr("Keine neuere Version gefunden (aktuelle Version: {0}). Falls keine "
                       "Internetverbindung besteht, lässt sich das nicht von „bereits aktuell“ "
                       "unterscheiden.").format(VERSION),
            )
            return
        self._update_gefunden(info)

    def _ueber_anzeigen(self) -> None:
        # DE: Eigene QMessageBox statt der .about()-Kurzform -- die
        #     Kurzform stellt unter macOS den GESAMTEN Text fett dar (dort
        #     gilt alles als "Haupttext"). Mit text()/informativeText()
        #     bleibt nur der Programmname fett, der Rest normal, wie bei
        #     einem nativen macOS-Info-Fenster ueblich.
        # EN: A plain QMessageBox instead of the .about() convenience
        #     function -- on macOS that renders the ENTIRE text in bold
        #     (everything counts as "main text" there). Using
        #     text()/informativeText() keeps only the program name bold and
        #     the rest normal, matching a native macOS info window.
        box = QMessageBox(self)
        box.setWindowTitle(self.tr("Über {0}").format(voller_programmname()))
        logo = QPixmap(str(_LOGO_PFAD))
        if not logo.isNull():
            box.setIconPixmap(logo.scaledToWidth(280, Qt.TransformationMode.SmoothTransformation))
        box.setText(voller_programmname())
        box.setInformativeText(
            self.tr("Programm von {3}<br>"
                   "Kostenlos bereitgestellt von <a href=\"{1}\">{0}</a><br>"
                   "<a href=\"{1}\">{1}</a><br><br>"
                   "{2}<br>"
                   "Dieses Programm kommt OHNE JEDE GEWÄHRLEISTUNG. Es ist freie "
                   "Software, und Sie dürfen es unter bestimmten Bedingungen "
                   "weiterverbreiten -- siehe die Lizenz GNU GPL 3.0 (Datei "
                   "LICENSE) für Details.<br><br>"
                   "Entwickelt und getestet wird ausschließlich auf macOS -- die "
                   "Windows-Version wird nicht selbst getestet, funktioniert aber "
                   "hoffentlich fehlerfrei. Bei Fehlern bitte mit einer genauen, "
                   "nachvollziehbaren Beschreibung an "
                   "{4} schreiben, dann wird so "
                   "schnell wie möglich korrigiert."
                   ).format(ANBIETER, WEBSITE, copyright_zeile(), AUTOR, kontakt.mailto_link())
        )
        # DE: Links ausdruecklich klickbar machen (oeffnen im Browser bzw.
        #     Mailprogramm) -- je nach Stil waeren sie sonst nur markierbar.
        # EN: Make links explicitly clickable (open in the browser resp. mail
        #     program) -- depending on the style they'd otherwise only be
        #     selectable.
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        for beschriftung in box.findChildren(QLabel):
            beschriftung.setOpenExternalLinks(True)
        self._ueber_box = box
        box.exec()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt-Ueberschreibung)
        """
        DE: Zahlenfelder (QSpinBox/QDoubleSpinBox, ueberall in der App fuer
            Winkel, Seitenzahlen, DPI, … verwendet) haben ein eigenes,
            eingebautes Text-Undo, das Befehl-Z/Umschalt+Befehl-Z
            abfaengt, BEVOR es das App-weite Rueckgaengig/Wiederholen
            ueberhaupt erreicht -- dort aber bedeutungslos (nur eine
            einzelne Zahl, keine relevante Bearbeitungshistorie). Ergebnis
            ohne diesen Filter: haelt so ein Feld noch den Fokus (z. B.
            nach Eintippen einer Spaltenzahl kurz vor dem eigentlichen
            Teilen/Anwenden), tut Befehl-Z scheinbar gar nichts -- das
            App-weite Rueckgaengig wird nie ausgeloest. Faengt beide
            Kuerzel deshalb hier zuerst ab, solange ein Zahlenfeld den
            Fokus haelt, und loest stattdessen das App-weite
            Rueckgaengig/Wiederholen aus -- praktisch immer das eigentlich
            Gemeinte. Echte Textfelder (Titel, Praefix, Lesezeichen, …)
            bleiben bewusst unangetastet: dort kann eine mehrschrittige
            Texteingabe ein eigenes Undo durchaus sinnvoll gebrauchen.
        EN: Numeric fields (QSpinBox/QDoubleSpinBox, used throughout the
            app for angles, page numbers, DPI, …) have their own built-in
            text undo that intercepts Cmd-Z/Shift-Cmd-Z BEFORE it ever
            reaches the app-wide Undo/Redo -- meaningless there anyway
            (just a single number, no relevant edit history). Without
            this filter: if such a field still holds focus (e.g. right
            after typing a column count, just before actually
            splitting/applying), Cmd-Z appears to do nothing at all -- the
            app-wide Undo never fires. So intercept both shortcuts here
            first while a numeric field holds focus, and trigger the
            app-wide Undo/Redo instead -- practically always what's
            actually meant. Genuine text fields (title, prefix, bookmark,
            …) are deliberately left untouched: multi-step text entry
            there can reasonably want its own undo.
        """
        if event.type() == QEvent.Type.KeyPress and isinstance(obj, QAbstractSpinBox):
            if event.matches(QKeySequence.StandardKey.Undo):
                self._action_rueckgaengig.trigger()
                return True
            if event.matches(QKeySequence.StandardKey.Redo):
                self._action_wiederholen.trigger()
                return True
        return super().eventFilter(obj, event)

    def _werkzeug_menu_aktualisieren(self, index: int) -> None:
        """DE: Ersetzt den "aktuelles Werkzeug"-Abschnitt im Bearbeiten-Menu
            (siehe der Trennstrich in _menu_erstellen) durch die Aktionen
            des jetzt sichtbaren Werkzeugs, falls es eine
            bearbeiten_aktionen()-Methode anbietet.
        EN: Replaces the "current tool" section in the Edit menu (see the
            separator in _menu_erstellen) with the actions of the now-
            visible tool, if it offers a bearbeiten_aktionen() method."""
        for aktion in self._werkzeug_aktionen:
            self._bearbeiten_menu.removeAction(aktion)
        widget = self._werkzeuge.widget(index)
        bereitsteller = getattr(widget, "bearbeiten_aktionen", None)
        self._werkzeug_aktionen = bereitsteller() if callable(bereitsteller) else []
        for aktion in self._werkzeug_aktionen:
            self._bearbeiten_menu.insertAction(self._werkzeug_menu_trenner, aktion)

    def werkzeug_anzeigen(self, name: str) -> None:
        """DE: Zu einem Werkzeug wechseln (unuebersetzter Name aus
            _WERKZEUGE) -- z. B. aus dem Eigenschaften-Werkzeug heraus.
        EN: Switch to a tool (untranslated name from _WERKZEUGE) -- e.g.
            from within the properties tool."""
        for i, (werkzeugname, _klasse) in enumerate(_WERKZEUGE):
            if werkzeugname == name:
                self._seitenleiste.setCurrentRow(i)
                return

    def _aktiver_betrachter(self):
        """DE: Der Betrachter, auf den Ansicht-Befehle (Zoom, Suchen) wirken:
            das Betrachter-Werkzeug, wenn es gerade offen ist, sonst das
            eigene Betrachterfenster, falls sichtbar; sonst None.
        EN: The viewer that View commands (zoom, find) act on: the viewer
            tool if it is currently open, else the separate viewer window if
            visible; else None."""
        aktuell = self._werkzeuge.currentWidget()
        if isinstance(aktuell, BetrachterToolWidget):
            return aktuell
        if self._betrachter_fenster is not None and self._betrachter_fenster.isVisible():
            return self._betrachter_fenster.ansicht
        return None

    def _im_betrachter(self, methode: str, *argumente) -> None:
        """DE: Ansicht-Befehl im aktiven Betrachter ausfuehren; ohne
            Betrachter zum Betrachter-Werkzeug wechseln und dort ausfuehren.
        EN: Run a View command in the active viewer; without one, switch to
            the viewer tool and run it there."""
        betrachter = self._aktiver_betrachter()
        if betrachter is None:
            self.werkzeug_anzeigen("PDF-Betrachter")
            betrachter = self._aktiver_betrachter()
        if betrachter is not None:
            getattr(betrachter, methode)(*argumente)

    def _gehe_zu_seite(self) -> None:
        """DE: Seitennummer abfragen und dorthin springen (Acrobat
            Befehl-Umschalt-N). / EN: Ask for a page number and jump there
            (Acrobat Cmd-Shift-N)."""
        anzahl = self._liste.count()
        if anzahl == 0:
            return
        nummer, ok = QInputDialog.getInt(self, self.tr("Gehe zu Seite"),
                                         self.tr("Seite (1–{0}):").format(anzahl),
                                         max(1, self._liste.currentRow() + 1), 1, anzahl)
        if ok:
            self._liste.seite_ansteuern(nummer - 1)

    def _vollbild_umschalten(self) -> None:
        """DE: Hauptfenster Vollbild ein/aus. / EN: Toggle main window full screen."""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def betrachter_fenster_oeffnen(self) -> None:
        """DE: Eigenes Betrachterfenster zeigen (wiederverwendet, wie das
            Hilfefenster -- Referenz auf self, sonst raeumt Python es weg).
        EN: Show the separate viewer window (reused, like the help window
            -- reference on self, otherwise Python garbage-collects it)."""
        if self._betrachter_fenster is None:
            self._betrachter_fenster = BetrachterFenster(self._liste)
        self._betrachter_fenster.show()
        self._betrachter_fenster.raise_()
        self._betrachter_fenster.activateWindow()

    def _einstellungen_anzeigen(self) -> None:
        EinstellungenDialog(self).exec()

    def _anleitung_anzeigen(self) -> None:
        # DE: Dasselbe Fenster wiederverwenden statt bei jedem Aufruf ein
        #     neues zu erzeugen -- sonst haeufen sich bei mehrfachem
        #     Cmd+?/F1 unnoetig viele Fenster an. Referenz auf self
        #     noetig, sonst raeumt Python das Fenster sofort wieder weg.
        # EN: Reuse the same window instead of creating a new one on
        #     every call -- otherwise pressing Cmd+?/F1 repeatedly piles
        #     up needless windows. Reference on self needed, otherwise
        #     Python garbage-collects the window immediately.
        if self._hilfe_fenster is None:
            self._hilfe_fenster = HilfeFenster(einstellungen.sprache())
        self._hilfe_fenster.show()
        self._hilfe_fenster.raise_()
        self._hilfe_fenster.activateWindow()

    # -- Update-Pruefung / update check --------------------------------------

    def update_pruefen_falls_aktiviert(self) -> None:
        """DE: Prueft still im Hintergrund auf eine neuere Version, aber
            NUR wenn der Nutzer das in den Einstellungen ausdruecklich
            eingeschaltet hat (Standard: aus, siehe einstellungen.py's
            updates_pruefen() -- dann stellt die App ueberhaupt keine
            Internetverbindung her). Ohne sichtbaren Fortschrittsdialog
            (im_hintergrund_still_ausfuehren) -- ein Hinweisfenster
            erscheint nur, falls tatsaechlich eine neuere Version
            gefunden wurde, sonst bleibt der Vorgang unbemerkt.
        EN: Silently checks in the background for a newer version, but
            ONLY if the user has explicitly enabled it in Preferences
            (default: off, see einstellungen.py's updates_pruefen() --
            with it off, the app makes no internet connection at all).
            Without a visible progress dialog
            (im_hintergrund_still_ausfuehren) -- a notice only appears if
            a newer version was actually found, otherwise the check
            stays unnoticed."""
        if not einstellungen.updates_pruefen():
            return
        im_hintergrund_still_ausfuehren(self, neueste_version_pruefen, self._update_gefunden)

    def _update_gefunden(self, info) -> None:
        if info is None:
            return
        antwort = QMessageBox.information(
            self, self.tr("Update verfügbar"),
            self.tr("Version {0} ist verfügbar (installiert: {1}).\n\n"
                   "Jetzt die Release-Seite öffnen?").format(info.version, VERSION),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if antwort == QMessageBox.StandardButton.Yes and info.url:
            QDesktopServices.openUrl(QUrl(info.url))

    def dateien_oeffnen(self, pfade: list[Path]) -> None:
        """DE: Von aussen uebergebene Dateien in die Dateiliste laden --
            z. B. vom Finder ("Oeffnen mit …"), per Doppelklick oder ueber
            die Kommandozeile. Bringt das Fenster dabei in den Vordergrund,
            falls es (etwa beim erneuten Oeffnen einer Datei waehrend die
            App schon laeuft) im Hintergrund war.
        EN: Load externally supplied files into the file list -- e.g. from
            Finder's "Open With …", a double-click, or the command line.
            Also brings the window to the front, in case it was in the
            background (e.g. opening another file while the app is
            already running)."""
        self.show()
        self.raise_()
        self.activateWindow()
        self._dateiliste_panel._pfade_verarbeiten(pfade)

    def _verlauf_aktualisieren(self) -> None:
        self._action_rueckgaengig.setEnabled(self._liste.kann_rueckgaengig())
        self._action_wiederholen.setEnabled(self._liste.kann_wiederholen())

    def _werkzeugliste_umschalten(self, sichtbar: bool) -> None:
        """DE: Blendet die linke Werkzeugliste ein/aus (F4 bzw. Ansicht-
            Menue) -- mehr Platz fuer Dateiliste und Werkzeugbereich, wenn
            man sie nicht braucht. Merkt sich den Zustand fuer den
            naechsten Programmstart.
        EN: Shows/hides the left tool list (F4 resp. the View menu) --
            more room for the file list and tool area when it's not
            needed. Remembers the state for the next program launch."""
        self._seitenleiste.setVisible(sichtbar)
        einstellungen.werkzeugliste_sichtbar_setzen(sichtbar)

    # -- Speichern / saving -------------------------------------------------

    def _dokument_geoeffnet(self, pfad: Path) -> None:
        """DE: Merkt sich eine frisch geoeffnete Einzel-PDF als Speicherziel
            fuer "Speichern" (Cmd+S) -- so ueberschreibt Speichern direkt
            diese Datei, statt jedes Mal nach einem Ort zu fragen. Wird nur
            ausgeloest, wenn wirklich genau eine PDF in eine leere Liste
            geladen wurde (siehe DateiListenPanel.einzelneDateiGeoeffnet);
            sobald weitere Dateien hinzukommen, ist die Liste kein Abbild
            mehr dieser einen Datei, und "Speichern" fragt wieder nach.
        EN: Remembers a freshly opened single PDF as the save target for
            "Save" (Cmd+S) -- so Save overwrites that file directly
            instead of asking for a location every time. Only fires when
            exactly one PDF was loaded into an empty list (see
            DateiListenPanel.einzelneDateiGeoeffnet); once more files are
            added, the list no longer mirrors that one file, and "Save"
            asks again. Ausserdem gilt eine frisch, unveraendert geoeffnete
            Einzeldatei noch nicht als "ungespeichert" -- ihr Inhalt
            entspricht ja exakt dem, was schon auf der Platte liegt."""
        self._letzter_pdf_pfad = pfad
        # DE: Dokumenteigenschaften (Titel, Ansicht beim Oeffnen, eigene
        #     Felder, ...) der Datei uebernehmen -- sonst ueberschrieb
        #     "Speichern" sie mit leeren Werten.
        # EN: Take over the file's document properties (title, initial
        #     view, custom fields, ...) -- otherwise "Save" overwrote them
        #     with empty values.
        eig, info = dokumenteigenschaften_lesen(pfad)
        self._liste.dokument_eigenschaften = eig
        self._liste.dokument_info = info
        self._ungespeicherte_aenderungen = False

    def _ansicht_der_ersten_datei(self, pfad: Path) -> None:
        """DE: Mehrere Dateien in eine leere Liste geladen (Zusammenfuegen):
            "Ansicht beim Oeffnen" und Druckvorgaben der ersten PDF
            uebernehmen, damit sie beim Speichern erhalten bleiben.
        EN: Several files loaded into an empty list (combining): take over
            the first PDF's "initial view" and print presets so they are
            kept on saving."""
        try:
            eig, _info = dokumenteigenschaften_lesen(pfad)
        except Exception:  # noqa: BLE001 -- dann eben Standard / then default
            return
        self._liste.dokument_eigenschaften.ansicht_uebernehmen(eig)

    def _exportziel_uebernehmen(self, pfad: Path) -> None:
        """DE: Reagiert auf PageListWidget.alsExportiertMarkiert -- ein
            Werkzeug (z. B. "PDF erstellen", "Seiten drehen") hat die
            komplette aktuelle Seitenliste erfolgreich als PDF exportiert.
            Genau wie beim Oeffnen einer Einzeldatei gilt dieser Pfad
            danach als Speicherziel fuer "Speichern" (Cmd+S), und es gibt
            ab jetzt wieder keine ungespeicherten Aenderungen.
        EN: Reacts to PageListWidget.alsExportiertMarkiert -- a tool (e.g.
            "Create PDF", "Rotate pages") successfully exported the entire
            current page list as a PDF. Just like opening a single file,
            that path now counts as the save target for "Save" (Cmd+S),
            and there are once again no unsaved changes."""
        self._letzter_pdf_pfad = pfad
        self._ungespeicherte_aenderungen = False

    def _speicherziel_verwerfen(self) -> None:
        self._letzter_pdf_pfad = None
        # DE: Mehrere Dateien kombiniert (oder zu einer schon offenen Liste
        #     hinzugefuegt) -- das Ergebnis existiert so noch nirgends
        #     gespeichert auf der Platte.
        # EN: Several files combined (or added to an already-open list) --
        #     the result doesn't exist saved on disk anywhere like this yet.
        self._ungespeicherte_aenderungen = True

    def _als_ungespeichert_markieren(self) -> None:
        self._ungespeicherte_aenderungen = True

    def _ungespeicherte_aenderungen_bestaetigen(self, titel: str, frage: str) -> bool:
        """DE: Fragt nur nach, wenn es tatsaechlich ungespeicherte Aenderungen
            gibt; liefert True, wenn fortgefahren werden darf (keine
            Aenderungen, oder Nutzer hat trotzdem bestaetigt).
        EN: Only asks if there actually are unsaved changes; returns True
            if it's fine to proceed (no changes, or the user confirmed
            anyway)."""
        if not self._ungespeicherte_aenderungen or self._liste.count() == 0:
            return True
        antwort = QMessageBox.question(
            self, titel, frage,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return antwort == QMessageBox.StandardButton.Yes

    def _datei_schliessen(self) -> None:
        if not self._ungespeicherte_aenderungen_bestaetigen(
            self.tr("Ungespeicherte Änderungen"),
            self.tr("Diese Datei hat ungespeicherte Änderungen. Trotzdem schließen?"),
        ):
            return
        self._liste.dokument_schliessen()
        self._letzter_pdf_pfad = None
        self._ungespeicherte_aenderungen = False

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        """DE: Bei JEDEM Zeigen in den sichtbaren Bildschirmbereich einpassen (hohe Skalierung,
            auch nach Verschieben/Schliessen/Wiederoeffnen im selben Lauf).
        EN: on EVERY show, fit into the visible screen area (high scaling, also after
            moving/closing/reopening within the same run)."""
        super().showEvent(event)
        from pdfkrams.gui.fenster_einpassen import einpassen
        einpassen(self)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        if not self._ungespeicherte_aenderungen_bestaetigen(
            self.tr("Ungespeicherte Änderungen"),
            self.tr("Es gibt ungespeicherte Änderungen. Trotzdem beenden?"),
        ):
            event.ignore()
            return
        # DE: Eigenstaendige Fenster mit schliessen, sonst liefe die App
        #     nach dem Schliessen des Hauptfensters unsichtbar weiter.
        # EN: Close standalone windows too, otherwise the app would keep
        #     running invisibly after closing the main window.
        for fenster in (self._betrachter_fenster, self._hilfe_fenster):
            if fenster is not None:
                fenster.close()
        event.accept()

    def _speichern(self) -> None:
        if self._letzter_pdf_pfad is None:
            self._speichern_unter()
            return
        self._pdf_schreiben(self._letzter_pdf_pfad)

    def _speichern_unter(self) -> None:
        vorschlag = self._liste.dateiname_vorschlag() or self.tr("dokument.pdf")
        if einstellungen.namensbaukasten_beim_speichern() and self._liste.count():
            # DE: Seit 2.0: erst den Namen aus den Archivangaben zusammen-
            #     stellen (Namensbaukasten), dann der normale Speichern-Dialog
            #     mit diesem Namen als Vorschlag.
            # EN: Since 2.0: first assemble the name from the archive details
            #     (name builder), then the normal save dialog with that name
            #     as the suggestion.
            from pdfkrams.gui.tools.metadaten_tool import namens_werte
            from pdfkrams.gui.widgets.namensbaukasten_dialog import NamensbaukastenDialog
            dialog = NamensbaukastenDialog(namens_werte(self._liste), self)
            if dialog.exec() != NamensbaukastenDialog.DialogCode.Accepted:
                return
            neue_werte = dialog.archivwerte()
            if neue_werte != {k: self._liste.dokument_eigenschaften.archiv.get(k, "") for k in neue_werte}:
                self._liste.dokument_eigenschaften.archiv.update(neue_werte)
                self._liste.geaendert_ohne_neuaufbau()
            vorschlag = dialog.dateiname() or vorschlag
        ziel = speichern_dialog(self, self.tr("PDF speichern unter"), vorschlag, self.tr("PDF-Datei (*.pdf)"))
        if ziel is None:
            return
        self._letzter_pdf_pfad = ziel
        self._pdf_schreiben(self._letzter_pdf_pfad)

    def _pdf_schreiben(self, ziel: Path) -> None:
        seiten = self._liste.seiten()
        if not seiten:
            einblenden(self, self.tr("Keine Seiten"), self.tr("Die Dateiliste ist leer."))
            return
        # DE: Sicherheit (Reiter "Sicherheit"): Rueckfragen VOR der
        #     Fortschrittsanzeige; bei Verschluesselung schreibt export_pdf
        #     in eine Zwischenfassung im Arbeitsordner, die danach
        #     verschluesselt nach `ziel` geht (gui/widgets/sicherheit_speichern.py).
        # EN: Security ("Security" tab): questions BEFORE the progress
        #     dialog; with encryption export_pdf writes into an
        #     intermediate file in the working folder, which then goes
        #     encrypted to `ziel` (gui/widgets/sicherheit_speichern.py).
        sicherheit = self._liste.dokument_eigenschaften.sicherheit
        if not sicherheit_speichern.vorbereiten(self, sicherheit):
            return
        exportziel = sicherheit_speichern.exportziel(sicherheit, ziel)
        anzeige = Fortschrittsanzeige(self, self.tr("PDF wird erstellt …"), len(seiten))
        try:
            # DE: Rueckgabe = Hinweis zur Barrierefreiheits-Struktur (Tags) oder "".
            # EN: Return value = notice about the accessibility structure (tags) or "".
            tag_hinweis = export_pdf(seiten, exportziel, fortschritt=anzeige.callback,
                                     dokument_metadaten=self._liste.pdf_metadaten_felder(),
                                     eigenschaften=self._liste.dokument_eigenschaften)
        except Abgebrochen:
            return
        except Exception as exc:  # noqa: BLE001 -- Fehler dem Nutzer verstaendlich zeigen
            QMessageBox.critical(self, self.tr("Speichern fehlgeschlagen"), str(exc))
            return
        finally:
            anzeige.schliessen()
        try:
            sicherheit_speichern.abschliessen(sicherheit, exportziel, ziel)
        except Exception as exc:  # noqa: BLE001 -- `ziel` ist dann unveraendert / `ziel` is unchanged then
            QMessageBox.critical(self, self.tr("Speichern fehlgeschlagen"), str(exc))
            return

        # DE: Nur-lesbare Angaben (Groesse, Version, ...) und ein beim
        #     ersten Speichern neu vergebenes Erstelldatum aus der frisch
        #     geschriebenen Datei uebernehmen, damit spaeteres Speichern
        #     das Erstelldatum nicht jedes Mal neu setzt.
        # EN: Take over read-only facts (size, version, ...) and a
        #     creation date newly assigned on first save from the freshly
        #     written file, so later saves don't reset the creation date
        #     every time.
        neu_eig, neu_info = dokumenteigenschaften_lesen(
            ziel, sicherheit.nutzer_passwort if sicherheit_speichern.aktiv(sicherheit) else "")
        self._liste.dokument_info = neu_info
        if self._liste.dokument_eigenschaften.erstellt is None:
            self._liste.dokument_eigenschaften.erstellt = neu_eig.erstellt

        # DE: "Speichern" ueberschreibt haeufig direkt die Datei, aus der
        #     die Seiten selbst stammen (z. B. bei einer frisch geoeffneten
        #     Einzeldatei, siehe _dokument_geoeffnet). Drehung/Spiegelung/
        #     Schwaerzung/Teilung sind dabei in export_pdf schon fest in die
        #     neuen Pixel eingebrannt worden -- die WorkingPage-Felder
        #     selbst (z. B. rotation) bleiben aber unveraendert auf ihrem
        #     alten Wert stehen. Ohne diesen Neuaufbau wuerde jede weitere
        #     Aktion, die die Seite aus ihrer Quelle neu rendert (z. B. ein
        #     Werkzeugwechsel), Drehung/Spiegelung/Schwaerzung ein ZWEITES
        #     Mal anwenden -- genau der vom Nutzer beobachtete Fehler
        #     (Seite nach Speichern+Zuschneiden wieder schief). Die Liste
        #     wird deshalb aus der frisch geschriebenen Datei neu aufgebaut,
        #     genau wie beim Schliessen und Neuoeffnen dieser Datei -- als
        #     EIN Rueckgaengig-Schritt, mit erhaltener aktueller Zeile.
        # EN: "Save" frequently overwrites the very file the pages
        #     themselves came from (e.g. a freshly opened single file, see
        #     _dokument_geoeffnet). Rotation/mirroring/redaction/splitting
        #     have already been baked into the new pixels by export_pdf --
        #     but the WorkingPage fields themselves (e.g. rotation) stay at
        #     their old value. Without this rebuild, any further action
        #     that re-renders the page from its source (e.g. switching
        #     tools) would apply rotation/mirroring/redaction a SECOND time
        #     -- exactly the bug the user observed (page skewed again
        #     after Save+Crop). The list is therefore rebuilt from the
        #     freshly written file, exactly like closing and reopening it
        #     -- as ONE undo step, with the current row preserved.
        if any(wp.source.path == ziel for wp in seiten):
            # DE: WICHTIG: basis_pixmap() ist per (PageSource, max_dim)
            #     gecacht, unter der Annahme, dass ein PageSource-Pfad
            #     NIE nachtraeglich anderen Inhalt bekommt (siehe dessen
            #     Docstring). Genau das passiert hier aber: Speichern
            #     ueberschreibt `ziel` in-place, und die neu erzeugten
            #     PageSource-Objekte fuer die neu geladene Liste haben
            #     denselben Pfad+Index wie die ALTEN, VOR dem Speichern
            #     bereits gecachten (unrotierten/unbearbeiteten)
            #     Vorschaubilder. Ohne diesen Cache-Reset zeigten
            #     Miniaturen/Vorschau nach dem Speichern wieder den alten
            #     Stand, obwohl die Datei korrekt aktualisiert wurde --
            #     der eigentliche Fehler wirkte wie ein "Drehung nach dem
            #     Speichern rueckgaengig gemacht".
            # EN: IMPORTANT: basis_pixmap() is cached by (PageSource,
            #     max_dim), under the assumption that a PageSource path
            #     never gets different content later (see its docstring).
            #     But that's exactly what happens here: saving overwrites
            #     `ziel` in place, and the freshly created PageSource
            #     objects for the reloaded list have the SAME path+index
            #     as the OLD ones already cached before saving (showing
            #     the unrotated/unedited state). Without this cache
            #     reset, thumbnails/preview kept showing the old state
            #     after saving, even though the file itself was updated
            #     correctly -- the resulting symptom looked like "rotation
            #     undone after saving".
            basis_pixmap.cache_clear()
            aktuelle_zeile = self._liste.currentRow()
            alle_eintraege = [self._liste.item(i) for i in range(self._liste.count())]
            # DE: Bei Verschluesselung aus der unverschluesselten Zwischenfassung.
            # EN: With encryption from the unencrypted intermediate file.
            neue_quellen = datei_aufschluesseln(exportziel)
            self._liste.mehrere_ersetzen(alle_eintraege, neue_quellen)
            if 0 <= aktuelle_zeile < self._liste.count():
                self._liste.setCurrentRow(aktuelle_zeile)

        # DE: ERST NACH dem obigen Neuaufbau auf "keine ungespeicherten
        #     Aenderungen" setzen -- mehrere_ersetzen() sendet sein eigenes
        #     geaendert-Signal (das ganz allgemein jede Listenaenderung als
        #     "ungespeichert" markiert, siehe _als_ungespeichert_markieren),
        #     das wuerde diese Markierung sonst sofort wieder auf True
        #     zuruecksetzen, obwohl gerade erfolgreich gespeichert wurde --
        #     die App zeigte dann faelschlich "ungespeicherte Aenderungen"
        #     direkt nach einem erfolgreichen Speichern (typischerweise
        #     nach Drehen+Speichern, da nur dieser Zweig ueberhaupt neu
        #     aufbaut).
        # EN: Only set "no unsaved changes" AFTER the rebuild above --
        #     mehrere_ersetzen() emits its own geaendert signal (which
        #     generically marks any list change as "unsaved", see
        #     _als_ungespeichert_markieren), which would otherwise
        #     immediately flip this flag back to True right after a
        #     successful save -- the app then falsely showed "unsaved
        #     changes" right after a successful save (typically after
        #     rotate+save, since only this branch rebuilds at all).
        self._ungespeicherte_aenderungen = False

        meldung = self.tr("PDF gespeichert unter:\n{0}").format(ziel)
        if tag_hinweis:
            # DE: Text aus core/pdf_tags.py (HINWEIS_*), handgepflegt uebersetzt.
            # EN: Text from core/pdf_tags.py (HINWEIS_*), translated by hand.
            meldung += "\n\n" + self.tr(tag_hinweis)
        # DE: Bei verlorener Barrierefreiheits-Struktur als Warnung zeigen.
        # EN: Show as a warning when accessibility structure was lost.
        einblenden(self, self.tr("Gespeichert"), meldung, art="warnung" if tag_hinweis else None)
