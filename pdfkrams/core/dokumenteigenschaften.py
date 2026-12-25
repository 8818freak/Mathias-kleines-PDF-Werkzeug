"""
DE: Dokumenteigenschaften wie in Acrobats Dialog "Dokumenteigenschaften"
    (Befehl-D / Strg-D): Beschreibung (Titel, Autor, Thema, Stichwoerter,
    Daten, Anwendung), Ansicht beim Oeffnen (Seitenlayout, Navigations-
    leiste, Startseite, Vergroesserung, Fensteroptionen), Erweitert
    (Sprache, Basis-URL, Leserichtung, Druckvorgaben, schnelle Webanzeige)
    und benutzerdefinierte Info-Schluessel -- dazu nur-lesbare Angaben
    (PDF-Version, Seitengroesse, Dateigroesse, getaggt, Sicherheit,
    Schriften).

    `lesen()` holt alles aus einer vorhandenen PDF (beim Oeffnen einer
    einzelnen Datei, damit "Speichern" nichts davon verliert);
    `anwenden()` schreibt die Einstellungen per pikepdf in eine frisch
    exportierte Datei und haelt dabei die XMP-Metadaten mit dem Info-
    Woerterbuch synchron. Reine Logik, keine Qt-Abhaengigkeit.

EN: Document properties as in Acrobat's "Document Properties" dialog
    (Cmd-D / Ctrl-D): description (title, author, subject, keywords,
    dates, application), initial view (page layout, navigation pane,
    start page, magnification, window options), advanced (language, base
    URL, reading direction, print presets, fast web view) and custom info
    keys -- plus read-only facts (PDF version, page size, file size,
    tagged, security, fonts).

    `lesen()` fetches everything from an existing PDF (when opening a
    single file, so that "Save" loses none of it); `anwenden()` writes
    the settings into a freshly exported file via pikepdf, keeping the XMP
    metadata in sync with the Info dictionary. Pure logic, no Qt
    dependency.
"""

from __future__ import annotations

import copy
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pikepdf
from pikepdf import Array, Dictionary, Name, String

from . import archivangaben
from .passwortschutz import SicherheitsEinstellung, sicherheit_aus_pdf

# DE: Auswahllisten (PDF-Wert -> deutscher Anzeigename). Leerer Wert =
#     "Standard" = Eintrag wird nicht gesetzt bzw. entfernt.
# EN: Choice lists (PDF value -> German display name). Empty value =
#     "default" = entry not set resp. removed.
SEITENLAYOUTS = {
    "": "Standard",
    "SinglePage": "Einzelne Seite",
    "OneColumn": "Einzelne Seite fortlaufend",
    "TwoPageLeft": "Doppelseiten nebeneinander (ohne einzelne Startseite)",
    "TwoColumnLeft": "Doppelseiten fortlaufend (ohne einzelne Startseite)",
    "TwoPageRight": "Doppelseiten nebeneinander, Startseite (Deckblatt) einzeln",
    "TwoColumnRight": "Doppelseiten fortlaufend, Startseite (Deckblatt) einzeln",
}
NAVIGATION = {
    "": "Nur Seite (Standard)",
    "UseNone": "Nur Seite",
    "UseOutlines": "Lesezeichen-Fenster und Seite",
    "UseThumbs": "Seitenminiaturen und Seite",
    "UseAttachments": "Anlagen-Fenster und Seite",
    "UseOC": "Ebenen-Fenster und Seite",
    "FullScreen": "Vollbildmodus",
}
VERGROESSERUNGEN = {
    "": "Standard",
    "Fit": "Fenstergröße (ganze Seite)",
    "FitH": "Fensterbreite",
    "FitV": "Fensterhöhe",
    "FitBH": "Sichtbare Breite",
    "100": "Tatsächliche Größe (100 %)",
    "zoom": "Zoomfaktor (siehe Feld)",
}
LESERICHTUNG = {"": "Standard", "L2R": "Links nach rechts", "R2L": "Rechts nach links"}
DRUCKSKALIERUNG = {"": "Standard", "AppDefault": "Anwendungsstandard", "None": "Keine (Originalgröße)"}
DUPLEX = {
    "": "Standard",
    "Simplex": "Einseitig",
    "DuplexFlipShortEdge": "Beidseitig, kurze Kante wenden",
    "DuplexFlipLongEdge": "Beidseitig, lange Kante wenden",
}
FENSTEROPTIONEN = (
    ("FitWindow", "Fenstergröße an erste Seite anpassen"),
    ("CenterWindow", "Fenster auf Bildschirm zentrieren"),
    ("DisplayDocTitle", "Dokumenttitel statt Dateiname anzeigen"),
    ("HideMenubar", "Menüleiste ausblenden"),
    ("HideToolbar", "Werkzeugleisten ausblenden"),
    ("HideWindowUI", "Fenstersteuerelemente ausblenden"),
)
# DE: Diese Info-Schluessel werden in eigenen Feldern bearbeitet und
#     tauchen deshalb NICHT unter "Benutzerdefiniert" auf.
# EN: These Info keys are edited in dedicated fields and therefore do NOT
#     show up under "Custom".
_STANDARD_INFO = {"/Title", "/Author", "/Subject", "/Keywords", "/Creator", "/Producer",
                  "/CreationDate", "/ModDate", "/Trapped"}


