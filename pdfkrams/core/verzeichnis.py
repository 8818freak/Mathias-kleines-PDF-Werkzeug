"""
DE: Verzeichniseditor (Kern, ohne Qt): erkennt gedruckte Inhalts-
    verzeichnisse im Dokument (Zeilen der Form "Titel ...... Seitenzahl",
    Gliederungsnummern 1., 1.1, 1.1.1 ...), ordnet die gedruckten
    Seitenzahlen den Seiten der Arbeitsliste zu (Seitenbeschriftungen,
    automatisch bestimmter Versatz, Titelsuche, oder von Hand) und macht
    daraus Lesezeichen und/oder klickbare Links auf den Verzeichnisseiten.

    Die Erkennung arbeitet auf einfachen (Text, Rahmen)-Zeilen, egal woher
    sie stammen: aus der Textebene einer PDF-Seite (PyMuPDF) oder -- falls
    das Modul `core.ocr` vorhanden ist -- aus einer Texterkennung. Alle
    Rahmen sind Anteile 0..1 der ANGEZEIGTEN Seite (nach nativer /Rotate-
    Drehung, Spiegelung und Drehung der WorkingPage in 90-Grad-Schritten),
    also dasselbe Koordinatensystem wie `WorkingPage.links`.

EN: Table-of-contents editor (core, no Qt): detects printed tables of
    contents in the document (lines of the form "Title ...... page number",
    outline numbers 1., 1.1, 1.1.1 ...), maps the printed page numbers to
    pages of the working list (page labels, automatically determined
    offset, title search, or by hand) and turns them into bookmarks and/or
    clickable links on the contents pages.

    Detection works on plain (text, frame) lines, wherever they come from:
    the text layer of a PDF page (PyMuPDF) or -- if the module `core.ocr`
    exists -- text recognition. All frames are fractions 0..1 of the
    DISPLAYED page (after native /Rotate, mirroring and the WorkingPage's
    rotation in 90-degree steps), i.e. the same coordinate system as
    `WorkingPage.links`.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz

from .document import WorkingPage
from .rotate import ist_rechter_winkel
from .seitenbeschriftung import _formatiert, gruppen_berechnen

Rahmen = tuple[float, float, float, float]

# DE: Hinweiswoerter fuer Verzeichnisseiten (klein geschrieben, ohne
#     Akzente verglichen). EN: Hint words for contents pages (compared in
#     lower case, without accents).
HINWEISWOERTER = ("inhaltsverzeichnis", "inhalt", "table of contents", "contents", "sommaire",
                  "indice", "inhoud", "innehall", "spis tresci", "obsah", "sisallys")

HINWEIS_OHNE_TEXT = "Seite hat keinen Text – erst Werkzeug Texterkennung ausführen"

# DE: Fuellzeichen zwischen Titel und Seitenzahl. EN: Leader characters
#     between title and page number.
_FUELL = r"(?:\s*(?:[.·•∙⋅]\s*){2,}|\s*[…⋯]+(?:\s*[.…⋯])*|\s*_{3,}|\s*(?:[-–—]\s*){4,})"
# DE: Gedruckte Seitenangabe: arabisch, roemisch, "3-12", "A-5", "A.5".
# EN: Printed page reference: arabic, roman, "3-12", "A-5", "A.5".
_SEITE = r"(?:(?:[A-Za-z]{1,3}|\d{1,3})\s?[-–.]\s?\d{1,4}|\d{1,4}|[ivxlcdm]{1,8}|[IVXLCDM]{1,8})"
_RE_EINTRAG = re.compile(rf"^(?P<titel>.*?\S)(?:(?P<fuell>{_FUELL})\s*|\s+)(?P<seite>{_SEITE})\s*$")
_RE_NUR_SEITE = re.compile(rf"^(?P<fuell>{_FUELL})?\s*(?P<seite>{_SEITE})\s*$")
_RE_NUR_FUELL = re.compile(rf"^{_FUELL}\s*$")
# DE: Gliederungsnummer am Zeilenanfang (1 / 1. / 1.2 / 1.2.3 / A.1 / A.).
# EN: Outline number at line start (1 / 1. / 1.2 / 1.2.3 / A.1 / A.).
_RE_GLIEDERUNG = re.compile(r"^(?P<nr>\d{1,2}(?:\.\d{1,2}){0,5}\.?|[A-Z](?:\.\d{1,2}){1,5}\.?|[A-Z]\.)(?=\s|$)")
_RE_ROEMISCH = re.compile(r"^[ivxlcdm]{1,8}$", re.IGNORECASE)
# DE: Seitenzahl in Kopf-/Fusszeile ("5", "- 5 -", "— 5 —", "Seite 5",
#     "5 / 40", "Page 5 of 40", "v").
# EN: Page number in header/footer.
_RE_KOPFFUSS = re.compile(
    r"^[\s\-–—|·•\[\(]*(?:seite|page|s\.|p\.)?\s*(?P<n>\d{1,4}|[ivxlcdm]{1,7}|[A-Z]{1,3}\s?[-–.]\s?\d{1,4}|\d{1,3}\s?[-–]\s?\d{1,4})"
    r"\s*(?:(?:/|von|of|de)\s*\d{1,4})?[\s\-–—|·•\]\)]*$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# DE: Datenklassen / EN: data classes
# ---------------------------------------------------------------------------

@dataclass
class Zeile:
    """DE: Eine Textzeile einer Seite. `rahmen` = Anteile 0..1 der
        angezeigten Seite (None, wenn die Lage unbekannt ist, z. B. bei
        freiem Drehwinkel). `fragmente` = Woerter (Text, x0, x1) in
        denselben Anteilen, fuer Abstandserkennung. `aspekt` = Breite/Hoehe
        der angezeigten Seite.
    EN: One text line of a page. `rahmen` = fractions 0..1 of the
        displayed page (None if the position is unknown, e.g. with a free
        rotation angle). `fragmente` = words (text, x0, x1) in the same
        fractions, for gap detection. `aspekt` = width/height of the
        displayed page."""

    text: str
    rahmen: Rahmen | None
    fragmente: list[tuple[str, float, float]] = field(default_factory=list)
    aspekt: float = 1.0


@dataclass
class Eintrag:
    """DE: Ein Verzeichniseintrag. `seite_index` = Listenposition der
        Verzeichnisseite, `seite_uid` = deren uid (robust gegen spaeteres
        Umsortieren), `rahmen` = Lage der Verzeichniszeile (Anteile,
        None = kein Link moeglich), `ziel_index` = Listenposition der
        Zielseite (0-basiert, None = unbekannt), `sicher` + `begruendung`
        = wie die Zielseite gefunden wurde.
    EN: One contents entry. `seite_index` = list position of the contents
        page, `seite_uid` = its uid (robust against later reordering),
        `rahmen` = position of the contents line (fractions, None = no
        link possible), `ziel_index` = list position of the target page
        (0-based, None = unknown), `sicher` + `begruendung` = how the
        target page was found."""

    titel: str
    ebene: int = 1
    gedruckt: str = ""
    seite_index: int = -1
    rahmen: Rahmen | None = None
    ziel_index: int | None = None
    sicher: bool = False
    begruendung: str = ""
    seite_uid: int | None = None
    gliederung: str = ""


@dataclass
class Suchergebnis:
    """DE: Ergebnis von `verzeichnis_suchen()`. EN: Result of
        `verzeichnis_suchen()`."""

    seiten: list[int] = field(default_factory=list)
    eintraege: list[Eintrag] = field(default_factory=list)
    hinweis: str = ""
    seiten_ohne_text: list[int] = field(default_factory=list)


@dataclass
class Zuordnung:
    """DE: Ergebnis der Versatzbestimmung. `versatz`: PDF-Seitennummer
        (1-basiert in der Liste) = gedruckte Seitenzahl + versatz.
    EN: Result of the offset determination. `versatz`: PDF page number
        (1-based in the list) = printed page number + offset."""

    versatz: int | None = None
    begruendung: str = ""
    stimmen: int = 0
    gesamt: int = 0


# ---------------------------------------------------------------------------
# DE: Hilfsfunktionen / EN: helpers
# ---------------------------------------------------------------------------

def _ohne_akzente(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _normal(text: str) -> str:
    """DE: Vergleichsform: Kleinbuchstaben, ohne Akzente, nur Buchstaben/
        Ziffern; Trennungen am Zeilenende werden vorher entfernt.
    EN: Comparison form: lower case, no accents, letters/digits only;
        end-of-line hyphenation is removed first."""
    text = text.replace("\u00ad", "")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    text = _ohne_akzente(text.lower()).replace("ß", "ss")
    return re.sub(r"[^0-9a-z]+", "", text)


def roemisch_wert(text: str) -> int | None:
    """DE: Roemische Zahl -> int (None, wenn ungueltig).
    EN: Roman numeral -> int (None if invalid)."""
    if not text or not _RE_ROEMISCH.match(text):
        return None
    werte = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
    s = text.lower()
    summe = 0
    for i, c in enumerate(s):
        w = werte[c]
        if i + 1 < len(s) and werte[s[i + 1]] > w:
            summe -= w
        else:
            summe += w
    # DE: Rueckprobe gegen Unsinn wie "iiiii" / "vx".
    # EN: Cross-check against nonsense like "iiiii" / "vx".
    return summe if summe > 0 and _formatiert("r", summe) == s else None


def _arabisch(text: str) -> int | None:
    text = text.strip()
    return int(text) if text.isdigit() else None


def _vereinigung(a: Rahmen | None, b: Rahmen | None) -> Rahmen | None:
    if a is None:
        return b
    if b is None:
        return a
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def anteil_drehen(r: Rahmen, grad: int, spiegel_h: bool = False, spiegel_v: bool = False) -> Rahmen:
    """DE: Rechteck in Seitenanteilen erst spiegeln, dann um 0/90/180/270
        Grad im Uhrzeigersinn drehen (gleiche Reihenfolge wie core/rotate.py
        und der Betrachter).
    EN: Mirror a rectangle given as page fractions, then rotate it by
        0/90/180/270 degrees clockwise (same order as core/rotate.py and
        the viewer)."""
    x0, y0, x1, y1 = r
    if spiegel_h:
        x0, x1 = 1 - x1, 1 - x0
    if spiegel_v:
        y0, y1 = 1 - y1, 1 - y0
    for _ in range((grad // 90) % 4):
        x0, y0, x1, y1 = 1 - y1, x0, 1 - y0, x1
    return x0, y0, x1, y1


def ist_hinweiszeile(text: str) -> bool:
    """DE: True, wenn die Zeile eine Verzeichnis-Ueberschrift ist
        ("Inhalt", "Inhaltsverzeichnis", "Contents" ...).
    EN: True if the line is a contents heading."""
    t = _ohne_akzente(text.lower()).strip(" :.-–—\t")
    t = re.sub(r"\s+", " ", t)
    return any(t == w or (t.startswith(w) and len(t) <= len(w) + 12) for w in HINWEISWOERTER)


# ---------------------------------------------------------------------------
# DE: Zeilen holen / EN: getting lines
# ---------------------------------------------------------------------------

def zeilen_zusammenfuehren(zeilen: list[Zeile]) -> list[Zeile]:
    """
    DE: Bringt Zeilen in Lesereihenfolge und fuegt Bruchstuecke auf
        derselben Hoehe zusammen, wenn eines davon nur eine Seitenzahl,
        nur Fuellzeichen oder nur eine Gliederungsnummer ist (Titel und
        Seitenzahl stehen in vielen PDFs in getrennten Bloecken). Echte
        Spalten (z. B. Doppelseiten) bleiben getrennt.
    EN: Puts lines into reading order and joins fragments at the same
        height if one of them is only a page number, only leader
        characters or only an outline number (title and page number sit
        in separate blocks in many PDFs). Real columns (e.g. double pages)
        stay separate.
    """
    mit = [z for z in zeilen if z.rahmen is not None and z.text.strip()]
    ohne = [z for z in zeilen if z.rahmen is None and z.text.strip()]
    if not mit:
        return ohne

    def _bruchstueck(z: Zeile) -> bool:
        t = z.text.strip()
        return bool(_RE_NUR_SEITE.match(t) or _RE_NUR_FUELL.match(t)
                    or (_RE_GLIEDERUNG.match(t) and _RE_GLIEDERUNG.match(t).end() == len(t)))

    mit.sort(key=lambda z: ((z.rahmen[1] + z.rahmen[3]) / 2, z.rahmen[0]))
    reihen: list[list[Zeile]] = []
    for z in mit:
        y0, y1 = z.rahmen[1], z.rahmen[3]
        h = max(y1 - y0, 1e-6)
        passend = None
        for reihe in reihen[-4:]:
            ry0 = min(r.rahmen[1] for r in reihe)
            ry1 = max(r.rahmen[3] for r in reihe)
            ueberlapp = min(y1, ry1) - max(y0, ry0)
            if ueberlapp >= 0.5 * min(h, ry1 - ry0):
                passend = reihe
                break
        if passend is None:
            reihen.append([z])
        else:
            passend.append(z)

    ergebnis: list[Zeile] = []
    for reihe in reihen:
        reihe.sort(key=lambda z: z.rahmen[0])
        aktuell = reihe[0]
        for z in reihe[1:]:
            links_gliederung = _RE_GLIEDERUNG.match(aktuell.text.strip())
            nur_nummer_links = bool(links_gliederung and links_gliederung.end() == len(aktuell.text.strip()))
            links_endet_fuell = bool(re.search(rf"{_FUELL}\s*$", aktuell.text))
            if _bruchstueck(z) or nur_nummer_links or links_endet_fuell:
                aktuell = Zeile(
                    text=aktuell.text.rstrip() + " " + z.text.strip(),
                    rahmen=_vereinigung(aktuell.rahmen, z.rahmen),
                    fragmente=list(aktuell.fragmente) + list(z.fragmente),
                    aspekt=aktuell.aspekt,
                )
            else:
                ergebnis.append(aktuell)
                aktuell = z
        ergebnis.append(aktuell)

    # DE: Zwei Spalten (Doppelseite/Spaltensatz): linke Spalte zuerst.
    # EN: Two columns (double page/column layout): left column first.
    links = [z for z in ergebnis if z.rahmen[2] <= 0.52]
    rechts = [z for z in ergebnis if z.rahmen[0] >= 0.48]
    quer = [z for z in ergebnis if z.rahmen[0] < 0.48 and z.rahmen[2] > 0.52]
    if len(links) >= 4 and len(rechts) >= 4 and len(quer) <= 0.1 * len(ergebnis):
        mitte = lambda z: (z.rahmen[1] + z.rahmen[3]) / 2  # noqa: E731
        ergebnis = sorted(links, key=mitte) + sorted(quer, key=mitte) + sorted(rechts, key=mitte)
    else:
        ergebnis.sort(key=lambda z: ((z.rahmen[1] + z.rahmen[3]) / 2, z.rahmen[0]))
    return ergebnis + ohne


def pdf_seite_zeilen(seite: fitz.Page, wp: WorkingPage | None = None) -> list[Zeile]:
    """
    DE: Zeilen einer PDF-Seite aus der Textebene (Woerter von PyMuPDF,
        gruppiert nach Block/Zeile), Rahmen in Anteilen der angezeigten
        Seite. Bei freiem Drehwinkel der WorkingPage ist `rahmen` None.
    EN: Lines of a PDF page from the text layer (PyMuPDF words grouped by
        block/line), frames as fractions of the displayed page. With a
        free rotation angle of the WorkingPage, `rahmen` is None.
    """
    b, h = seite.rect.width, seite.rect.height
    if b <= 0 or h <= 0:
        return []
    rechter = wp is None or ist_rechter_winkel(wp.rotation)
    grad = round((wp.rotation if wp else 0)) % 360
    sp_h = bool(wp and wp.spiegel_h)
    sp_v = bool(wp and wp.spiegel_v)
    aspekt = b / h
    if rechter and grad in (90, 270):
        aspekt = h / b
    matrix = seite.rotation_matrix
    gruppen: dict[tuple[int, int], list[tuple[str, Rahmen]]] = {}
    for wort in seite.get_text("words"):
        x0, y0, x1, y1, text, block, zeile = wort[:7]
        r = fitz.Rect(x0, y0, x1, y1) * matrix
        r.normalize()
        anteil = (r.x0 / b, r.y0 / h, r.x1 / b, r.y1 / h)
        if rechter:
            anteil = anteil_drehen(anteil, grad, sp_h, sp_v)
        gruppen.setdefault((block, zeile), []).append((text, anteil))
    ergebnis: list[Zeile] = []
    for woerter in gruppen.values():
        woerter.sort(key=lambda w: w[1][0])
        rahmen: Rahmen | None = None
        for _t, a in woerter:
            rahmen = _vereinigung(rahmen, a)
        ergebnis.append(Zeile(
            text=" ".join(t for t, _a in woerter),
            rahmen=rahmen if rechter else None,
            fragmente=[(t, a[0], a[2]) for t, a in woerter] if rechter else [],
            aspekt=aspekt,
        ))
    return zeilen_zusammenfuehren(ergebnis)


def _ocr_modul():
    """DE: `core.ocr` faul und fehlertolerant laden (None, wenn nicht da).
    EN: Load `core.ocr` lazily and fault-tolerantly (None if missing)."""
    try:
        from . import ocr  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return None
    return ocr


def ocr_zeilen(erkannte: list, aspekt: float) -> list[Zeile]:
    """DE: OCR-Ergebnis (`Erkannt(text, rechteck, konfidenz, woerter)`,
        Anteile 0..1 der angezeigten Seite) in Zeilen umwandeln.
    EN: Convert an OCR result into lines."""
    zeilen = []
    for e in erkannte or []:
        text = getattr(e, "text", None)
        rechteck = getattr(e, "rechteck", None)
        if text is None and isinstance(e, (tuple, list)) and len(e) >= 2:
            text, rechteck = e[0], e[1]
        if not text or not str(text).strip():
            continue
        fragmente = []
        for w in getattr(e, "woerter", None) or []:
            wt = getattr(w, "text", None)
            wr = getattr(w, "rechteck", None)
            if wt is None and isinstance(w, (tuple, list)) and len(w) >= 2:
                wt, wr = w[0], w[1]
            if wt and wr:
                fragmente.append((str(wt), float(wr[0]), float(wr[2])))
        rahmen = tuple(float(v) for v in rechteck) if rechteck else None
        zeilen.append(Zeile(text=str(text), rahmen=rahmen, fragmente=fragmente, aspekt=aspekt))
    return zeilen_zusammenfuehren(zeilen)


class Textquelle:
    """
    DE: Liefert Zeilen je WorkingPage (gecacht), haelt Quell-PDFs offen.
        Seiten ohne Textebene: OCR, wenn `ocr=True` und `core.ocr`
        verfuegbar ist; sonst None. Als Kontextmanager benutzen.
    EN: Provides lines per WorkingPage (cached), keeps source PDFs open.
        Pages without a text layer: OCR if `ocr=True` and `core.ocr` is
        available; otherwise None. Use as a context manager.
    """

    def __init__(self, ocr: bool = False, sprachen: list[str] | None = None) -> None:
        self._ocr = ocr
        self._sprachen = sprachen
        self._pdfs: dict[Path, fitz.Document] = {}
        self._cache: dict[tuple, list[Zeile] | None] = {}
        self.ocr_hinweis = ""
        self.ocr_benutzt: set[int] = set()

    def __enter__(self) -> "Textquelle":
        return self

    def __exit__(self, *_a) -> None:
        self.schliessen()

    def schliessen(self) -> None:
        for doc in self._pdfs.values():
            try:
                doc.close()
            except Exception:  # noqa: BLE001
                pass
        self._pdfs.clear()

    def _pdf(self, pfad: Path) -> fitz.Document:
        if pfad not in self._pdfs:
            self._pdfs[pfad] = fitz.open(pfad)
        return self._pdfs[pfad]

    @staticmethod
    def _schluessel(wp: WorkingPage) -> tuple:
        return (str(wp.source.path), wp.source.index, wp.source.kind, round(wp.rotation, 3),
                wp.spiegel_h, wp.spiegel_v)

    def hat_text(self, wp: WorkingPage) -> bool:
        """DE: True, wenn die Seite eine Textebene hat (ohne OCR).
        EN: True if the page has a text layer (without OCR)."""
        if wp.source.kind != "pdf":
            return False
        try:
            return bool(self._pdf(wp.source.path)[wp.source.index].get_text("text").strip())
        except Exception:  # noqa: BLE001
            return False

    def zeilen(self, wp: WorkingPage, ocr_erlaubt: bool = True) -> list[Zeile] | None:
        """DE: Zeilen der Seite; None = kein Text (und keine OCR moeglich).
        EN: Lines of the page; None = no text (and no OCR possible)."""
        schluessel = self._schluessel(wp)
        if schluessel in self._cache and (self._cache[schluessel] is not None or not ocr_erlaubt):
            return self._cache[schluessel]
        zeilen: list[Zeile] | None = None
        if wp.source.kind == "pdf":
            try:
                seite = self._pdf(wp.source.path)[wp.source.index]
                zeilen = pdf_seite_zeilen(seite, wp) or None
            except Exception:  # noqa: BLE001
                zeilen = None
        if zeilen is None and self._ocr and ocr_erlaubt:
            zeilen = self._ocr_zeilen(wp)
        self._cache[schluessel] = zeilen
        return zeilen

    def _ocr_zeilen(self, wp: WorkingPage) -> list[Zeile] | None:
        ocr = _ocr_modul()
        if ocr is None:
            self.ocr_hinweis = HINWEIS_OHNE_TEXT
            return None
        try:
            ok, hinweis = ocr.verfuegbar()
        except Exception as exc:  # noqa: BLE001
            ok, hinweis = False, str(exc)
        if not ok:
            self.ocr_hinweis = hinweis or HINWEIS_OHNE_TEXT
            return None
        try:
            from .rotate import rotiertes_bild
            bild, _dpi = rotiertes_bild(wp.source, wp.rotation if ist_rechter_winkel(wp.rotation) else 0,
                                        wp.spiegel_h, wp.spiegel_v, dpi=300)
            erkannte = ocr.erkennen(bild, self._sprachen)
        except Exception as exc:  # noqa: BLE001
            self.ocr_hinweis = str(exc)
            return None
        self.ocr_benutzt.add(wp.uid)
        zeilen = ocr_zeilen(erkannte, bild.width / max(bild.height, 1))
        if not ist_rechter_winkel(wp.rotation):
            for z in zeilen:
                z.rahmen = None
        return zeilen or None


# ---------------------------------------------------------------------------
# DE: Zeilen erkennen / EN: line recognition
# ---------------------------------------------------------------------------

@dataclass
class _Roh:
    """DE: Zwischenstand einer Zeile beim Erkennen. EN: Intermediate state
        of a line during recognition."""

    titel: str
    gliederung: str
    seite: str
    stark: bool
    rahmen: Rahmen | None
    text_x0: float
    zeile: Zeile


def _gliederung_ebene(nr: str) -> int:
    return max(1, len([t for t in nr.split(".") if t]))


def _zeile_zerlegen(z: Zeile) -> _Roh:
    """DE: Eine Zeile in Gliederungsnummer, Titel und Seitenangabe zerlegen.
    EN: Split a line into outline number, title and page reference."""
    text = re.sub(r"\s+", " ", z.text.replace("\u00ad", "-")).strip()
    # DE: Steht hinter einer grossen Luecke etwas, das keine Seitenzahl ist
    #     (unleserliche Texterkennung wie "2?", "Z2 6", "^y"), wird es
    #     abgeschnitten statt in den Titel zu wandern.
    # EN: If something that is not a page number sits after a large gap
    #     (garbled OCR like "2?", "Z2 6", "^y"), it is cut off instead of
    #     ending up in the title.
    if z.rahmen is not None and len(z.fragmente) >= 2:
        hoehe = max(z.rahmen[3] - z.rahmen[1], 1e-6)
        for k in range(len(z.fragmente) - 1, 0, -1):
            luecke = (z.fragmente[k][1] - z.fragmente[k - 1][2]) * z.aspekt / hoehe
            if luecke > 2.5:
                kopf = " ".join(f[0] for f in z.fragmente[:k]).strip()
                rest = " ".join(f[0] for f in z.fragmente[k:]).strip()
                if (not _RE_NUR_SEITE.match(rest) and len(rest) <= 8
                        and not re.search(r"[^\W\d_]{3,}", rest) and re.search(r"[^\W\d_]{2,}", kopf)):
                    text = re.sub(r"\s+", " ", kopf.replace("\u00ad", "-")).strip()
                break
    seite, stark = "", False
    titel = text
    m = _RE_EINTRAG.match(text)
    if m:
        kandidat = m.group("seite")
        vorne = m.group("titel")
        fuell = bool(m.group("fuell"))
        abstand = False
        if not fuell and z.fragmente and len(z.fragmente) >= 2 and z.rahmen is not None:
            letzte, vorletzte = z.fragmente[-1], z.fragmente[-2]
            if letzte[0].strip() and kandidat.endswith(letzte[0].strip()):
                hoehe = max(z.rahmen[3] - z.rahmen[1], 1e-6)
                luecke = (letzte[1] - vorletzte[2]) * z.aspekt / hoehe
                abstand = luecke > 2.5
        gl = _RE_GLIEDERUNG.match(vorne)
        hat_buchstaben = bool(re.search(r"[^\W\d_]{2,}", vorne))
        roemisch = bool(_RE_ROEMISCH.match(kandidat))
        if hat_buchstaben and (fuell or abstand):
            seite, stark, titel = kandidat, True, vorne
        elif hat_buchstaben and gl and not roemisch and vorne[gl.end():].strip():
            seite, stark, titel = kandidat, False, vorne
    titel = re.sub(rf"{_FUELL}\s*$", "", titel).strip()
    # DE: Einzelne Fuellzeichen-Reste am Titelende (" ." aus der OCR).
    # EN: Single leftover leader characters at the title end.
    titel = re.sub(r"(?:\s+[.·•…_\-–—]+)+$", "", titel).strip()
    gl = _RE_GLIEDERUNG.match(titel)
    gliederung = gl.group("nr") if gl and titel[gl.end():].strip() else ""
    text_x0 = z.rahmen[0] if z.rahmen else 0.0
    if gliederung and len(z.fragmente) >= 2:
        text_x0 = z.fragmente[1][1]
    return _Roh(titel=titel, gliederung=gliederung, seite=seite, stark=stark, rahmen=z.rahmen,
                text_x0=text_x0, zeile=z)


def _verbinden(a: str, b: str) -> str:
    a = a.rstrip()
    if a.endswith("-") and len(a) >= 2 and a[-2].isalpha() and b[:1].islower():
        return a[:-1] + b.lstrip()
    return a + " " + b.lstrip()


def zeilen_erkennen(zeilen: list[Zeile], seite_index: int = -1, seite_uid: int | None = None,
                    ohne_seitenzahl: bool = False) -> tuple[list[Eintrag], int]:
    """
    DE: Erkennt Verzeichniseintraege in den Zeilen EINER Seite. Umbrochene
        Titel und abgesetzte Seitenzahlen werden zusammengefuehrt.
        `ohne_seitenzahl=True` nimmt auch Zeilen mit Gliederungsnummer,
        aber ohne Seitenzahl auf (Ziel dann nur per Titelsuche). Liefert
        (Eintraege, Anzahl der Zeilen mit Seitenzahl).
    EN: Detects contents entries in the lines of ONE page. Wrapped titles
        and detached page numbers are joined. `ohne_seitenzahl=True` also
        accepts lines with an outline number but no page number (target
        then only via title search). Returns (entries, number of lines
        with a page number).
    """
    roh: list[_Roh] = []
    offen: _Roh | None = None

    def _nah(a: _Roh, z: Zeile) -> bool:
        if a.rahmen is None or z.rahmen is None:
            return True
        hoehe = max(a.rahmen[3] - a.rahmen[1], z.rahmen[3] - z.rahmen[1], 1e-6)
        return -0.5 * hoehe <= z.rahmen[1] - a.rahmen[3] <= 1.2 * hoehe

    def _fortsetzung(a: _Roh, r: _Roh) -> bool:
        if r.gliederung or ist_hinweiszeile(a.titel) or not _nah(a, r.zeile):
            return False
        if a.rahmen is not None and r.rahmen is not None:
            # DE: Fortsetzung beginnt in einer NEUEN Zeile darunter und
            #     buendig mit dem Titel (nicht weit rechts davon).
            # EN: A continuation starts on a NEW line below, aligned with
            #     the title (not far right of it).
            hoehe = max(r.rahmen[3] - r.rahmen[1], 1e-6)
            if r.rahmen[1] < a.rahmen[3] - 0.5 * hoehe:
                return False
            if not (a.text_x0 - 0.01 <= r.rahmen[0] <= a.text_x0 + 0.06):
                return False
        breit = a.rahmen is not None and (a.rahmen[2] - a.rahmen[0]) >= 0.45
        return bool(a.gliederung or re.search(r"[-,/&]$|\b(und|oder|and|or|et|ou)$", a.titel)
                    or r.titel[:1].islower() or breit)

    for z in zeilen:
        r = _zeile_zerlegen(z)
        nur = _RE_NUR_SEITE.match(re.sub(r"\s+", " ", z.text).strip())
        if nur and offen is not None and _nah(offen, z):
            # DE: Abgesetzte Seitenzahl gehoert zur offenen Zeile.
            # EN: A detached page number belongs to the open line.
            offen.seite, offen.stark = nur.group("seite"), True
            offen.rahmen = _vereinigung(offen.rahmen, z.rahmen)
            roh.append(offen)
            offen = None
            continue
        if r.seite:
            if offen is not None and _fortsetzung(offen, r):
                offen.titel = _verbinden(offen.titel, r.titel)
                offen.seite, offen.stark = r.seite, r.stark or offen.stark
                offen.rahmen = _vereinigung(offen.rahmen, r.rahmen)
                roh.append(offen)
            else:
                if offen is not None and offen.gliederung:
                    roh.append(offen)
                roh.append(r)
            offen = None
            continue
        if offen is not None and _fortsetzung(offen, r):
            offen.titel = _verbinden(offen.titel, r.titel)
            offen.rahmen = _vereinigung(offen.rahmen, r.rahmen)
            continue
        if offen is not None and offen.gliederung:
            roh.append(offen)
        offen = r if re.search(r"[^\W\d_]{2,}", r.titel) and len(r.titel) < 160 else None
    if offen is not None and offen.gliederung:
        roh.append(offen)

    mit_seite = sum(1 for r in roh if r.seite)
    auswahl = [r for r in roh if r.seite or (ohne_seitenzahl and r.gliederung)]

    # DE: Ebenen: Gliederungsnummer, sonst Einrueckung (x-Gruppen).
    # EN: Levels: outline number, otherwise indentation (x clusters).
    xs = sorted({round(r.rahmen[0], 3) for r in auswahl if r.rahmen is not None and not r.gliederung})
    gruppen: list[float] = []
    for x in xs:
        if not gruppen or x - gruppen[-1] > 0.015:
            gruppen.append(x)
    eintraege = []
    for r in auswahl:
        if r.gliederung:
            ebene = _gliederung_ebene(r.gliederung)
        elif r.rahmen is not None and gruppen:
            ebene = 1 + max(i for i, g in enumerate(gruppen) if g <= round(r.rahmen[0], 3) + 1e-9)
        else:
            ebene = 1
        eintraege.append(Eintrag(
            titel=re.sub(r"\s+", " ", r.titel).strip(), ebene=max(1, min(6, ebene)),
            gedruckt=r.seite.replace(" ", ""), seite_index=seite_index, rahmen=r.rahmen,
            seite_uid=seite_uid, gliederung=r.gliederung,
            begruendung="" if r.stark or not r.seite else "Seitenzahl ohne Füllzeichen erkannt",
        ))
    return eintraege, mit_seite


def _hinweis_auf_seite(zeilen: list[Zeile]) -> bool:
    for z in zeilen[:12]:
        if z.rahmen is not None and z.rahmen[1] > 0.45:
            continue
        if ist_hinweiszeile(z.text):
            return True
    return False


def seite_bewerten(zeilen: list[Zeile]) -> tuple[bool, float, bool, int, int]:
    """
    DE: Bewertet, ob eine Seite ein Verzeichnis ist. Liefert (ist_verzeichnis,
        Anteil Eintragszeilen, Hinweiswort gefunden, Eintraege mit Seitenzahl,
        Gliederungszeilen ohne Seitenzahl).
    EN: Rates whether a page is a table of contents. Returns (is_toc,
        share of entry lines, hint word found, entries with page number,
        outline lines without page number).
    """
    if not zeilen:
        return False, 0.0, False, 0, 0
    alle, mit_seite = zeilen_erkennen(zeilen, ohne_seitenzahl=True)
    ohne = sum(1 for e in alle if not e.gedruckt)
    hinweis = _hinweis_auf_seite(zeilen)
    anteil = mit_seite / max(len(zeilen), 1)
    ist = (mit_seite >= 3 and anteil >= 0.3) or (hinweis and mit_seite + ohne >= 3)
    return ist, anteil, hinweis, mit_seite, ohne


# ---------------------------------------------------------------------------
# DE: Verzeichnisseiten finden / EN: finding contents pages
# ---------------------------------------------------------------------------

def verzeichnis_suchen(seiten: list[WorkingPage], quelle: Textquelle | None = None,
                       max_seiten: int = 40, fortschritt=None, max_ocr: int = 12) -> Suchergebnis:
    """
    DE: Sucht in den vorderen `max_seiten` Seiten zusammenhaengende
        Verzeichnisbereiche und liefert den besten samt Eintraegen (noch
        ohne Zielseiten -- siehe `zuordnen()`).
    EN: Searches the first `max_seiten` pages for contiguous contents
        ranges and returns the best one with its entries (without target
        pages yet -- see `zuordnen()`).
    """
    eigene = quelle is None
    quelle = quelle or Textquelle()
    try:
        n = min(len(seiten), max_seiten)
        bewertung: dict[int, tuple] = {}
        ohne_text: list[int] = []
        for i in range(n):
            if fortschritt is not None:
                fortschritt(i, n)
            # DE: Texterkennung nur fuer die vorderen Seiten (sonst minutenlang).
            # EN: Text recognition only for the first pages (else minutes).
            zeilen = quelle.zeilen(seiten[i], ocr_erlaubt=i < max_ocr)
            if zeilen is None:
                ohne_text.append(i)
                continue
            bewertung[i] = seite_bewerten(zeilen)
        if fortschritt is not None:
            fortschritt(n, n)
        bereiche: list[list[int]] = []
        for i in range(n):
            b = bewertung.get(i)
            if b is None:
                continue
            ist, anteil, _h, mit, ohne = b
            if ist:
                if bereiche and bereiche[-1][-1] == i - 1:
                    bereiche[-1].append(i)
                else:
                    bereiche.append([i])
            elif bereiche and bereiche[-1][-1] == i - 1 and mit >= 2 and anteil >= 0.2:
                bereiche[-1].append(i)
        if not bereiche:
            hinweis = "Kein Inhaltsverzeichnis gefunden."
            if ohne_text:
                hinweis += " " + HINWEIS_OHNE_TEXT + "."
            return Suchergebnis(hinweis=hinweis, seiten_ohne_text=ohne_text)

        def _punkte(bereich: list[int]) -> float:
            mit = sum(bewertung[i][3] for i in bereich)
            ohne = sum(bewertung[i][4] for i in bereich)
            hinweis = any(bewertung[i][2] for i in bereich)
            return (mit + 0.5 * ohne) * (2.0 if hinweis else 1.0) / (1.0 + 0.03 * bereich[0])

        bester = max(bereiche, key=_punkte)
        eintraege = verzeichnis_lesen(seiten, bester, quelle)
        return Suchergebnis(seiten=bester, eintraege=eintraege, seiten_ohne_text=ohne_text,
                            hinweis=quelle.ocr_hinweis if ohne_text else "")
    finally:
        if eigene:
            quelle.schliessen()


def verzeichnis_lesen(seiten: list[WorkingPage], indizes: list[int],
                      quelle: Textquelle | None = None) -> list[Eintrag]:
    """
    DE: Liest die Eintraege der angegebenen Seiten (z. B. "Aktuelle
        Seite(n) als Verzeichnis"). Zeilen mit Gliederungsnummer ohne
        Seitenzahl werden aufgenommen, wenn die Seite ueberwiegend so
        aufgebaut ist oder ein Hinweiswort traegt.
    EN: Reads the entries of the given pages (e.g. "Current page(s) as
        contents"). Lines with an outline number but no page number are
        included if the page is mostly built that way or carries a hint
        word.
    """
    eigene = quelle is None
    quelle = quelle or Textquelle()
    try:
        ergebnis: list[Eintrag] = []
        for i in indizes:
            if not (0 <= i < len(seiten)):
                continue
            zeilen = quelle.zeilen(seiten[i])
            if not zeilen:
                continue
            _ist, _anteil, hinweis, mit, ohne = seite_bewerten(zeilen)
            ohne_seitenzahl = hinweis or ohne > mit
            eintraege, _ = zeilen_erkennen(zeilen, i, seiten[i].uid, ohne_seitenzahl=ohne_seitenzahl)
            ergebnis.extend(eintraege)
        return ergebnis
    finally:
        if eigene:
            quelle.schliessen()


# ---------------------------------------------------------------------------
# DE: Zuordnung gedruckt -> Listenposition / EN: mapping printed -> position
# ---------------------------------------------------------------------------

def beschriftungen(seiten: list[WorkingPage]) -> list[str] | None:
    """DE: Seitenbeschriftung je Listenposition (None, wenn keine gesetzt).
    EN: Page label per list position (None if none are set)."""
    gruppen = gruppen_berechnen(seiten)
    if not gruppen:
        return None
    ergebnis = [str(i + 1) for i in range(len(seiten))]
    for g in gruppen:
        for k in range(g.anzahl):
            ergebnis[g.start_index + k] = g.praefix + (_formatiert(g.stil, g.start + k) if g.stil else "")
    return ergebnis


def kopf_fuss_nummern(zeilen: list[Zeile]) -> list[str]:
    """DE: Gedruckte Seitenzahlen im Kopf-/Fussbereich (oberste/unterste
        12 %) einer Seite. EN: Printed page numbers in the header/footer
        area (top/bottom 12 %) of a page."""
    gefunden = []
    for z in zeilen:
        if z.rahmen is None or not (z.rahmen[3] <= 0.12 or z.rahmen[1] >= 0.88):
            continue
        teile = [z.text]
        if len(z.text) <= 70:
            # DE: Auch einzelne Zahlen am Anfang/Ende einer Kopfzeile
            #     ("12   Kapitel 3"). EN: Also single numbers at start/end
            #     of a header line.
            woerter = z.text.split()
            if len(woerter) >= 2:
                teile += [woerter[0], woerter[-1]]
            for frag, _x0, _x1 in z.fragmente:
                teile.append(frag)
        for t in teile:
            m = _RE_KOPFFUSS.match(t.strip())
            if m:
                wert = re.sub(r"\s+", "", m.group("n")).replace("–", "-")
                if wert not in gefunden:
                    gefunden.append(wert)
    return gefunden


def _schluessel_gedruckt(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("–", "-").lower()


def zuordnen(seiten: list[WorkingPage], eintraege: list[Eintrag], quelle: Textquelle | None = None,
             versatz: int | None = None, verzeichnisseiten: list[int] | None = None,
             fortschritt=None) -> Zuordnung:
    """
    DE: Setzt `ziel_index`, `sicher` und `begruendung` aller Eintraege.
        Reihenfolge: (a) Seitenbeschriftungen der Liste, (b) Versatz --
        von Hand (`versatz`) oder automatisch (Kopf-/Fusszeilen-
        Seitenzahlen und gefundene Titel stimmen ab, der haeufigste
        Versatz gewinnt), (c) Titelsuche fuer Eintraege ohne passende
        Seitenzahl. Liefert die verwendete Zuordnung mit Begruendung.
        `fortschritt(erledigt, gesamt)` wird beim Lesen der Seitentexte
        aufgerufen.
    EN: Sets `ziel_index`, `sicher` and `begruendung` of all entries.
        Order: (a) the list's page labels, (b) offset -- by hand
        (`versatz`) or automatic (header/footer page numbers and found
        titles vote, the most frequent offset wins), (c) title search for
        entries without a fitting page number. Returns the mapping used
        with its reasoning. `fortschritt(done, total)` is called while
        reading the page texts.
    """
    eigene = quelle is None
    quelle = quelle or Textquelle()
    try:
        return _zuordnen(seiten, eintraege, quelle, versatz, verzeichnisseiten, fortschritt)
    finally:
        if eigene:
            quelle.schliessen()


def _zuordnen(seiten, eintraege, quelle, versatz, verzeichnisseiten, fortschritt=None) -> Zuordnung:
    n = len(seiten)
    vz = set(verzeichnisseiten if verzeichnisseiten is not None else {e.seite_index for e in eintraege})
    start = (max(vz) + 1) if vz else 0
    # DE: Seitentexte (nur Textebene, keine OCR -- zu langsam fuer das
    #     ganze Dokument). EN: Page texts (text layer only, no OCR -- too
    #     slow for the whole document).
    texte: list[str] = []
    nummern: list[list[str]] = []
    for i, wp in enumerate(seiten):
        if fortschritt is not None:
            fortschritt(i, n)
        zeilen = quelle.zeilen(wp, ocr_erlaubt=False) or []
        texte.append(_normal("\n".join(z.text for z in zeilen)) if i not in vz else "")
        nummern.append(kopf_fuss_nummern(zeilen) if i not in vz else [])
    # DE: Gedruckte Seitenzahl -> Listenposition; Seiten hinter dem
    #     Verzeichnis zuerst, davor (roemischer Vorspann) danach.
    # EN: Printed page number -> list position; pages after the contents
    #     first, before it (roman front matter) afterwards.
    direkt: dict[str, int] = {}
    for i in list(range(start, n)) + list(range(0, start)):
        for nr in nummern[i]:
            direkt.setdefault(_schluessel_gedruckt(nr), i)

    def _titel_schluessel(e: Eintrag) -> tuple[str, str]:
        voll = _normal(e.titel)
        ohne = _normal(e.titel[len(e.gliederung):]) if e.gliederung else voll
        return voll, ohne

    def _titel_auf(i: int, e: Eintrag) -> bool:
        if not (0 <= i < n) or not texte[i]:
            return False
        voll, ohne = _titel_schluessel(e)
        if len(voll) >= 4 and voll in texte[i]:
            return True
        return len(ohne) >= 8 and ohne[:40] in texte[i]

    def _titel_suchen(e: Eintrag, ab: int) -> int | None:
        for i in list(range(max(ab, start), n)) + list(range(0, max(ab, start))):
            if _titel_auf(i, e):
                return i
        return None

    # DE: Automatischer Versatz. EN: Automatic offset.
    zuordnung = Zuordnung()
    if versatz is None:
        stimmen: Counter = Counter()
        fuss = 0
        for i in range(start, n):
            for nr in nummern[i]:
                wert = _arabisch(nr)
                if wert is not None:
                    stimmen[(i + 1) - wert] += 1
                    fuss += 1
        titel = 0
        letzte = start
        for e in eintraege:
            wert = _arabisch(e.gedruckt)
            if wert is None:
                continue
            gefunden = _titel_suchen(e, letzte)
            if gefunden is not None:
                stimmen[(gefunden + 1) - wert] += 1
                titel += 1
                letzte = gefunden
        if stimmen:
            bester, anzahl = stimmen.most_common(1)[0]
            gesamt = sum(stimmen.values())
            zuordnung = Zuordnung(
                versatz=bester, stimmen=anzahl, gesamt=gesamt,
                begruendung=(f"Versatz {bester:+d}: {anzahl} von {gesamt} Hinweisen passen "
                             f"({fuss} Seitenzahlen in Kopf-/Fußzeilen, {titel} gefundene Titel)."))
        else:
            zuordnung = Zuordnung(versatz=0, begruendung="Keine Seitenzahlen oder Titel im Dokument "
                                                         "gefunden – Versatz 0 angenommen.")
        automatisch = True
    else:
        zuordnung = Zuordnung(versatz=versatz, begruendung=f"Versatz {versatz:+d} von Hand gesetzt.")
        automatisch = False

    labels = beschriftungen(seiten)
    label_index: dict[str, int] = {}
    if labels:
        for i, lab in enumerate(labels):
            label_index.setdefault(_schluessel_gedruckt(lab), i)
        # DE: Bevorzugt Treffer hinter dem Verzeichnis. EN: Prefer hits
        #     after the contents.
        spaeter: dict[str, int] = {}
        for i in range(start, n):
            spaeter.setdefault(_schluessel_gedruckt(labels[i]), i)
        label_index.update(spaeter)

    letzte = start
    for e in eintraege:
        e.ziel_index, e.sicher = None, False
        schluessel = _schluessel_gedruckt(e.gedruckt) if e.gedruckt else ""
        wert = _arabisch(e.gedruckt)
        if schluessel and schluessel in label_index:
            e.ziel_index = label_index[schluessel]
            e.sicher = True
            e.begruendung = f"Seitenbeschriftung „{labels[e.ziel_index]}“"
        elif wert is not None and zuordnung.versatz is not None:
            kandidat = wert + zuordnung.versatz - 1
            gueltig = 0 <= kandidat < n
            if gueltig and (_titel_auf(kandidat, e) or (str(wert) in nummern[kandidat])):
                e.ziel_index, e.sicher = kandidat, True
                e.begruendung = "Versatz; Titel bzw. Seitenzahl auf der Zielseite gefunden"
            elif automatisch and (gefunden := _titel_suchen(e, letzte)) is not None \
                    and (not gueltig or abs(gefunden - kandidat) <= 3 or not texte[kandidat]):
                e.ziel_index, e.sicher = gefunden, True
                e.begruendung = (f"Titel auf Seite {gefunden + 1} gefunden"
                                 + (f" (Versatz ergäbe {kandidat + 1})" if gueltig and gefunden != kandidat else ""))
            elif automatisch and schluessel in direkt:
                e.ziel_index, e.sicher = direkt[schluessel], True
                e.begruendung = f"Gedruckte Seitenzahl {e.gedruckt} auf Seite {direkt[schluessel] + 1} gefunden"
            elif gueltig:
                e.ziel_index = kandidat
                e.begruendung = "Nur Versatz – Titel auf der Zielseite nicht gefunden"
            else:
                e.begruendung = "Zielseite liegt außerhalb des Dokuments"
        elif schluessel and schluessel in direkt:
            e.ziel_index, e.sicher = direkt[schluessel], True
            e.begruendung = f"Gedruckte Seitenzahl {e.gedruckt} auf Seite {direkt[schluessel] + 1} gefunden"
        else:
            gefunden = _titel_suchen(e, letzte)
            if gefunden is not None:
                e.ziel_index = gefunden
                e.sicher = bool(e.gliederung) or len(_normal(e.titel)) >= 12
                e.begruendung = f"Titel auf Seite {gefunden + 1} gefunden"
            else:
                e.begruendung = ("Keine Seitenzahl erkannt und Titel nicht gefunden" if not e.gedruckt
                                 else f"Seitenangabe „{e.gedruckt}“ nicht zuordenbar")
        if e.ziel_index is not None:
            letzte = e.ziel_index
    return zuordnung


# ---------------------------------------------------------------------------
# DE: Anwenden / EN: applying
# ---------------------------------------------------------------------------

def anwenden(seiten: list[WorkingPage], eintraege: list[Eintrag], lesezeichen: bool = True,
             modus: str = "ersetzen", links: bool = True) -> tuple[int, int]:
    """
    DE: Schreibt Lesezeichen und/oder Links in die WorkingPages (Listen-
        felder werden neu zugewiesen, nie veraendert -- Rueckgaengig). Ein
        erster Eintrag der Ebene 1/2 auf einer Seite wird zum Haupteintrag
        (`lesezeichen_titel`/`lesezeichen_ebene`), weitere/tiefere landen
        in `weitere_lesezeichen`. `modus`: "ersetzen" (alle bisherigen
        Lesezeichen weg) oder "ergaenzen". Links: je Verzeichnisseite
        werden ihre (neuen) Links durch die Verzeichniszeilen ersetzt.
        Liefert (Anzahl Lesezeichen, Anzahl Links).
    EN: Writes bookmarks and/or links into the WorkingPages (list fields
        are reassigned, never mutated -- undo). The first level-1/2 entry
        on a page becomes the main entry, further/deeper ones go to
        `weitere_lesezeichen`. `modus`: "ersetzen" (all previous bookmarks
        removed) or "ergaenzen". Links: per contents page its (new) links
        are replaced by the contents lines. Returns (number of bookmarks,
        number of links).
    """
    n = len(seiten)
    uid_index = {wp.uid: i for i, wp in enumerate(seiten)}
    anzahl_lz = anzahl_links = 0
    if lesezeichen:
        if modus == "ersetzen":
            for wp in seiten:
                wp.lesezeichen_titel = ""
                wp.lesezeichen_ebene = 1
                wp.weitere_lesezeichen = []
        neu: dict[int, list[tuple[int, str]]] = {}
        for e in eintraege:
            if e.ziel_index is None or not (0 <= e.ziel_index < n) or not e.titel.strip():
                continue
            neu.setdefault(e.ziel_index, []).append((max(1, min(6, int(e.ebene))), e.titel.strip()))
            anzahl_lz += 1
        for i, liste in neu.items():
            wp = seiten[i]
            weitere = list(wp.weitere_lesezeichen)
            for ebene, titel in liste:
                if not wp.lesezeichen_titel and not weitere and ebene <= 2:
                    wp.lesezeichen_titel, wp.lesezeichen_ebene = titel, ebene
                else:
                    weitere.append((ebene, titel))
            wp.weitere_lesezeichen = weitere
    if links:
        je_seite: dict[int, list] = {}
        for e in eintraege:
            quelle_i = uid_index.get(e.seite_uid, e.seite_index) if e.seite_uid is not None else e.seite_index
            if e.rahmen is None or e.ziel_index is None or not (0 <= e.ziel_index < n) \
                    or not (0 <= quelle_i < n):
                continue
            wp = seiten[quelle_i]
            if wp.split is not None or not ist_rechter_winkel(wp.rotation):
                continue
            x0, y0, x1, y1 = e.rahmen
            rahmen = (max(0.0, x0), max(0.0, y0), min(1.0, x1), min(1.0, y1))
            je_seite.setdefault(quelle_i, []).append((rahmen, seiten[e.ziel_index].uid))
        for i, neue_links in je_seite.items():
            seiten[i].links = neue_links
            anzahl_links += len(neue_links)
    return anzahl_lz, anzahl_links
