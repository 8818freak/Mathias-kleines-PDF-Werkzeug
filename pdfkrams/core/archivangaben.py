"""
DE: Archivangaben -- eigene Metadatenfelder eines Dokuments, vor allem als
    Bausteine fuer den Dateinamen (Namensbaukasten, core/namensbaukasten.py):
    Ausgabedatum des Originals, Sprache(n), Dokumentart, Geraet/Produkt,
    uebergeordnetes Produkt, Hersteller, Vertriebsmarke, SW-/FW-Version,
    Ausgabestand. Gespeichert doppelt, damit andere Programme sie auch
    sehen: als eigene Schluessel im Info-Woerterbuch UND in einem eigenen
    XMP-Namensraum. Dazu: aeltestes Erstellungsdatum einer PDF ermitteln,
    Sprache(n) aus der Textebene erkennen, Datumseingaben deuten. Keine
    Qt-Abhaengigkeit.

EN: Archive details -- custom metadata fields of a document, mainly as
    building blocks for the file name (name builder,
    core/namensbaukasten.py): issue date of the original, language(s),
    document type, device/product, parent product, manufacturer, brand,
    software/firmware version, revision. Stored twice so other programs
    can see them too: as custom keys in the Info dictionary AND in a
    custom XMP namespace. Plus: finding the oldest creation date of a PDF,
    detecting language(s) from the text layer, parsing date input. No Qt
    dependency.
"""

from __future__ import annotations

import re
import warnings
from collections import Counter
from datetime import datetime
from pathlib import Path

import pikepdf
from lxml import etree

# DE: Eigener XMP-Namensraum des Programms.
# EN: The program's own XMP namespace.
XMP_NS = "https://www.telefonanleitungen.de/ns/pdfwerkzeug/1.0/"
XMP_PRAEFIX = "pdfwz"
etree.register_namespace(XMP_PRAEFIX, XMP_NS)

# DE: (Schluessel, deutsche Bezeichnung, Info-Schluessel, XMP-Name). Die
#     Bezeichnung wird in der Oberflaeche per tr() uebersetzt.
#     Bezugskette (seit 2.0, alles optional): Geraet + Version (z. B.
#     Systemtelefon mit eigener Firmware), uebergeordnetes Produkt + Version
#     (z. B. die Telefonanlage, an der es betrieben wird, mit SW-Stand),
#     Erweiterung + Version (z. B. Zusatzmodul des Systemtelefons).
#     Schluessel/Info-/XMP-Namen von Geraet und Version sind die bisherigen
#     ("Produkt"/"SW-/FW-Version") -- aeltere Dateien lesen sich daher
#     unveraendert als Geraet/Version (Migration ohne Umschreiben).
# EN: (key, German label, Info key, XMP name). The label is translated in
#     the UI via tr().
#     Reference chain (since 2.0, all optional): device + version (e.g. a
#     system phone with its own firmware), parent product + version (e.g.
#     the PBX it runs on, with software level), extension + version (e.g.
#     an add-on module of the system phone). Keys/Info/XMP names of device
#     and version are the previous ones ("Product"/"SW/FW version") -- older
#     files therefore read unchanged as device/version (migration without
#     rewriting).
FELDER: tuple[tuple[str, str, str, str], ...] = (
    ("geraet", "Gerät", "/Product", "Product"),
    ("version", "Version (Gerät)", "/SoftwareVersion", "SoftwareVersion"),
    ("uebergeordnet", "Übergeordnetes Produkt", "/ParentProduct", "ParentProduct"),
    ("uebergeordnet_version", "Version (übergeordnetes Produkt)", "/ParentProductVersion", "ParentProductVersion"),
    ("erweiterung", "Erweiterung", "/Extension", "Extension"),
    ("erweiterung_version", "Version (Erweiterung)", "/ExtensionVersion", "ExtensionVersion"),
    ("dokumentart", "Dokumentart", "/DocType", "DocumentType"),
    ("sprachen", "Sprache(n)", "/DocLanguages", "Languages"),
    ("ausgabedatum", "Ausgabedatum", "/IssueDate", "IssueDate"),
    ("ausgabestand", "Ausgabestand", "/Revision", "Revision"),
    ("hersteller", "Hersteller", "/Manufacturer", "Manufacturer"),
    ("marke", "Vertriebsmarke", "/Brand", "Brand"),
)
SCHLUESSEL = tuple(f[0] for f in FELDER)
INFO_SCHLUESSEL = {f[2] for f in FELDER}
BEZEICHNUNG = {f[0]: f[1] for f in FELDER}