# DE: Felder der Ansichts-/Druckvorgaben (fuer ansicht_uebernehmen).
# EN: Fields of the view/print presets (for ansicht_uebernehmen).
ANSICHT_FELDER = ("seitenlayout", "navigation", "startseite", "vergroesserung", "zoom_prozent", "fenster",
                  "leserichtung", "druckskalierung", "duplex", "papierquelle_nach_groesse", "kopien")


@dataclass
class Dokumenteigenschaften:
    """DE: Bearbeitbare, dokumentweite Eigenschaften (alles Text/Zahl/
        Wahrheitswert, damit es leicht kopierbar und in Qt-Feldern
        darstellbar ist).
    EN: Editable, document-wide properties (all text/number/boolean, so
        it's easy to copy and to show in Qt fields)."""

    titel: str = ""
    autor: str = ""
    thema: str = ""
    stichwoerter: str = ""
    anwendung: str = ""  # DE: /Creator (Acrobat: "Anwendung") / EN: /Creator ("Application")
    erstellt: datetime | None = None  # DE: None = beim Speichern "jetzt" / EN: None = "now" on save
    geaendert: datetime | None = None
    # DE: Nur wenn True, wird `geaendert` so gespeichert -- sonst setzt
    #     jedes Speichern das Aenderungsdatum auf "jetzt" (wie ueblich).
    # EN: Only if True is `geaendert` saved as is -- otherwise every save
    #     sets the modification date to "now" (as usual).
    geaendert_manuell: bool = False
    # Ansicht beim Oeffnen / initial view
    seitenlayout: str = ""
    navigation: str = ""
    startseite: int = 1  # DE: 1-basiert / EN: 1-based
    vergroesserung: str = ""
    zoom_prozent: int = 100
    fenster: dict[str, bool] = field(default_factory=dict)
    # Erweitert / advanced
    sprache: str = ""
    basis_url: str = ""
    leserichtung: str = ""
    druckskalierung: str = ""
    duplex: str = ""
    papierquelle_nach_groesse: bool = False
    kopien: int = 0  # DE: 0 = nicht gesetzt / EN: 0 = not set
    schnelle_webanzeige: bool = False
    # Benutzerdefiniert / custom
    benutzerdefiniert: dict[str, str] = field(default_factory=dict)
    # DE: Archivangaben (Geraet, Dokumentart, Sprachen, Ausgabedatum ...),
    #     siehe core/archivangaben.py -- eigene Info-Schluessel + XMP.
    # EN: Archive details (device, document type, languages, issue date
    #     ...), see core/archivangaben.py -- own Info keys + XMP.
    archiv: dict[str, str] = field(default_factory=archivangaben.leere_angaben)
    # DE: Sicherheit beim Speichern (Reiter "Sicherheit", siehe
    #     core/passwortschutz.py SicherheitsEinstellung). None = nie
    #     festgelegt = ohne Schutz speichern. Wird NICHT von anwenden()
    #     geschrieben, sondern danach von der GUI (gui/widgets/
    #     sicherheit_speichern.py).
    # EN: Security on saving ("Security" tab, see core/passwortschutz.py
    #     SicherheitsEinstellung). None = never set = save unprotected. NOT
    #     written by anwenden(), but afterwards by the GUI (gui/widgets/
    #     sicherheit_speichern.py).
    sicherheit: SicherheitsEinstellung | None = None

    def kopie(self) -> "Dokumenteigenschaften":
        return copy.deepcopy(self)

    def ansicht_uebernehmen(self, quelle: "Dokumenteigenschaften") -> None:
        """DE: Nur die Ansichts- und Druckvorgaben (Ansicht beim Oeffnen,
            Fensteroptionen, Leserichtung, Druckdialog) aus `quelle`
            uebernehmen -- beim Zusammenfuegen mehrerer Dateien gelten die
            der ersten Datei; Titel/Autor usw. bleiben unberuehrt.
        EN: Take over only the view and print presets (initial view, window
            options, reading direction, print dialog) from `quelle` -- when
            combining several files those of the first file apply;
            title/author etc. stay untouched."""
        for feld in ANSICHT_FELDER:
            setattr(self, feld, copy.deepcopy(getattr(quelle, feld)))


