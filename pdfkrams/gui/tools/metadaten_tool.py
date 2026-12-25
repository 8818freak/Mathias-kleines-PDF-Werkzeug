"""
DE: Werkzeug "Metadaten bearbeiten" -- anders als alle anderen Werkzeuge
    gilt hier ein einziger Satz Angaben fuer das GESAMTE Dokument, nicht
    pro Seite. Zwei Bereiche:
    1. Die klassischen Angaben Titel, Autor, Anbieter und Stichwoerter, die
       in die vier PDF-Standardfelder einfliessen (siehe core/metadaten.py).
    2. Seit 2.0 die Archivangaben (Geraet/Produkt, Dokumentart, SW-/FW-
       Version, Sprache(n), Ausgabedatum, Ausgabestand, Hersteller,
       Vertriebsmarke, uebergeordnetes Produkt -- siehe
       core/archivangaben.py). Sie werden als eigene Felder in Info und XMP
       gespeichert, beim Oeffnen wieder gelesen und sind die Bausteine des
       Namensbaukastens (Speichern unter, Batch-Umbenennen). Geraet,
       Version und Ausgabedatum fliessen wie frueher Produkt/Version/
       Releasedatum zusaetzlich in Thema/Stichwoerter ein.
    Sprache(n) lassen sich aus der Textebene erkennen, das Ausgabedatum
    als aeltestes Erstellungsdatum der PDF vorschlagen. Aenderungen werden
    sofort auf der geteilten Dateiliste gespeichert -- kein "Anwenden".

EN: "Edit metadata" tool -- unlike every other tool, a single set of
    values applies to the WHOLE document here, not per page. Two areas:
    1. The classic details title, author, provider and keywords that flow
       into the four standard PDF fields (see core/metadaten.py).
    2. Since 2.0 the archive details (device/product, document type,
       SW/FW version, language(s), issue date, revision, manufacturer,
       brand, parent product -- see core/archivangaben.py). They are stored
       as own fields in Info and XMP, read again on opening and are the
       building blocks of the name builder (Save As, batch rename). Device,
       version and issue date additionally flow into subject/keywords like
       product/version/release date used to.
    Language(s) can be detected from the text layer, the issue date can be
    suggested as the PDF's oldest creation date. Changes are saved
    immediately on the shared file list -- no "Apply".
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pdfkrams.core import archivangaben, namensbaukasten
from pdfkrams.core.metadaten import pdf_felder
from pdfkrams.einstellungen import einstellungen
from pdfkrams.gui.widgets.page_list import PageListWidget
from pdfkrams.gui.widgets.hinweis import hinweis as einblenden

# DE: Archivfelder, die zusaetzlich die alten Rohfelder spiegeln
#     (Thema/Stichwoerter wie bis 1.15).
# EN: Archive fields that additionally mirror the old raw fields
#     (subject/keywords as up to 1.15).
_SPIEGEL = {"geraet": "produkt", "version": "version", "ausgabedatum": "releasedatum"}


class MetadatenToolWidget(QWidget):
    """
    DE: GUI-Seite fuer die dokumentweiten PDF-Metadaten und Archivangaben.
    EN: GUI page for the document-wide PDF metadata and archive details.
    """

    def __init__(self, liste: PageListWidget, parent=None) -> None:
        super().__init__(parent)
        self.liste = liste
        self._laedt = False
        self._geladen = liste.dokument_metadaten
        self._geladen_eig = liste.dokument_eigenschaften
        # DE: Neues Metadaten-dict (nach "Datei schliessen"/Oeffnen) sofort
        #     uebernehmen, auch wenn das Werkzeug gerade nicht sichtbar ist.
        # EN: Take over a new metadata dict (after "Close file"/opening)
        #     right away, even if the tool is not visible right now.
        liste.geaendert.connect(self._evtl_neu_laden)
        # DE: Uebernahmen aus dem Betrachter (anderes Fenster) sofort zeigen.
        # EN: Show take-overs from the viewer (other window) right away.
        liste.eigenschaftenGeaendert.connect(self._felder_laden)

        hinweis = QLabel(
            self.tr("Gilt für das gesamte Dokument (nicht pro Seite) und wird beim Speichern übernommen. "
                    "Die Archivangaben werden als eigene Felder in der PDF gespeichert (Info und XMP), beim "
                    "Öffnen wieder gelesen und dienen als Bausteine für den Dateinamen (Namensbaukasten). "
                    "Text aus dem Dokument läßt sich im PDF-Betrachter markieren und per Rechtsklick hierher "
                    "übernehmen.")
        )
        hinweis.setWordWrap(True)

        # -- Klassische Felder / classic fields --
        self._titel_feld = QLineEdit()
        self._titel_feld.textChanged.connect(lambda t: self._feld_geaendert("titel", t))
        self._autor_feld = QLineEdit()
        self._autor_feld.textChanged.connect(lambda t: self._feld_geaendert("autor", t))
        # DE: Anbieter -- vorbelegt aus den Einstellungen (Standard-
        #     Anbieter, sonst zuletzt verwendeter).
        # EN: Provider -- prefilled from Preferences (default provider,
        #     else the most recently used one).
        self._anbieter_feld = QLineEdit()
        self._anbieter_feld.textChanged.connect(self._anbieter_geaendert)
        self._stichwoerter_feld = QLineEdit()
        self._stichwoerter_feld.setPlaceholderText(self.tr("frei, durch Komma getrennt"))
        self._stichwoerter_feld.textChanged.connect(lambda t: self._feld_geaendert("stichwoerter", t))

        pdf_gruppe = QGroupBox(self.tr("PDF-Standardfelder"))
        pdf_formular = QFormLayout(pdf_gruppe)
        pdf_formular.addRow(self.tr("Titel:"), self._titel_feld)
        pdf_formular.addRow(self.tr("Autor:"), self._autor_feld)
        pdf_formular.addRow(self.tr("Anbieter:"), self._anbieter_feld)
        pdf_formular.addRow(self.tr("Stichwörter:"), self._stichwoerter_feld)

        # -- Archivangaben / archive details --
        self._archiv_felder: dict[str, QLineEdit] = {}
        archiv_gruppe = QGroupBox(self.tr("Archivangaben (Bausteine für den Dateinamen)"))
        archiv_formular = QFormLayout(archiv_gruppe)
        platzhalter = {
            "geraet": self.tr("z. B. Tiptel 195 oder ein Systemtelefon"),
            "dokumentart": self.tr("z. B. Bedienungsanleitung"),
            "version": self.tr("z. B. 2.1 -- Firmware/SW des Geräts"),
            "uebergeordnet_version": self.tr("z. B. SW-Stand der Anlage"),
            "erweiterung": self.tr("z. B. Tastenerweiterung des Systemtelefons"),
            "erweiterung_version": self.tr("z. B. 1.0"),
            "sprachen": self.tr("Sprachcodes, z. B. de, en, fr"),
            "ausgabedatum": self.tr("z. B. 1998-05, 05/98, Mai 1998"),
            "ausgabestand": self.tr("z. B. 3 oder A2"),
            "hersteller": self.tr("z. B. Tiptel"),
            "marke": self.tr("z. B. Telekom"),
            "uebergeordnet": self.tr("z. B. die TK-Anlage zum Telefon"),
        }
        for schluessel in archivangaben.SCHLUESSEL:
            if schluessel == "dokumentart":
                kombi = QComboBox()
                kombi.setEditable(True)
                kombi.addItem("")
                for art in archivangaben.DOKUMENTARTEN:
                    kombi.addItem(self.tr(art), art)
                feld = kombi.lineEdit()
                self._dokumentart_kombi = kombi
                zeilen_widget: QWidget = kombi
            else:
                feld = QLineEdit()
                zeilen_widget = feld
            feld.setPlaceholderText(platzhalter.get(schluessel, ""))
            feld.textChanged.connect(lambda t, k=schluessel: self._archiv_geaendert(k, t))
            self._archiv_felder[schluessel] = feld
            if schluessel == "sprachen":
                zeile = QHBoxLayout()
                zeile.addWidget(feld, 1)
                knopf = QPushButton(self.tr("Erkennen"))
                knopf.setToolTip(self.tr("Sprache(n) aus der Textebene des Dokuments erkennen"))
                knopf.clicked.connect(self._sprachen_erkennen)
                zeile.addWidget(knopf)
                archiv_formular.addRow(self.tr(archivangaben.BEZEICHNUNG[schluessel]) + ":", zeile)
            elif schluessel == "ausgabedatum":
                zeile = QHBoxLayout()
                zeile.addWidget(feld, 1)
                knopf = QPushButton(self.tr("Ältestes aus PDF"))
                knopf.setToolTip(self.tr("Ältestes in der PDF gespeichertes Erstellungsdatum vorschlagen "
                                         "(auch aus zusammengesetzten Teilen)"))
                knopf.clicked.connect(self._aeltestes_datum)
                zeile.addWidget(knopf)
                archiv_formular.addRow(self.tr(archivangaben.BEZEICHNUNG[schluessel]) + ":", zeile)
            else:
                archiv_formular.addRow(self.tr(archivangaben.BEZEICHNUNG[schluessel]) + ":", zeilen_widget)
        self._datum_deutung = QLabel()
        self._datum_deutung.setStyleSheet("color: gray;")
        archiv_formular.addRow("", self._datum_deutung)

        self._name_vorschau = QLabel()
        self._name_vorschau.setWordWrap(True)
        self._name_vorschau.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        archiv_formular.addRow(self.tr("Dateiname:"), self._name_vorschau)

        self._vorschau_titel = QLabel(self.tr("Vorschau -- so landet es in den PDF-Standardfeldern:"))
        self._vorschau = QLabel()
        self._vorschau.setWordWrap(True)
        self._vorschau.setStyleSheet("color: gray;")

        inhalt = QWidget()
        layout = QVBoxLayout(inhalt)
        layout.addWidget(hinweis)
        layout.addWidget(archiv_gruppe)
        layout.addWidget(pdf_gruppe)
        layout.addWidget(self._vorschau_titel)
        layout.addWidget(self._vorschau)
        layout.addStretch(1)
        rollbereich = QScrollArea()
        rollbereich.setWidgetResizable(True)
        rollbereich.setFrameShape(QScrollArea.Shape.NoFrame)
        rollbereich.setWidget(inhalt)
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.addWidget(rollbereich)

        self._felder_laden()

    # -- Laden / loading ------------------------------------------------------

    def _evtl_neu_laden(self) -> None:
        if (self.liste.dokument_metadaten is not self._geladen
                or self.liste.dokument_eigenschaften is not self._geladen_eig):
            self._felder_laden()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Namenskonvention)
        # DE: Felder bei jedem Anzeigen aus dem Modell neu fuellen (nach
        #     "Datei schliessen", Oeffnen oder Uebernahme aus dem Betrachter).
        # EN: Refill fields from the model on every show (after "Close
        #     file", opening or taking text over from the viewer).
        super().showEvent(event)
        self._felder_laden()

    def _felder_laden(self) -> None:
        rohdaten = self.liste.dokument_metadaten
        eig = self.liste.dokument_eigenschaften
        self._geladen = rohdaten
        self._geladen_eig = eig
        if not rohdaten["anbieter"]:
            rohdaten["anbieter"] = einstellungen.anbieter_standard() or einstellungen.anbieter_letzter()
        # DE: Alte Rohfelder (aus 1.x-Sitzungen) in leere Archivfelder
        #     uebernehmen, danach sind die Archivfelder die Quelle.
        # EN: Take old raw fields (from 1.x sessions) into empty archive
        #     fields; afterwards the archive fields are the source.
        for archiv, roh in _SPIEGEL.items():
            if not eig.archiv.get(archiv) and rohdaten.get(roh):
                eig.archiv[archiv] = rohdaten[roh]
            rohdaten[roh] = eig.archiv.get(archiv, "")
        if rohdaten["releasedatum"]:
            rohdaten["releasedatum"] = archivangaben.datum_deuten(rohdaten["releasedatum"]) or ""
        self._laedt = True
        try:
            # DE: Nur geaenderte Felder setzen -- sonst springt beim Tippen
            #     die Schreibmarke ans Ende (eigenschaftenGeaendert kommt
            #     auch bei eigenen Eingaben).
            # EN: Only set changed fields -- otherwise the cursor jumps to
            #     the end while typing (eigenschaftenGeaendert also fires
            #     for own input).
            for feld, schluessel in ((self._titel_feld, "titel"), (self._autor_feld, "autor"),
                                     (self._anbieter_feld, "anbieter"), (self._stichwoerter_feld, "stichwoerter")):
                if feld.text() != rohdaten[schluessel]:
                    feld.setText(rohdaten[schluessel])
            for schluessel, feld in self._archiv_felder.items():
                if feld.text().strip() != eig.archiv.get(schluessel, ""):
                    feld.setText(eig.archiv.get(schluessel, ""))
        finally:
            self._laedt = False
        self._vorschau_aktualisieren()

    # -- Feldaenderungen / field changes ------------------------------------

    def _feld_geaendert(self, feld: str, wert: str) -> None:
        if self._laedt:
            return
        self.liste.dokument_metadaten[feld] = wert
        # DE: Das betroffene PDF-Feld auch in die Dokumenteigenschaften
        #     uebernehmen (zuletzt bearbeitet gewinnt).
        # EN: Also copy the affected PDF field into the document
        #     properties (last edit wins).
        zusammen = pdf_felder(self.liste.dokument_metadaten, self.liste._releasedatum_formatiert())
        pdf_feld = {"titel": ("title", "titel"), "autor": ("author", "autor"),
                    "anbieter": ("author", "autor"), "produkt": ("subject", "thema"),
                    "version": ("keywords", "stichwoerter"), "releasedatum": ("keywords", "stichwoerter"),
                    "stichwoerter": ("keywords", "stichwoerter")}.get(feld)
        if pdf_feld is not None:
            setattr(self.liste.dokument_eigenschaften, pdf_feld[1], zusammen.get(pdf_feld[0], ""))
        self.liste.geaendert_ohne_neuaufbau()
        self._vorschau_aktualisieren()

    def _archiv_geaendert(self, schluessel: str, wert: str) -> None:
        if self._laedt:
            return
        self.liste.dokument_eigenschaften.archiv[schluessel] = wert.strip()
        if schluessel in _SPIEGEL:
            roh = wert.strip()
            if schluessel == "ausgabedatum":
                roh = archivangaben.datum_deuten(roh)
            self._feld_geaendert(_SPIEGEL[schluessel], roh)
        else:
            self.liste.geaendert_ohne_neuaufbau()
            self._vorschau_aktualisieren()

    def _anbieter_geaendert(self, wert: str) -> None:
        if self._laedt:
            return
        self._feld_geaendert("anbieter", wert)
        einstellungen.anbieter_letzter_setzen(wert)

    def feld_setzen(self, schluessel: str, wert: str) -> None:
        """DE: Von aussen (Betrachter: "In Metadaten übernehmen als …")
            einen Wert setzen -- Archivfeld oder "titel"/"autor"/
            "stichwoerter".
        EN: Set a value from outside (viewer: "Take over into metadata as
            …") -- archive field or "titel"/"autor"/"stichwoerter"."""
        if schluessel in self._archiv_felder:
            self._archiv_felder[schluessel].setText(wert)
        elif schluessel == "titel":
            self._titel_feld.setText(wert)
        elif schluessel == "autor":
            self._autor_feld.setText(wert)
        elif schluessel == "stichwoerter":
            self._stichwoerter_feld.setText(wert)

    # -- Automatik / automation ---------------------------------------------

    def _pdf_quellen(self) -> list:
        pfade = []
        for wp in self.liste.seiten():
            if wp.source.kind == "pdf" and wp.source.path not in pfade:
                pfade.append(wp.source.path)
        return pfade

    def _sprachen_erkennen(self) -> None:
        """DE: Sprachen aus der Textebene aller Seiten der Liste erkennen.
        EN: Detect languages from the text layer of all pages in the list."""
        import pymupdf as fitz
        texte: list[str] = []
        seiten = self.liste.seiten()
        schritt = max(1, len(seiten) // 120)
        offen: dict = {}
        try:
            for wp in seiten[::schritt]:
                if wp.source.kind != "pdf":
                    continue
                doc = offen.get(wp.source.path)
                if doc is None:
                    doc = offen[wp.source.path] = fitz.open(wp.source.path)
                texte.append(doc[wp.source.index].get_text())
        except Exception:  # noqa: BLE001
            pass
        finally:
            for doc in offen.values():
                doc.close()
        codes = archivangaben.sprachen_erkennen(texte)
        if not codes:
            einblenden(
                self, self.tr("Sprache erkennen"),
                self.tr("In der Textebene wurde keine Sprache sicher erkannt. Hat das Dokument noch keine "
                        "Textebene, zuerst das Werkzeug „Texterkennung (OCR)“ ausführen."))
            return
        self._archiv_felder["sprachen"].setText(", ".join(codes))

    def _aeltestes_datum(self) -> None:
        daten = [d for d in (archivangaben.aeltestes_datum(p) for p in self._pdf_quellen()) if d is not None]
        if not daten:
            einblenden(self, self.tr("Ausgabedatum"),
                                    self.tr("In den PDF-Dateien der Liste wurde kein Erstellungsdatum gefunden."))
            return
        self._archiv_felder["ausgabedatum"].setText(archivangaben.datum_als_iso(min(daten)))

    # -- Vorschau / preview ---------------------------------------------------

    def _vorschau_aktualisieren(self) -> None:
        archiv = self.liste.dokument_eigenschaften.archiv
        roh = archiv.get("ausgabedatum", "")
        iso = archivangaben.datum_deuten(roh) if roh else ""
        if roh and not iso:
            self._datum_deutung.setText(self.tr("Datum nicht erkannt -- bitte z. B. als 1998-05 eingeben."))
        elif roh:
            self._datum_deutung.setText(self.tr("verstanden als {0}").format(iso))
        else:
            self._datum_deutung.setText("")
        name = self.dateiname_vorschlag()
        self._name_vorschau.setText(
            (name + ".pdf") if name else self.tr("(noch keine Angaben)"))
        self._name_vorschau.setToolTip(self.tr("Nach der Voreinstellung „{0}“ des Namensbaukastens").format(
            einstellungen.namens_voreinstellung_aktiv()))

        felder = self.liste.pdf_metadaten_felder()
        if not felder:
            self._vorschau.setText(self.tr("Noch keine Angaben -- die PDF-Metadaten bleiben leer."))
            return
        beschriftung = {
            "title": self.tr("Titel"),
            "author": self.tr("Autor"),
            "subject": self.tr("Thema"),
            "keywords": self.tr("Stichwörter"),
        }
        zeilen = [f"{beschriftung[schluessel]}: {wert}" for schluessel, wert in felder.items()]
        self._vorschau.setText("\n".join(zeilen))

    def dateiname_vorschlag(self) -> str:
        """DE: Name nach der aktiven Voreinstellung des Namensbaukastens.
        EN: Name according to the name builder's active preset."""
        return namensbaukasten_name(self.liste)


# DE: Felder, die der Betrachter anbietet ("In Metadaten übernehmen als …"):
#     Archivfelder + Titel/Autor/Stichwoerter.
# EN: Fields offered by the viewer ("Take over into metadata as …"):
#     archive fields + title/author/keywords.
UEBERNAHME_FELDER: tuple[tuple[str, str], ...] = tuple(
    (k, archivangaben.BEZEICHNUNG[k]) for k in archivangaben.SCHLUESSEL
) + (("titel", "Titel"), ("autor", "Autor"), ("stichwoerter", "Stichwörter"))


def metadatum_setzen(liste: PageListWidget, schluessel: str, wert: str) -> None:
    """DE: Setzt ein Metadatum im Dokumentmodell (Archivfeld oder Titel/
        Autor/Stichwoerter) inkl. der gespiegelten PDF-Felder und meldet die
        Aenderung -- fuer die Uebernahme aus dem Betrachter.
    EN: Sets a metadata value in the document model (archive field or
        title/author/keywords) including the mirrored PDF fields and
        reports the change -- for taking text over from the viewer."""
    wert = wert.strip()
    eig = liste.dokument_eigenschaften
    roh = liste.dokument_metadaten
    if schluessel in archivangaben.SCHLUESSEL:
        eig.archiv[schluessel] = wert
        if schluessel in _SPIEGEL:
            roh[_SPIEGEL[schluessel]] = archivangaben.datum_deuten(wert) if schluessel == "ausgabedatum" else wert
    elif schluessel in ("titel", "autor", "stichwoerter"):
        roh[schluessel] = wert
    zusammen = pdf_felder(roh, liste._releasedatum_formatiert())
    eig.titel = zusammen.get("title", eig.titel if schluessel != "titel" else "")
    if schluessel in ("autor",):
        eig.autor = zusammen.get("author", "")
    if schluessel in ("geraet",):
        eig.thema = zusammen.get("subject", eig.thema)
    if schluessel in ("version", "ausgabedatum", "stichwoerter"):
        eig.stichwoerter = zusammen.get("keywords", "")
    liste.geaendert_ohne_neuaufbau()


def namens_werte(liste: PageListWidget) -> dict[str, str]:
    """DE: Werte fuer den Namensbaukasten aus dem aktuellen Dokument.
    EN: Values for the name builder from the current document."""
    werte = dict(liste.dokument_eigenschaften.archiv)
    werte["titel"] = liste.dokument_metadaten.get("titel") or liste.dokument_eigenschaften.titel
    seiten = liste.seiten()
    werte["originalname"] = seiten[0].source.path.stem if seiten else ""
    return werte


def namensbaukasten_name(liste: PageListWidget, voreinstellung=None) -> str:
    """DE: Dateiname (ohne Endung) nach `voreinstellung` (Vorgabe: aktive).
    EN: File name (without extension) per `voreinstellung` (default:
        active one)."""
    if voreinstellung is None:
        aktiv = einstellungen.namens_voreinstellung_aktiv()
        alle = einstellungen.namens_voreinstellungen()
        voreinstellung = next((v for v in alle if v.name == aktiv), alle[0])
    return namensbaukasten.name_bauen(voreinstellung, namens_werte(liste), einstellungen.datumsformat(),
                                      einstellungen.datumsmuster(), einstellungen.sprache())
