"""
DE: Quell-unabhaengiges Seitenmodell. Eine "Seite" ist entweder eine Seite
    innerhalb einer PDF-Datei oder ein Einzelbild (auch ein Frame aus einem
    mehrseitigen TIFF). Bewusst ohne Qt-Abhaengigkeit, damit sich diese Logik
    ohne GUI testen und in anderen Werkzeugen wiederverwenden laesst.

EN: Source-independent page model. A "page" is either a page inside a PDF
    file or a single image (including one frame of a multi-page TIFF).
    Deliberately kept free of Qt dependencies so this logic can be tested
    without a GUI and reused by other tools.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz  # PyMuPDF (neuer Modulname / new module name)
from PIL import Image, ImageOps

# DE: Unterstuetzte Dateiendungen, getrennt nach Bild und PDF.
# EN: Supported file extensions, split into image and PDF.
BILD_ENDUNGEN = {".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".png"}
PDF_ENDUNG = ".pdf"
UNTERSTUETZTE_ENDUNGEN = BILD_ENDUNGEN | {PDF_ENDUNG}

# DE: Annahme, wenn ein Bild keine Aufloesung (DPI) in den Metadaten traegt.
# EN: Assumption used when an image carries no resolution (DPI) metadata.
STANDARD_DPI = 300.0


@dataclass(frozen=True)
class PageSource:
    """
    DE: Verweis auf eine einzelne Seite in einer Quelldatei -- entweder eine
        PDF-Seite oder ein Bild-Frame. Traegt selbst keine Bilddaten, nur den
        Verweis darauf; das haelt Listen von hunderten Seiten leichtgewichtig.

    EN: Reference to a single page inside a source file -- either a PDF page
        or an image frame. Carries no pixel data itself, only the reference;
        this keeps lists of hundreds of pages lightweight.
    """

    path: Path
    index: int  # DE: 0-basiert / EN: zero-based (PDF page or image frame)
    kind: str  # DE: "pdf" oder "image" / EN: "pdf" or "image"

    @property
    def label(self) -> str:
        """DE: Anzeigename fuer Listen/Vorschau. EN: Display name for lists/preview."""
        return f"{self.path.name} · {SEITE_WORT} {self.index + 1}"


# DE: Wort "Seite" in Anzeigenamen -- core/ kennt kein Qt, daher setzt
#     main.py nach dem Laden der Uebersetzung die uebersetzte Fassung.
# EN: Word "page" in display names -- core/ knows no Qt, so main.py sets
#     the translated version after loading the translation.
SEITE_WORT = "Seite"

# DE: Fortlaufende Kennungen fuer WorkingPage.uid.
# EN: Running identifiers for WorkingPage.uid.
_UID_ZAEHLER = itertools.count(1)


@dataclass
class SplitSpec:
    """
    DE: Beschreibt, wie eine Seite in ein Raster aus Teilen zerschnitten
        werden soll -- senkrechte und waagerechte Schnittlinien unabhaengig
        voneinander, beide gleichzeitig moeglich (fuer ein echtes Zeilen x
        Spalten-Raster, z. B. eine Anleitung mit mehreren Seiten pro
        gescanntem Blatt). `positionen_v` sind die senkrechten Schnittlinien
        (trennen Spalten), `positionen_h` die waagerechten (trennen Zeilen),
        jeweils als Anteil (0..1) der Breite bzw. Hoehe, OHNE die Raender 0
        und 1. Eine leere Liste bedeutet "keine Schnitte auf dieser Achse".
        Die Positionen innerhalb einer Achse muessen nicht gleichmaessig
        verteilt sein -- jede Zeile/Spalte kann unterschiedlich breit sein.

    EN: Describes how a page should be cut into a grid of parts --
        vertical and horizontal cut lines independent of each other, both
        possible at once (for a true row x column grid, e.g. a manual with
        several pages per scanned sheet). `positionen_v` are the vertical
        cut lines (separate columns), `positionen_h` the horizontal ones
        (separate rows), each as a fraction (0..1) of width resp. height,
        EXCLUDING the 0 and 1 edges. An empty list means "no cuts on that
        axis". Positions within one axis need not be evenly spaced -- each
        row/column can be a different size.
    """

    positionen_v: list[float] = field(default_factory=list)
    positionen_h: list[float] = field(default_factory=list)


@dataclass
class WorkingPage:
    """
    DE: Eine Seite in der Arbeitsliste eines Werkzeugs, zusammen mit den
        Veraenderungen, die der Nutzer bislang daran vorgenommen hat (Drehung,
        Spiegelung, Teilung, Nummerierung). Bewusst veraenderlich (kein
        frozen dataclass wie PageSource), da genau diese Felder von der GUI
        laufend angepasst werden -- z. B. beim Ziehen im Dreh- oder
        Teilen-Werkzeug.

    EN: A page in a tool's working list, together with the edits the user
        has made to it so far (rotation, mirroring, splitting, numbering).
        Deliberately mutable (unlike the frozen PageSource) since exactly
        these fields are continuously adjusted by the GUI -- e.g. while
        dragging in the rotate or split tool.
    """

    source: PageSource
    rotation: float = 0.0  # DE: Grad im Uhrzeigersinn / EN: degrees clockwise
    spiegel_h: bool = False  # DE: horizontal gespiegelt / EN: flipped horizontally
    spiegel_v: bool = False  # DE: vertikal gespiegelt / EN: flipped vertically
    split: SplitSpec | None = None  # DE: Teilung, falls gewuenscht / EN: split, if requested
    # DE: Zielnummer fuer die Neuanordnung einer durcheinandergeratenen
    #     Seitenfolge (Nummerieren-Werkzeug). Wirkt sich nur auf die
    #     Reihenfolge in der Liste aus, veraendert das Seitenbild nicht.
    # EN: Target number for rearranging a scrambled page sequence
    #     (numbering tool). Only affects the order in the list, never
    #     changes the page image.
    ziel_nummer: int | None = None
    # DE: Lesezeichen/Inhaltsverzeichnis-Eintrag fuer diese Seite (leerer
    #     Titel = kein Lesezeichen hier). Ebene 1 = Kapitel, Ebene 2 =
    #     Unterkapitel (siehe Lesezeichen-Werkzeug, core/lesezeichen.py).
    # EN: Bookmark/table-of-contents entry for this page (empty title =
    #     no bookmark here). Level 1 = chapter, level 2 = sub-chapter
    #     (see the bookmarks tool, core/lesezeichen.py).
    lesezeichen_titel: str = ""
    lesezeichen_ebene: int = 1
    # DE: Schwaerzungs-Rechtecke (x0, y0, x1, y1) als Anteile 0..1 der
    #     Seite (nach Drehung/Spiegelung) -- siehe core/schwaerzung.py.
    #     Deckend schwarz, WIRD beim Export dauerhaft in die Pixel
    #     eingebrannt (nicht nur optisch ueberdeckt), siehe dort.
    # EN: Redaction rectangles (x0, y0, x1, y1) as fractions 0..1 of the
    #     page (after rotation/mirroring) -- see core/schwaerzung.py.
    #     Fully opaque black, PERMANENTLY burned into the pixels on
    #     export (not just visually covered), see there.
    schwaerzungen: list[tuple[float, float, float, float]] = field(default_factory=list)
    # DE: Beginn einer neuen PDF-Seitenbeschriftungs-Gruppe HIER (siehe
    #     Werkzeug "Seiten benennen", core/seitenbeschriftung.py). None =
    #     keine Markierung, diese Seite setzt einfach die Zaehlung der
    #     vorherigen Gruppe fort. Ist ein Stil gesetzt, beginnt ab dieser
    #     Seite eine neue Gruppe mit `beschriftung_praefix` und
    #     `beschriftung_start` als erster Nummer -- gueltige Stile:
    #     "D" (1,2,3), "R"/"r" (roemisch gross/klein), "A"/"a" (Buchstaben
    #     gross/klein), "" (keine Nummer, nur Praefix). Absichtlich an der
    #     WorkingPage selbst haengend (nicht an einer Listenposition), wie
    #     bei Lesezeichen: bleibt beim Umsortieren/Einfuegen an der
    #     richtigen physischen Seite haengen, die tatsaechliche
    #     Startnummer im PDF wird erst beim Export aus der dann aktuellen
    #     Reihenfolge berechnet.
    # EN: Start a new PDF page-label group HERE (see the "Name pages"
    #     tool, core/seitenbeschriftung.py). None = no marker, this page
    #     simply continues the previous group's count. If a style is set,
    #     a new group starts at this page with `beschriftung_praefix` and
    #     `beschriftung_start` as its first number -- valid styles: "D"
    #     (1,2,3), "R"/"r" (roman upper/lower), "A"/"a" (letters upper/
    #     lower), "" (no number, prefix only). Deliberately attached to
    #     the WorkingPage itself (not a list position), like bookmarks:
    #     stays with the correct physical page when reordering/inserting,
    #     the actual start number in the PDF is computed at export time
    #     from whatever order is current then.
    # DE: Weitere Lesezeichen derselben Seite aus der Quell-PDF (Ebene,
    #     Titel) -- eine Seite kann mehrere haben, das Lesezeichen-Werkzeug
    #     bearbeitet nur den Haupteintrag oben. Werden beim Export hinter
    #     dem Haupteintrag wieder ausgegeben (siehe core/pdf_struktur.py).
    # EN: Further bookmarks of the same page from the source PDF (level,
    #     title) -- a page can have several, the bookmarks tool only edits
    #     the main entry above. Written out again after the main entry on
    #     export (see core/pdf_struktur.py).
    weitere_lesezeichen: list[tuple[int, str]] = field(default_factory=list)
    beschriftung_stil: str | None = None
    beschriftung_praefix: str = ""
    beschriftung_start: int = 1
    # DE: Sichtbare Aufdrucke (Seitenzahl/Stempeltext) als Liste von
    #     core.stempel.Stempel -- werden beim Export als echter, durch-
    #     suchbarer Vektortext auf die Ausgabeseite(n) geschrieben. Wie bei
    #     `schwaerzungen` gilt: Liste nie an Ort und Stelle veraendern,
    #     sondern immer eine neue zuweisen (Rueckgaengig arbeitet mit
    #     flachen Kopien).
    # EN: Visible imprints (page number/stamp text) as a list of
    #     core.stempel.Stempel -- written onto the output page(s) on export
    #     as real, searchable vector text. As with `schwaerzungen`: never
    #     modify the list in place, always assign a new one (undo works
    #     with shallow copies).
    stempel: list = field(default_factory=list)
    # DE: Neue klickbare Sprunglinks auf dieser Seite (Verzeichniseditor):
    #     ((x0, y0, x1, y1) als Anteile 0..1 der angezeigten Seite, uid der
    #     Zielseite). Das Ziel wird ueber `uid` gefunden, damit der Link
    #     auch nach Umsortieren noch auf die richtige Seite zeigt.
    # EN: New clickable jump links on this page (TOC editor): ((x0, y0,
    #     x1, y1) as fractions 0..1 of the displayed page, uid of the target
    #     page). The target is found via `uid` so the link still points at
    #     the right page after reordering.
    links: list = field(default_factory=list)
    # DE: Dauerhafte Kennung dieser Arbeitsseite (bleibt bei Rueckgaengig-
    #     Kopien und 1:1-Ersetzungen wie Zuschneiden/Texterkennung gleich).
    # EN: Persistent identity of this working page (stays the same across
    #     undo copies and 1:1 replacements such as crop/text recognition).
    uid: int = field(default_factory=lambda: next(_UID_ZAEHLER))

    @property
    def unveraendert(self) -> bool:
        """DE: True, wenn weder gedreht, gespiegelt noch geteilt wurde.
        EN: True if neither rotated, mirrored, nor split."""
        return self.rotation == 0.0 and not self.spiegel_h and not self.spiegel_v and self.split is None


class PasswortGeschuetzt(Exception):
    """DE: Die PDF braucht ein Oeffnungspasswort.
    EN: The PDF needs an open password."""

    def __init__(self, pfad: Path) -> None:
        super().__init__(str(pfad))
        self.pfad = pfad


def ist_unterstuetzt(path: Path) -> bool:
    """DE: Prueft, ob das Dateiformat verarbeitet werden kann.
    EN: Checks whether the file format can be processed."""
    return path.suffix.lower() in UNTERSTUETZTE_ENDUNGEN


def datei_aufschluesseln(path: Path) -> list[PageSource]:
    """
    DE: Alle Seiten bzw. Frames einer Datei als PageSource-Liste liefern.
        Bei PDF ist das eine Seite pro Dokumentseite, bei Bildern eine
        PageSource pro Frame (bei TIFF koennen das mehrere sein).

    EN: Return all pages/frames of a file as a list of PageSource objects.
        For PDFs that's one entry per document page; for images it's one
        entry per frame (a TIFF may contain several).
    """
    endung = path.suffix.lower()
    if endung == PDF_ENDUNG:
        with fitz.open(path) as doc:
            if doc.needs_pass:
                # DE: Mit Oeffnungspasswort geschuetzt -- frueher lief das
                #     ungefangen in einen Fehler beim Rendern, ohne Meldung.
                # EN: Protected by an open password -- this used to run
                #     uncaught into a rendering error, without a message.
                raise PasswortGeschuetzt(path)
            anzahl = doc.page_count
        return [PageSource(path, i, "pdf") for i in range(anzahl)]
    if endung in BILD_ENDUNGEN:
        with Image.open(path) as im:
            anzahl = getattr(im, "n_frames", 1)
        return [PageSource(path, i, "image") for i in range(anzahl)]
    raise ValueError(f"Nicht unterstuetztes Dateiformat: {path.suffix}")


def _exif_ausrichtung(im: Image.Image) -> int:
    try:
        return int(im.getexif().get(0x0112, 1) or 1)
    except Exception:  # noqa: BLE001
        return 1


def bild_als_rgb(im: Image.Image) -> Image.Image:
    """
    DE: Ein (bereits auf den richtigen Frame gesetztes) Bild korrekt nach
        RGB wandeln -- frueher einfach im.convert("RGB"), was drei Fehler
        hatte: EXIF-Ausrichtung ignoriert (Handyfotos landeten quer),
        transparente PNG-Flaechen wurden SCHWARZ statt weiss, 16-Bit-
        Graustufen-TIFFs wurden fast weiss (Werte > 255 abgeschnitten).
    EN: Convert an image (already set to the right frame) to RGB
        correctly -- previously plain im.convert("RGB"), which had three
        bugs: EXIF orientation ignored (phone photos ended up sideways),
        transparent PNG areas turned BLACK instead of white, 16-bit
        grayscale TIFFs turned almost white (values > 255 clipped).
    """
    bild = ImageOps.exif_transpose(im) if _exif_ausrichtung(im) != 1 else im
    if bild.mode in ("I;16", "I;16B", "I;16L", "I;16N", "I"):
        import numpy as np
        daten = np.asarray(bild, dtype=np.float64)
        hoechst = daten.max() if daten.size else 0
        teiler = 257.0 if hoechst > 255 and hoechst <= 65535 else (hoechst / 255.0 if hoechst > 255 else 1.0)
        bild = Image.fromarray(np.clip(daten / teiler, 0, 255).astype(np.uint8), mode="L")
    if bild.mode in ("RGBA", "LA", "PA") or (bild.mode == "P" and "transparency" in bild.info):
        rgba = bild.convert("RGBA")
        weiss = Image.new("RGB", rgba.size, (255, 255, 255))
        weiss.paste(rgba, mask=rgba.getchannel("A"))
        return weiss
    return bild.convert("RGB")


def bild_dpi(im: Image.Image) -> tuple[float, float]:
    """DE: Aufloesung aus den Bildmetadaten lesen, sonst STANDARD_DPI.
    EN: Read resolution from image metadata, falling back to STANDARD_DPI."""
    dpi = im.info.get("dpi")
    if dpi and dpi[0] and dpi[1]:
        return float(dpi[0]), float(dpi[1])
    return STANDARD_DPI, STANDARD_DPI


def seitengroesse_pt(source: PageSource) -> tuple[float, float]:
    """
    DE: Physische Seitengroesse in PDF-Punkten (1/72 Zoll) liefern. Bei
        Bildern wird das aus Pixelmasse und DPI berechnet -- so bekommt ein
        mit 600 dpi gescanntes A4-Blatt auch als PDF-Seite die Groesse von
        A4 und nicht irgendeine willkuerliche Pixelgroesse.

    EN: Return the physical page size in PDF points (1/72 inch). For images
        this is computed from pixel dimensions and DPI -- so a page scanned
        at 600 dpi ends up the correct physical page size (e.g. A4) in the
        resulting PDF instead of some arbitrary pixel-based size.
    """
    if source.kind == "pdf":
        with fitz.open(source.path) as doc:
            page = doc[source.index]
            return page.rect.width, page.rect.height
    with Image.open(source.path) as im:
        im.seek(source.index)
        dpi_x, dpi_y = bild_dpi(im)
        breite_pt = im.width / dpi_x * 72.0
        hoehe_pt = im.height / dpi_y * 72.0
        if _exif_ausrichtung(im) in (5, 6, 7, 8):
            # DE: EXIF dreht um 90 Grad -- Seite hoch statt quer.
            # EN: EXIF rotates by 90 degrees -- page portrait instead of landscape.
            return hoehe_pt, breite_pt
        return breite_pt, hoehe_pt


def render_rgb(source: PageSource, max_dim: int) -> tuple[bytes, int, int]:
    """
    DE: Seite als rohe RGB-Bytes fuer eine Miniaturansicht rendern. Liefert
        (rgb_bytes, breite_px, hoehe_px); die laengere Kante wird auf
        max_dim begrenzt. PDF-Seiten werden ueber PyMuPDF gerastert, Bilder
        (auch einzelne TIFF-Frames) ueber Pillow.

    EN: Render a page as raw RGB bytes for a thumbnail preview. Returns
        (rgb_bytes, width_px, height_px); the longer edge is capped at
        max_dim. PDF pages are rasterized via PyMuPDF, images (including
        individual TIFF frames) via Pillow.
    """
    if source.kind == "pdf":
        with fitz.open(source.path) as doc:
            page = doc[source.index]
            skala = max_dim / max(page.rect.width, page.rect.height)
            skala = min(skala, 4.0)  # DE: Vergroesserung deckeln / EN: cap upscaling
            pix = page.get_pixmap(matrix=fitz.Matrix(skala, skala), colorspace=fitz.csRGB, alpha=False)
            return bytes(pix.samples), pix.width, pix.height
    with Image.open(source.path) as im:
        im.seek(source.index)
        rgb = bild_als_rgb(im)
        rgb.thumbnail((max_dim, max_dim), Image.LANCZOS)
        return rgb.tobytes(), rgb.width, rgb.height