@dataclass
class DokumentInfo:
    """DE: Nur-lesbare Angaben zu einer vorhandenen PDF-Datei.
    EN: Read-only facts about an existing PDF file."""

    pfad: Path | None = None
    pdf_version: str = ""
    seitenzahl: int = 0
    seitengroesse_pt: tuple[float, float] | None = None
    dateigroesse: int = 0
    getaggt: bool = False
    linearisiert: bool = False
    erzeuger: str = ""  # DE: /Producer / EN: /Producer
    verschluesselt: bool = False
    verschluesselung: str = ""
    rechte: dict[str, bool] = field(default_factory=dict)
    fehler: str = ""


def _text(wert) -> str:
    try:
        return str(wert)
    except Exception:  # noqa: BLE001
        return ""


def _datum_lesen(wert) -> datetime | None:
    if wert is None:
        return None
    try:
        return pikepdf.models.metadata.decode_pdf_date(_text(wert))
    except Exception:  # noqa: BLE001
        return None


def _name(wert) -> str:
    text = _text(wert)
    return text[1:] if text.startswith("/") else text


def lesen(pfad: Path, passwort: str = "") -> tuple[Dokumenteigenschaften, DokumentInfo]:
    """
    DE: Liest Eigenschaften + Info aus einer PDF. Bei einer nicht zu
        oeffnenden (z. B. mit Oeffnungspasswort geschuetzten) Datei kommen
        leere Eigenschaften und `info.fehler` zurueck -- nie eine Ausnahme.
    EN: Reads properties + info from a PDF. For a file that can't be
        opened (e.g. protected by an open password) empty properties and
        `info.fehler` are returned -- never an exception.
    """
    eig = Dokumenteigenschaften()
    info = DokumentInfo(pfad=pfad)
    try:
        info.dateigroesse = pfad.stat().st_size
    except OSError:
        pass
    try:
        pdf = pikepdf.open(pfad, password=passwort)
    except pikepdf.PasswordError:
        info.verschluesselt = True
        info.fehler = "Die Datei ist mit einem Öffnungspasswort geschützt."
        return eig, info
    except Exception as exc:  # noqa: BLE001
        info.fehler = str(exc)
        return eig, info

    with pdf:
        di = pdf.docinfo
        eig.titel = _text(di.get("/Title", ""))
        eig.autor = _text(di.get("/Author", ""))
        eig.thema = _text(di.get("/Subject", ""))
        eig.stichwoerter = _text(di.get("/Keywords", ""))
        eig.anwendung = _text(di.get("/Creator", ""))
        eig.erstellt = _datum_lesen(di.get("/CreationDate"))
        eig.geaendert = _datum_lesen(di.get("/ModDate"))
        info.erzeuger = _text(di.get("/Producer", ""))
        for schluessel, wert in di.items():
            if schluessel not in _STANDARD_INFO and schluessel not in archivangaben.INFO_SCHLUESSEL:
                eig.benutzerdefiniert[schluessel.lstrip("/")] = _text(wert)

        eig.archiv = archivangaben.aus_pdf_lesen(pdf)

        root = pdf.Root
        eig.seitenlayout = _name(root.get("/PageLayout", ""))
        if eig.seitenlayout not in SEITENLAYOUTS:
            eig.seitenlayout = ""
        eig.navigation = _name(root.get("/PageMode", ""))
        if eig.navigation not in NAVIGATION:
            eig.navigation = ""
        _oeffnen_aktion_lesen(pdf, eig)
        vp = root.get("/ViewerPreferences")
        if isinstance(vp, Dictionary):
            for schluessel, _anzeige in FENSTEROPTIONEN:
                if bool(vp.get("/" + schluessel, False)):
                    eig.fenster[schluessel] = True
            eig.leserichtung = _name(vp.get("/Direction", ""))
            eig.druckskalierung = _name(vp.get("/PrintScaling", ""))
            eig.duplex = _name(vp.get("/Duplex", ""))
            eig.papierquelle_nach_groesse = bool(vp.get("/PickTrayByPDFSize", False))
            try:
                eig.kopien = int(vp.get("/NumCopies", 0))
            except (TypeError, ValueError):
                eig.kopien = 0
        eig.sprache = _text(root.get("/Lang", ""))
        uri = root.get("/URI")
        if isinstance(uri, Dictionary):
            eig.basis_url = _text(uri.get("/Base", ""))

        info.pdf_version = pdf.pdf_version
        info.seitenzahl = len(pdf.pages)
        if info.seitenzahl:
            seite = pdf.pages[0]
            kasten = [float(v) for v in seite.cropbox]
            breite, hoehe = abs(kasten[2] - kasten[0]), abs(kasten[3] - kasten[1])
            if int(seite.obj.get("/Rotate", 0)) % 180:
                breite, hoehe = hoehe, breite
            info.seitengroesse_pt = (breite, hoehe)
        markinfo = root.get("/MarkInfo")
        info.getaggt = bool(isinstance(markinfo, Dictionary) and markinfo.get("/Marked", False)) \
            or "/StructTreeRoot" in root
        info.linearisiert = pdf.is_linearized
        eig.schnelle_webanzeige = info.linearisiert
        info.verschluesselt = pdf.is_encrypted
        if pdf.is_encrypted:
            enc = pdf.encryption
            # DE: pikepdf 10 kennt kein `enc.stream` mehr (warf AttributeError).
            # EN: pikepdf 10 no longer has `enc.stream` (raised AttributeError).
            methode = str(getattr(enc, "stream_method", "")).rsplit(".", 1)[-1]
            art = "AES" if "aes" in methode.lower() else "RC4"
            info.verschluesselung = f"{art}, {enc.bits} Bit, R{enc.R}"
            eig.sicherheit = sicherheit_aus_pdf(pdf)
        erlaubt = pdf.allow
        info.rechte = {
            "Drucken": bool(erlaubt.print_lowres),
            "Drucken in hoher Qualität": bool(erlaubt.print_highres),
            "Dokument ändern": bool(erlaubt.modify_other),
            "Seiten einfügen/löschen/drehen": bool(erlaubt.modify_assembly),
            "Inhalt kopieren": bool(erlaubt.extract),
            "Inhalt für Barrierefreiheit": bool(erlaubt.accessibility),
            "Kommentieren": bool(erlaubt.modify_annotation),
            "Formularfelder ausfüllen": bool(erlaubt.modify_form),
        }
    return eig, info