# DE: Vorschlaege fuer die Dokumentart (frei ergaenzbar).
# EN: Suggestions for the document type (freely extendable).
DOKUMENTARTEN = (
    "Bedienungsanleitung", "Kurzanleitung", "Servicehandbuch", "Installationsanleitung",
    "Montageanleitung", "Programmieranleitung", "Datenblatt", "Flyer", "Prospekt", "Preisliste",
    "Schaltplan", "Ersatzteilliste", "Technische Beschreibung", "Übersichtsbeschreibung",
    "Konformitätserklärung", "Sicherheitshinweise", "Software", "Firmware", "Katalog",
)

# DE: Sprachcodes (ISO 639-1) -> Anzeigename.
# EN: Language codes (ISO 639-1) -> display name.
SPRACHNAMEN = {
    "de": "Deutsch", "en": "Englisch", "fr": "Französisch", "it": "Italienisch",
    "es": "Spanisch", "nl": "Niederländisch", "pt": "Portugiesisch", "sv": "Schwedisch",
    "da": "Dänisch", "no": "Norwegisch", "fi": "Finnisch", "pl": "Polnisch",
    "cs": "Tschechisch", "hu": "Ungarisch", "tr": "Türkisch", "el": "Griechisch",
    "ru": "Russisch",
}


def leere_angaben() -> dict[str, str]:
    """DE: Frisches dict mit allen Feldern leer.
    EN: Fresh dict with all fields empty."""
    return {k: "" for k in SCHLUESSEL}


def _text(wert) -> str:
    try:
        return str(wert).strip()
    except Exception:  # noqa: BLE001
        return ""


# -- Lesen/Schreiben / reading/writing -----------------------------------------

def aus_pdf_lesen(pdf: pikepdf.Pdf) -> dict[str, str]:
    """DE: Liest die Archivangaben aus einer geoeffneten PDF -- XMP hat
        Vorrang, Info-Woerterbuch als Rueckfall.
    EN: Reads the archive details from an open PDF -- XMP takes
        precedence, Info dictionary as fallback."""
    angaben = leere_angaben()
    di = pdf.docinfo
    for schluessel, _bez, info, _xmp in FELDER:
        if info in di:
            angaben[schluessel] = _text(di[info])
    try:
        meta = pdf.open_metadata()
        for schluessel, _bez, _info, xmp in FELDER:
            wert = meta.get("{%s}%s" % (XMP_NS, xmp))
            if wert:
                angaben[schluessel] = _text(wert)
    except Exception:  # noqa: BLE001 -- defektes XMP: Info reicht / broken XMP: Info suffices
        pass
    return angaben


def lesen(pfad: Path) -> dict[str, str]:
    """DE: Archivangaben einer PDF-Datei (leer bei Fehlern).
    EN: Archive details of a PDF file (empty on errors)."""
    try:
        with pikepdf.open(pfad) as pdf:
            return aus_pdf_lesen(pdf)
    except Exception:  # noqa: BLE001
        return leere_angaben()


def in_pdf_schreiben(pdf: pikepdf.Pdf, angaben: dict[str, str]) -> None:
    """DE: Schreibt die Angaben ins Info-Woerterbuch (leere Felder werden
        entfernt). Das XMP gleicht xmp_schreiben() an -- getrennt, weil der
        Aufrufer das XMP meist ohnehin gerade geoeffnet hat.
    EN: Writes the details into the Info dictionary (empty fields are
        removed). XMP is synced by xmp_schreiben() -- separate because the
        caller usually has the XMP open anyway."""
    di = pdf.docinfo
    for schluessel, _bez, info, _xmp in FELDER:
        wert = (angaben.get(schluessel) or "").strip()
        if wert:
            di[info] = pikepdf.String(wert)
        elif info in di:
            del di[info]


def xmp_schreiben(meta, angaben: dict[str, str]) -> None:
    """DE: Schreibt die Angaben in den eigenen XMP-Namensraum (`meta` =
        offenes pikepdf-PdfMetadata). Sprachen zusaetzlich nach dc:language.
    EN: Writes the details into the own XMP namespace (`meta` = open
        pikepdf PdfMetadata). Languages additionally to dc:language."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        for schluessel, _bez, _info, xmp in FELDER:
            name = "{%s}%s" % (XMP_NS, xmp)
            wert = (angaben.get(schluessel) or "").strip()
            if wert:
                meta[name] = wert
            elif name in meta:
                del meta[name]
        codes = sprachen_liste(angaben.get("sprachen", ""))
        if codes:
            meta["dc:language"] = codes


# -- Sprachen / languages ---------------------------------------------------------

def sprachen_liste(text: str) -> list[str]:
    """DE: "de, EN fr" -> ["de", "en", "fr"] (Reihenfolge bleibt, doppelte weg).
    EN: "de, EN fr" -> ["de", "en", "fr"] (order kept, duplicates removed)."""
    ergebnis: list[str] = []
    for teil in re.split(r"[\s,;/|]+", text or ""):
        teil = teil.strip().lower()
        if teil and teil not in ergebnis:
            ergebnis.append(teil)
    return ergebnis


def sprachkennung_archiv(text: str) -> str:
    """
    DE: Sprachkennung fuer das Archivschema: zweibuchstabig gross,
        Deutsch allein bekommt KEINE Kennung; bei mehreren Sprachen mit
        Deutsch steht DE vorn ("DE EN FR"), sonst in der angegebenen
        Reihenfolge ("EN FR").
    EN: Language tag for the archive scheme: two upper-case letters,
        German alone gets NO tag; with several languages including German,
        DE comes first ("DE EN FR"), otherwise in the given order
        ("EN FR").
    """
    codes = sprachen_liste(text)
    if not codes or codes == ["de"]:
        return ""
    if "de" in codes:
        codes = ["de"] + [c for c in codes if c != "de"]
    return " ".join(c.upper() for c in codes)


# DE: Haeufige Funktionswoerter je Sprache -- reicht fuer Anleitungen und
#     Datenblaetter voellig aus und braucht keine Zusatzbibliothek.
# EN: Frequent function words per language -- fully sufficient for manuals
#     and data sheets and needs no extra library.
_STOPPWOERTER = {
    "de": "der die das und ist nicht mit sie den ein eine einer auf für von zu im dem des sich auch wird werden oder bei nach wenn kann aus durch über drücken taste sind wie diese dieser nur noch",
    "en": "the and is to of in for with on that this you your be are or by as it not can from press when will an if at which all use button these then",
    "fr": "le la les et des est une un pour dans du que qui sur pas par vous avec au ce sont ou plus appuyez touche votre être cette peut aux",
    "it": "il di che la le per un una del della non con sono si gli dei al nel tasto premere questo essere può alla delle anche",
    "es": "el la los las de que y en un una para con por del se es no al pulse tecla su este puede como más está son",
    "nl": "de het een en van is dat op te in voor met niet zijn er wordt aan bij deze toets druk u uw kan als ook naar",
    "pt": "o a os as de que e do da em um uma para com não por se no na dos das tecla prima pode este é",
    "sv": "och att det som en är på för med av till inte den har de om ett kan tryck knappen du eller",
    "da": "og at det som en er på for med af til ikke den har de om et kan tryk knappen du eller",
    "no": "og at det som en er på for med av til ikke den har de om et kan trykk knappen du eller",
    "fi": "ja on ei se että hän oli mutta kun niin myös tai jos sekä paina painike voi tämä",
    "pl": "i w nie na się z do że jest to o jak po co dla przez naciśnij przycisk może lub",
    "cs": "a v se na je to že z do s o jako pro by tak ale stiskněte tlačítko může nebo",
    "hu": "a az és hogy nem is egy ez de meg van csak mint vagy nyomja gomb lehet",
    "tr": "ve bir bu da de için ile çok gibi daha olarak tuşuna basın veya",
}
_STOPPWOERTER_SATZ = {sprache: set(woerter.split()) for sprache, woerter in _STOPPWOERTER.items()}
_WORT = re.compile(r"[^\W\d_]+", re.UNICODE)


def _sprache_eines_abschnitts(woerter: list[str]) -> str | None:
    treffer = Counter()
    for wort in woerter:
        for sprache, satz in _STOPPWOERTER_SATZ.items():
            if wort in satz:
                treffer[sprache] += 1
    if not treffer:
        return None
    (erste, n1), *rest = treffer.most_common(2) + [("", 0)]
    n2 = rest[0][1] if rest else 0
    if n1 >= 4 and n1 >= 1.4 * n2:
        return erste
    return None


def sprachen_erkennen(texte: list[str], abschnitt_woerter: int = 150,
                      mindestanteil: float = 0.08) -> list[str]:
    """
    DE: Erkennt die Sprache(n) eines Dokuments aus seinen Seitentexten.
        Jede Seite wird in Abschnitte zu ~`abschnitt_woerter` Woertern
        geteilt (mehrsprachige Seiten!), jeder Abschnitt bekommt die
        Sprache mit den meisten Funktionswoertern. Gemeldet werden alle
        Sprachen mit mindestens `mindestanteil` der erkannten Abschnitte,
        die haeufigste zuerst. Leere Liste = nichts Sicheres erkannt.
    EN: Detects the language(s) of a document from its page texts. Every
        page is split into chunks of ~`abschnitt_woerter` words
        (multilingual pages!), every chunk gets the language with the most
        function words. Reported are all languages with at least
        `mindestanteil` of the recognised chunks, most frequent first.
        Empty list = nothing reliable recognised.
    """
    zaehler = Counter()
    for text in texte:
        woerter = [w.lower() for w in _WORT.findall(text or "")]
        for start in range(0, len(woerter), abschnitt_woerter):
            teil = woerter[start:start + abschnitt_woerter]
            if len(teil) < 20 and start > 0:
                continue
            sprache = _sprache_eines_abschnitts(teil)
            if sprache:
                zaehler[sprache] += 1
    gesamt = sum(zaehler.values())
    if not gesamt:
        return []
    return [s for s, n in zaehler.most_common() if n / gesamt >= mindestanteil]


def pdf_sprachen_erkennen(pfad: Path, max_seiten: int = 80) -> list[str]:
    """DE: Sprachen aus der Textebene einer PDF (bei vielen Seiten
        gleichmaessig verteilte Stichprobe). Ohne Textebene: leere Liste.
    EN: Languages from a PDF's text layer (evenly spread sample for many
        pages). Without a text layer: empty list."""
    import pymupdf as fitz
    try:
        with fitz.open(pfad) as doc:
            n = doc.page_count
            schritt = max(1, n // max_seiten)
            texte = [doc[i].get_text() for i in range(0, n, schritt)]
    except Exception:  # noqa: BLE001
        return []
    return sprachen_erkennen(texte)


# -- Datum / date ------------------------------------------------------------------

def _pdf_datum(wert) -> datetime | None:
    text = _text(wert)
    if not text:
        return None
    try:
        return pikepdf.models.metadata.decode_pdf_date(text).replace(tzinfo=None)
    except Exception:  # noqa: BLE001
        pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def aeltestes_datum(pfad: Path) -> datetime | None:
    """
    DE: Aeltestes Erstellungsdatum, das in einer PDF steckt: Info
        /CreationDate, XMP xmp:CreateDate/photoshop:DateCreated, alle
        Zeitpunkte der XMP-Bearbeitungsgeschichte (xmpMM:History) und
        /LastModified einzelner Seiten (zusammengesetzte PDFs bringen die
        Daten ihrer Teile oft so mit). Unplausible Werte (vor 1980, in der
        Zukunft) werden ignoriert. Nichts gefunden -> /ModDate, sonst None.
    EN: Oldest creation date contained in a PDF: Info /CreationDate, XMP
        xmp:CreateDate/photoshop:DateCreated, every timestamp of the XMP
        edit history (xmpMM:History) and /LastModified of single pages
        (combined PDFs often carry their parts' dates that way). Implausible
        values (before 1980, in the future) are ignored. Nothing found ->
        /ModDate, else None.
    """
    kandidaten: list[datetime] = []
    ersatz: datetime | None = None
    try:
        with pikepdf.open(pfad) as pdf:
            di = pdf.docinfo
            kandidaten.append(_pdf_datum(di.get("/CreationDate")))
            ersatz = _pdf_datum(di.get("/ModDate"))
            try:
                meta = pdf.open_metadata()
                for name in ("xmp:CreateDate", "photoshop:DateCreated"):
                    kandidaten.append(_pdf_datum(meta.get(name)))
                roh = pdf.Root.get("/Metadata")
                if roh is not None:
                    xml = roh.read_bytes().decode("utf-8", "ignore")
                    for treffer in re.findall(r"stEvt:when(?:=\"|>)([^\"<]+)", xml):
                        kandidaten.append(_pdf_datum(treffer))
            except Exception:  # noqa: BLE001
                pass
            for i, seite in enumerate(pdf.pages):
                if i > 2000:
                    break
                if "/LastModified" in seite.obj:
                    kandidaten.append(_pdf_datum(seite.obj.get("/LastModified")))
    except Exception:  # noqa: BLE001
        return None
    jetzt = datetime.now()
    gueltig = [d for d in kandidaten if d is not None and datetime(1980, 1, 1) <= d <= jetzt]
    if gueltig:
        return min(gueltig)
    return ersatz


_MONATE = {
    "jan": 1, "januar": 1, "january": 1, "jän": 1, "jänner": 1,
    "feb": 2, "februar": 2, "february": 2,
    "mär": 3, "mrz": 3, "märz": 3, "mar": 3, "march": 3, "maerz": 3,
    "apr": 4, "april": 4,
    "mai": 5, "may": 5,
    "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "juli": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oct": 10, "oktober": 10, "october": 10,
    "nov": 11, "november": 11,
    "dez": 12, "dec": 12, "dezember": 12, "december": 12,
}


def _jahr(text: str) -> int:
    j = int(text)
    if j < 100:
        j += 1900 if j >= 50 else 2000
    return j


def datum_deuten(text: str) -> str:
    """
    DE: Deutet eine Datumseingabe bzw. einen markierten Text und liefert
        ISO-Text in der vorhandenen Genauigkeit: "JJJJ-MM-TT", "JJJJ-MM"
        oder "JJJJ" -- leer, wenn nichts erkannt wurde. Versteht u. a.
        "2026-12-24", "24.12.2026", "12/2026", "12.98", "Dez. 2026",
        "December 1998", "1998", "Stand 03/97".
    EN: Interprets a date entry or a selected text and returns ISO text in
        the precision available: "YYYY-MM-DD", "YYYY-MM" or "YYYY" -- empty
        if nothing was recognised. Understands e.g. "2026-12-24",
        "24.12.2026", "12/2026", "12.98", "Dec. 2026", "December 1998",
        "1998", "Stand 03/97".
    """
    t = (text or "").strip().lower()
    if not t:
        return ""
    m = re.search(r"\b(\d{4})-(\d{1,2})(?:-(\d{1,2}))?\b", t)
    if m:
        j, mo, ta = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= mo <= 12:
            return f"{j:04d}-{mo:02d}" + (f"-{int(ta):02d}" if ta else "")
    m = re.search(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{2,4})\b", t)
    if m:
        ta, mo, j = int(m.group(1)), int(m.group(2)), _jahr(m.group(3))
        if 1 <= mo <= 12 and 1 <= ta <= 31:
            return f"{j:04d}-{mo:02d}-{ta:02d}"
    m = re.search(r"\b(\d{1,2})\s?[/.]\s?(\d{4}|\d{2})\b", t)
    if m:
        mo, j = int(m.group(1)), _jahr(m.group(2))
        if 1 <= mo <= 12:
            return f"{j:04d}-{mo:02d}"
    m = re.search(r"([a-zäöü]{3,9})\.?\s*'?(\d{4}|\d{2})\b", t)
    if m and m.group(1) in _MONATE:
        return f"{_jahr(m.group(2)):04d}-{_MONATE[m.group(1)]:02d}"
    m = re.search(r"\b(19[5-9]\d|20\d\d)\b", t)
    if m:
        return m.group(1)
    return ""


def datum_als_iso(dt: datetime | None, genauigkeit: str = "monat") -> str:
    """DE: datetime -> "JJJJ-MM" (Vorgabe) bzw. "JJJJ-MM-TT"/"JJJJ".
    EN: datetime -> "YYYY-MM" (default) resp. "YYYY-MM-DD"/"YYYY"."""
    if dt is None:
        return ""
    if genauigkeit == "tag":
        return dt.strftime("%Y-%m-%d")
    if genauigkeit == "jahr":
        return dt.strftime("%Y")
    return dt.strftime("%Y-%m")