def _oeffnen_aktion_lesen(pdf: pikepdf.Pdf, eig: Dokumenteigenschaften) -> None:
    aktion = pdf.Root.get("/OpenAction")
    if not isinstance(aktion, Array) or len(aktion) < 2:
        return
    try:
        ziel = aktion[0]
        for i, seite in enumerate(pdf.pages):
            if seite.obj.objgen == ziel.objgen:
                eig.startseite = i + 1
                break
    except Exception:  # noqa: BLE001
        pass
    art = _name(aktion[1])
    if art == "XYZ" and len(aktion) >= 5:
        try:
            zoom = float(aktion[4])
        except (TypeError, ValueError):
            zoom = 0.0
        if zoom > 0:
            eig.vergroesserung = "100" if abs(zoom - 1.0) < 1e-6 else "zoom"
            eig.zoom_prozent = round(zoom * 100)
    elif art in VERGROESSERUNGEN:
        eig.vergroesserung = art


def _setzen_oder_loeschen(woerterbuch: Dictionary, schluessel: str, wert) -> None:
    if wert in (None, "", False, 0):
        if schluessel in woerterbuch:
            del woerterbuch[schluessel]
    else:
        woerterbuch[schluessel] = wert


def info_felder(eig: Dokumenteigenschaften) -> dict[str, str]:
    """DE: Die vier PDF-Standardfelder als dict fuer fitz.set_metadata().
    EN: The four standard PDF fields as a dict for fitz.set_metadata()."""
    ergebnis = {}
    for schluessel, wert in (("title", eig.titel), ("author", eig.autor),
                             ("subject", eig.thema), ("keywords", eig.stichwoerter)):
        if wert:
            ergebnis[schluessel] = wert
    return ergebnis


def anwenden(pfad: Path, eig: Dokumenteigenschaften, erzeuger: str) -> None:
    """
    DE: Schreibt `eig` in die (unverschluesselte, frisch exportierte) PDF
        `pfad` -- an Ort und Stelle. `erzeuger` landet in /Producer (das
        Programm selbst); /Creator ("Anwendung") ist frei waehlbar und
        faellt sonst ebenfalls auf `erzeuger` zurueck. XMP-Metadaten
        werden aus dem Info-Woerterbuch neu befuellt, so dass beide
        dieselben Werte zeigen (Acrobat liest bevorzugt XMP).
    EN: Writes `eig` into the (unencrypted, freshly exported) PDF `pfad`
        -- in place. `erzeuger` goes into /Producer (the program itself);
        /Creator ("Application") is freely choosable and otherwise also
        falls back to `erzeuger`. XMP metadata is refilled from the Info
        dictionary so both show the same values (Acrobat prefers XMP).
    """
    with pikepdf.open(pfad, allow_overwriting_input=True) as pdf:
        di = pdf.docinfo
        jetzt = datetime.now().astimezone()
        werte = {
            "/Title": eig.titel, "/Author": eig.autor, "/Subject": eig.thema,
            "/Keywords": eig.stichwoerter, "/Creator": eig.anwendung or erzeuger,
            "/Producer": erzeuger,
        }
        for schluessel, wert in werte.items():
            _setzen_oder_loeschen(di, schluessel, String(wert) if wert else "")
        di["/CreationDate"] = String(pikepdf.models.metadata.encode_pdf_date(eig.erstellt or jetzt))
        moddatum = eig.geaendert if (eig.geaendert_manuell and eig.geaendert) else jetzt
        di["/ModDate"] = String(pikepdf.models.metadata.encode_pdf_date(moddatum))
        for schluessel in [k for k in di.keys() if k not in _STANDARD_INFO]:
            del di[schluessel]
        for schluessel, wert in eig.benutzerdefiniert.items():
            schluessel = schluessel.strip().lstrip("/").replace(" ", "_")
            if (schluessel and ("/" + schluessel) not in _STANDARD_INFO
                    and ("/" + schluessel) not in archivangaben.INFO_SCHLUESSEL):
                di["/" + schluessel] = String(wert)
        archivangaben.in_pdf_schreiben(pdf, eig.archiv)
        # DE: Ohne eigene Dokumentsprache die erste Archivsprache als /Lang.
        # EN: Without an own document language, the first archive language as /Lang.
        if not eig.sprache:
            codes = archivangaben.sprachen_liste(eig.archiv.get("sprachen", ""))
            if codes:
                eig = eig.kopie()
                eig.sprache = codes[0]

        root = pdf.Root
        _setzen_oder_loeschen(root, "/PageLayout", Name("/" + eig.seitenlayout) if eig.seitenlayout else "")
        _setzen_oder_loeschen(root, "/PageMode", Name("/" + eig.navigation) if eig.navigation else "")
        _setzen_oder_loeschen(root, "/Lang", String(eig.sprache) if eig.sprache else "")
        if eig.basis_url:
            root["/URI"] = Dictionary(Base=String(eig.basis_url))
        elif "/URI" in root:
            del root["/URI"]

        seiten = len(pdf.pages)
        if seiten and (eig.vergroesserung or eig.startseite > 1):
            seite = pdf.pages[max(0, min(seiten, eig.startseite) - 1)].obj
            art = eig.vergroesserung
            if art in ("Fit",):
                root["/OpenAction"] = Array([seite, Name.Fit])
            elif art in ("FitH", "FitBH"):
                root["/OpenAction"] = Array([seite, Name("/" + art), None])
            elif art == "FitV":
                root["/OpenAction"] = Array([seite, Name.FitV, None])
            elif art in ("100", "zoom"):
                zoom = 1.0 if art == "100" else max(1, eig.zoom_prozent) / 100.0
                root["/OpenAction"] = Array([seite, Name.XYZ, None, None, zoom])
            else:
                root["/OpenAction"] = Array([seite, Name.XYZ, None, None, None])
        elif "/OpenAction" in root:
            del root["/OpenAction"]

        vp = Dictionary()
        for schluessel, _anzeige in FENSTEROPTIONEN:
            if eig.fenster.get(schluessel):
                vp["/" + schluessel] = True
        if eig.leserichtung:
            vp["/Direction"] = Name("/" + eig.leserichtung)
        if eig.druckskalierung:
            vp["/PrintScaling"] = Name("/" + eig.druckskalierung)
        if eig.duplex:
            vp["/Duplex"] = Name("/" + eig.duplex)
        if eig.papierquelle_nach_groesse:
            vp["/PickTrayByPDFSize"] = True
        if eig.kopien > 1:
            vp["/NumCopies"] = eig.kopien
        if len(vp):
            root["/ViewerPreferences"] = vp
        elif "/ViewerPreferences" in root:
            del root["/ViewerPreferences"]

        with pdf.open_metadata(set_pikepdf_as_editor=False) as meta, warnings.catch_warnings():
            # DE: Eigene Info-Schluessel haben kein XMP-Gegenstueck --
            #     pikepdf warnt dann nur, das ist erwartet.
            # EN: Custom Info keys have no XMP counterpart -- pikepdf only
            #     warns about that, which is expected.
            warnings.simplefilter("ignore", UserWarning)
            meta.load_from_docinfo(pdf.docinfo, delete_missing=True)
            if eig.sprache:
                meta["dc:language"] = [eig.sprache]
            meta["xmp:CreatorTool"] = eig.anwendung or erzeuger
            meta["pdf:Producer"] = erzeuger
            archivangaben.xmp_schreiben(meta, eig.archiv)
        pdf.save(pfad, linearize=eig.schnelle_webanzeige)


def schriften(pfade_und_seiten: list[tuple[Path, int]], grenze: int = 3000) -> list[dict]:
    """
    DE: Liste der in den angegebenen PDF-Seiten benutzten Schriften
        (Acrobat-Reiter "Schriften"): Name, Typ, Kodierung, eingebettet,
        Untergruppe. Hoechstens `grenze` Seiten werden untersucht (sehr
        lange Dokumente).
    EN: List of fonts used in the given PDF pages (Acrobat's "Fonts" tab):
        name, type, encoding, embedded, subset. At most `grenze` pages are
        examined (very long documents).
    """
    import pymupdf as fitz

    gefunden: dict[tuple, dict] = {}
    offen: dict[Path, fitz.Document] = {}
    try:
        for pfad, index in pfade_und_seiten[:grenze]:
            if pfad not in offen:
                try:
                    offen[pfad] = fitz.open(pfad)
                except Exception:  # noqa: BLE001
                    continue
            doc = offen[pfad]
            if index >= doc.page_count:
                continue
            for xref, endung, typ, basisname, _name, kodierung, *_rest in doc[index].get_fonts(full=True):
                schluessel = (pfad, xref)
                if schluessel in gefunden:
                    continue
                untergruppe = len(basisname) > 7 and basisname[6] == "+"
                gefunden[schluessel] = {
                    "name": basisname[7:] if untergruppe else basisname,
                    "typ": typ,
                    "kodierung": kodierung,
                    "eingebettet": endung not in ("n/a", ""),
                    "untergruppe": untergruppe,
                    "datei": pfad.name,
                }
    finally:
        for doc in offen.values():
            doc.close()
    return sorted(gefunden.values(), key=lambda s: (s["name"].lower(), s["datei"]))


def eigenschaften_mit_metadaten(eig: Dokumenteigenschaften,
                                metadaten: dict[str, str] | None) -> Dokumenteigenschaften:
    """DE: Kopie von `eig`, in der Titel/Autor/Thema/Stichwoerter aus
        `metadaten` (fitz-Schluessel title/author/subject/keywords) Vorrang
        haben, wo sie gesetzt sind.
    EN: Copy of `eig` in which title/author/subject/keywords from
        `metadaten` (fitz keys title/author/subject/keywords) take
        precedence where set."""
    ergebnis = eig.kopie()
    for schluessel, attribut in (("title", "titel"), ("author", "autor"),
                                 ("subject", "thema"), ("keywords", "stichwoerter")):
        if metadaten and metadaten.get(schluessel):
            setattr(ergebnis, attribut, metadaten[schluessel])
    return ergebnis
