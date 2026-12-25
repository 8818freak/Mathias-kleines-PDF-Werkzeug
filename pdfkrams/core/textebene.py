"""
DE: Textebene einer Seite: vorhandenen Text lesen (z. B. fuer "Text aus
    einem Bereich uebernehmen" im Betrachter) und eine UNSICHTBARE, per
    Texterkennung (core/ocr.py) erzeugte Textebene in eine Seite
    einbauen, damit sich gescannte Seiten in Acrobat & Co. durchsuchen
    und markieren lassen. Qt-frei.

    Koordinaten: Rechtecke sind wie ueberall im Programm Anteile 0..1 der
    ANGEZEIGTEN Seite (nach eigener /Rotate der PDF-Seite und nach
    `WorkingPage.rotation`), Ursprung oben links.

    Sicherheit: Geschwaerzte Bereiche (`WorkingPage.schwaerzungen`)
    tauchen NIE im gelesenen oder erkannten Text auf -- beim Lesen der
    Textebene werden Woerter, die eine Schwaerzung beruehren, verworfen,
    vor jeder Texterkennung werden die Schwaerzungen ins Bild bzw. (bei
    seite_mit_textebene) per echter Schwaerzung in die Seite eingebrannt.

EN: A page's text layer: read existing text (e.g. for "take text from an
    area" in the viewer) and build an INVISIBLE text layer produced by
    text recognition (core/ocr.py) into a page, so scanned pages become
    searchable and selectable in Acrobat & co. Qt-free.

    Coordinates: rectangles are, as everywhere in the program, fractions
    0..1 of the DISPLAYED page (after the PDF page's own /Rotate and after
    `WorkingPage.rotation`), origin top left.

    Security: redacted areas (`WorkingPage.schwaerzungen`) NEVER appear in
    read or recognized text -- when reading the text layer, words touching
    a redaction are discarded; before any recognition the redactions are
    burned into the image or (for seite_mit_textebene) into the page via
    true redaction.
"""

from __future__ import annotations

import copy
import uuid
from pathlib import Path
from typing import Any, Callable

import pymupdf as fitz  # PyMuPDF (neuer Modulname / new module name)
from PIL import Image

from . import arbeitsordner, ocr
from .document import PageSource, WorkingPage
from .rotate import ist_rechter_winkel, normalisiert, rotiertes_bild
from .schwaerzung import schwaerzungen_anwenden

Rechteck = tuple[float, float, float, float]
# DE: Optionaler "Ausfuehrer" fuer die eigentliche Erkennung: bekommt eine
#     argumentlose Funktion und liefert deren Ergebnis -- die GUI fuehrt sie
#     damit in einem Hintergrund-Thread aus und haelt die Oberflaeche
#     bedienbar (Lektion 2). Nur die Erkennung selbst (ohne PyMuPDF) laeuft
#     dort, Rendern/Schreiben bleibt im aufrufenden Thread.
# EN: Optional "runner" for the actual recognition: receives an argument-
#     less function and returns its result -- the GUI uses it to run it in
#     a background thread and keep the interface responsive (lesson 2).
#     Only the recognition itself (no PyMuPDF) runs there, rendering/writing
#     stays in the calling thread.
Ausfuehrer = Callable[[Callable[[], Any]], Any]

# DE: Aufloesung fuer die Texterkennung (nur zur Analyse gerendert, landet
#     nie in der Ausgabedatei -- Lektion 3 betrifft das daher nicht).
# EN: Resolution for text recognition (rendered for analysis only, never
#     ends up in the output file -- so lesson 3 doesn't apply).
OCR_DPI = 300.0
# DE: Obergrenze der laengeren Bildkante beim Rendern fuer die Erkennung.
# EN: Upper limit of the longer image edge when rendering for recognition.
_OCR_MAX_KANTE = 7000
# DE: Ausschnitte, deren kuerzere Seite kleiner ist, werden fuer die
#     Erkennung hochskaliert (sehr kleine Bilder erkennt kein Backend gut).
# EN: Crops whose shorter side is smaller are upscaled for recognition
#     (no backend recognizes very small images well).
_MIN_AUSSCHNITT_PX = 96

# DE: Schrift der unsichtbaren Textebene: Standard-Helvetica (eine der 14
#     PDF-Grundschriften, muss nicht eingebettet werden) mit WinAnsi-
#     Kodierung -- deckt Deutsch, Englisch und die westeuropaeischen
#     Sprachen ab. Metriken aus PyMuPDFs eingebauter Helvetica.
# EN: Font of the invisible text layer: standard Helvetica (one of the 14
#     PDF base fonts, needs no embedding) with WinAnsi encoding -- covers
#     German, English and the Western European languages. Metrics from
#     PyMuPDF's built-in Helvetica.
_SCHRIFT = fitz.Font("helv")
_SCHRIFT_NAME = "PKOCR"


# ---------------------------------------------------------------------------
# DE: Hilfsfunktionen
# EN: Helpers
# ---------------------------------------------------------------------------

def _flaeche(r: Rechteck) -> float:
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def _schnitt(a: Rechteck, b: Rechteck) -> float:
    """DE: Flaeche der Ueberschneidung zweier Rechtecke.
    EN: Area of the intersection of two rectangles."""
    return _flaeche((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _normiert(r: Rechteck) -> Rechteck:
    x0, y0, x1, y1 = r
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _beruehrt_schwaerzung(r: Rechteck, schwaerzungen) -> bool:
    """DE: True, wenn das Rechteck irgendeine Schwaerzung auch nur streift.
    EN: True if the rectangle even grazes any redaction."""
    return any(_schnitt(r, _normiert(s)) > 0.0 for s in schwaerzungen)


def _zeilen_bilden(woerter: list[tuple[str, Rechteck]]) -> list[list[tuple[str, Rechteck]]]:
    """
    DE: Woerter (Rechtecke in angezeigten Koordinaten) zu Zeilen gruppieren
        und in Lesereihenfolge bringen: von oben nach unten, innerhalb
        einer Zeile von links nach rechts. Ein Wort gehoert zur Zeile,
        wenn es sich senkrecht zu mehr als der Haelfte der kleineren Hoehe
        mit ihr ueberlappt.
    EN: Group words (rectangles in displayed coordinates) into lines and
        put them in reading order: top to bottom, within a line left to
        right. A word belongs to a line if it overlaps it vertically by
        more than half of the smaller height.
    """
    zeilen: list[dict] = []
    for wort in sorted(woerter, key=lambda w: (w[1][1] + w[1][3]) / 2):
        _text, (x0, y0, x1, y1) = wort
        h = y1 - y0
        ziel = None
        for zeile in zeilen:
            ueberlappung = min(y1, zeile["y1"]) - max(y0, zeile["y0"])
            if ueberlappung > 0.5 * min(h, zeile["y1"] - zeile["y0"]):
                ziel = zeile
                break
        if ziel is None:
            zeilen.append({"y0": y0, "y1": y1, "woerter": [wort]})
        else:
            ziel["woerter"].append(wort)
            ziel["y0"], ziel["y1"] = min(ziel["y0"], y0), max(ziel["y1"], y1)
    zeilen.sort(key=lambda z: z["y0"])
    return [sorted(z["woerter"], key=lambda w: w[1][0]) for z in zeilen]


def _als_text(woerter: list[tuple[str, Rechteck]]) -> str:
    """DE: Woerter einer Zeile mit Leerzeichen, Zeilen mit Zeilenumbruch.
    EN: Words of a line joined by spaces, lines by line breaks."""
    return "\n".join(" ".join(t for t, _r in zeile) for zeile in _zeilen_bilden(woerter)).strip()


def _gesamtrotation(wp: WorkingPage, seite: fitz.Page) -> int:
    """DE: Angezeigte Drehung = eigene /Rotate + WorkingPage.rotation (rechter Winkel).
    EN: Displayed rotation = own /Rotate + WorkingPage.rotation (right angle)."""
    return int(round(seite.rotation + normalisiert(wp.rotation))) % 360


def _anzeige_woerter(seite: fitz.Page) -> list[tuple[str, Rechteck, tuple[int, int, int]]]:
    """DE: Alle Woerter der Seite mit Rechtecken als Anteile der ANGEZEIGTEN
        Seite (die Drehung muss vorher per set_rotation gesetzt sein) und
        MuPDFs (Block, Zeile, Wort)-Nummern -- diese folgen der Schreib-
        richtung des Textes, auch wenn er in der Anzeige quer steht.
    EN: All words of the page with rectangles as fractions of the DISPLAYED
        page (the rotation must have been set beforehand via set_rotation)
        and MuPDF's (block, line, word) numbers -- these follow the text's
        writing direction, even if it is sideways in the display."""
    breite, hoehe = seite.rect.width, seite.rect.height
    if breite <= 0 or hoehe <= 0:
        return []
    matrix = seite.rotation_matrix
    ergebnis = []
    for eintrag in seite.get_text("words", sort=False):
        text = eintrag[4].strip()
        if not text:
            continue
        r = fitz.Rect(eintrag[:4]) * matrix
        r.normalize()
        ergebnis.append((text, (r.x0 / breite, r.y0 / hoehe, r.x1 / breite, r.y1 / hoehe),
                         (eintrag[5], eintrag[6], eintrag[7])))
    return ergebnis


def textebene_art(source: PageSource) -> str:
    """
    DE: Art der vorhandenen Textebene: "" (kein Text, z. B. reiner Scan
        oder Bilddatei), "unsichtbar" (nur unsichtbarer Text -- typisch
        fuer eine fruehere Texterkennung) oder "sichtbar" (echter, sicht-
        barer Text, z. B. aus Word erzeugte PDF).
    EN: Kind of the existing text layer: "" (no text, e.g. a pure scan or
        an image file), "unsichtbar" (invisible text only -- typical of an
        earlier text recognition) or "sichtbar" (real, visible text, e.g. a
        PDF created from Word).
    """
    if source.kind != "pdf":
        return ""
    with fitz.open(source.path) as doc:
        seite = doc[source.index]
        if not seite.get_text("text").strip():
            return ""
        try:
            spuren = seite.get_texttrace()
        except Exception:  # noqa: BLE001 -- DE: im Zweifel "sichtbar" / EN: if in doubt "visible"
            return "sichtbar"
        for spur in spuren:
            zeichen = "".join(chr(c[0]) for c in spur.get("chars", ()) if c[0] > 0)
            if zeichen.strip() and spur.get("type") != 3 and spur.get("opacity", 1) > 0:
                return "sichtbar"
        return "unsichtbar"


def hat_textebene(source: PageSource) -> bool:
    """DE: True, wenn die Seite (PDF) bereits Text enthaelt -- sichtbar oder unsichtbar.
    EN: True if the page (PDF) already contains text -- visible or invisible."""
    if source.kind != "pdf":
        return False
    with fitz.open(source.path) as doc:
        return bool(doc[source.index].get_text("text").strip())


# ---------------------------------------------------------------------------
# DE: Text in einem Bereich
# EN: Text in an area
# ---------------------------------------------------------------------------

def _bereich_aus_textebene(wp: WorkingPage, anteil: Rechteck) -> str:
    """DE: Woerter der vorhandenen Textebene im Bereich (ohne geschwaerzte).
    EN: Words of the existing text layer in the area (without redacted ones)."""
    with fitz.open(wp.source.path) as doc:
        seite = doc[wp.source.index]
        seite.set_rotation(_gesamtrotation(wp, seite))  # DE: nur im Speicher / EN: in memory only
        treffer = []
        for text, r, nummern in _anzeige_woerter(seite):
            flaeche = _flaeche(r)
            if flaeche <= 0 or _schnitt(r, anteil) < 0.5 * flaeche:
                continue
            if _beruehrt_schwaerzung(r, wp.schwaerzungen):
                continue
            treffer.append((nummern, text))
    # DE: Reihenfolge und Zeilen nach MuPDFs Block-/Zeilennummern.
    # EN: Order and lines by MuPDF's block/line numbers.
    treffer.sort()
    zeilen: list[list[str]] = []
    letzte = None
    for (block, zeile, _wort), text in treffer:
        if (block, zeile) != letzte:
            zeilen.append([])
            letzte = (block, zeile)
        zeilen[-1].append(text)
    return "\n".join(" ".join(z) for z in zeilen).strip()


def _erkannte_woerter(ergebnis: list[ocr.Erkannt]) -> list[tuple[str, Rechteck]]:
    """DE: Woerter aller erkannten Zeilen (ohne Wortrahmen: die Zeile als ein "Wort").
    EN: Words of all recognized lines (without word boxes: the line as one "word")."""
    woerter: list[tuple[str, Rechteck]] = []
    for zeile in ergebnis:
        if zeile.woerter:
            woerter.extend(zeile.woerter)
        elif zeile.text.strip():
            woerter.append((zeile.text, zeile.rechteck))
    return woerter


def _quer_anteil(woerter: list[tuple[str, Rechteck]], breite: int, hoehe: int) -> tuple[int, int]:
    """DE: (Zeichen in liegenden, Zeichen in stehenden Wortrahmen) -- nur
        Woerter ab 3 Zeichen zaehlen, kurze sind fast quadratisch.
    EN: (characters in landscape, characters in portrait word boxes) --
        only words of 3+ characters count, short ones are nearly square."""
    liegend = stehend = 0
    for text, (x0, y0, x1, y1) in woerter:
        if len(text) < 3:
            continue
        w, h = (x1 - x0) * breite, (y1 - y0) * hoehe
        if w >= h:
            liegend += len(text)
        else:
            stehend += len(text)
    return liegend, stehend


def _leserichtung(ergebnis: list[ocr.Erkannt]) -> int:
    """DE: Zeichen in Zeilen, deren Woerter von links nach rechts laufen,
        minus Zeichen in Zeilen, die rueckwaerts laufen -- negativ heisst:
        das Bild steht auf dem Kopf (Vision liest auch kopfstehenden Text,
        die Wortrahmen verraten dann aber die Richtung).
    EN: Characters in lines whose words run left to right, minus
        characters in lines running backwards -- negative means the image
        is upside down (Vision reads upside-down text too, but the word
        boxes then reveal the direction)."""
    wert = 0
    for zeile in ergebnis:
        if len(zeile.woerter) < 2:
            continue
        mitten = [(r[0] + r[2]) / 2 for _t, r in zeile.woerter]
        if all(b > a for a, b in zip(mitten, mitten[1:])):
            wert += len(zeile.text)
        elif all(b < a for a, b in zip(mitten, mitten[1:])):
            wert -= len(zeile.text)
    return wert


def aufrecht_erkennen(bild: Image.Image, sprachen: list[str] | None = None,
                      ausfuehren: Ausfuehrer | None = None) -> tuple[list[tuple[str, Rechteck]], int]:
    """
    DE: Text erkennen; steht er quer (ueberwiegend hochkant liegende
        Wortrahmen, z. B. eine nicht gerade gedrehte Querformat-Seite) oder
        auf dem Kopf, wird zusaetzlich das passend gedrehte Bild erkannt
        und das Ergebnis genommen, das am besten waagerecht und von links
        nach rechts laeuft. Liefert (Woerter in Lesereihenfolge mit
        Rechtecken als Anteile des AUFRECHTEN Bildes, Drehung im
        Uhrzeigersinn, die `bild` aufrecht macht: 0/90/180/270).
    EN: Recognize text; if it is sideways (mostly portrait word boxes,
        e.g. a landscape page not rotated upright) or upside down, the
        suitably rotated image is recognized as well and the result that
        best runs horizontally and left to right is taken. Returns (words
        in reading order with rectangles as fractions of the UPRIGHT image,
        clockwise rotation that makes `bild` upright: 0/90/180/270).
    """
    def bewerten(b: Image.Image) -> tuple[int, int, int, list[tuple[str, Rechteck]]]:
        if ausfuehren is None:
            ergebnis = ocr.erkennen(b, sprachen)
        else:
            ergebnis = ausfuehren(lambda: ocr.erkennen(b, sprachen))
        woerter = _erkannte_woerter(ergebnis)
        liegend, stehend = _quer_anteil(woerter, b.width, b.height)
        return liegend + _leserichtung(ergebnis), liegend, stehend, woerter

    wert, liegend, stehend, woerter = bewerten(bild)
    beste = (wert, woerter, 0)
    if stehend > liegend:
        kandidaten = (90, 270)
    elif wert < liegend:
        kandidaten = (180,)  # DE: liegend, aber rueckwaerts / EN: landscape, but backwards
    else:
        kandidaten = ()
    for drehung in kandidaten:
        # DE: PIL dreht gegen den Uhrzeigersinn -> Vorzeichen umdrehen.
        # EN: PIL rotates counter-clockwise -> flip the sign.
        k_wert, _l, _s, k_woerter = bewerten(bild.rotate(-drehung, expand=True))
        if k_wert > beste[0]:
            beste = (k_wert, k_woerter, drehung)
    _wert, woerter, drehung = beste
    return [w for zeile in _zeilen_bilden(woerter) for w in zeile], drehung


def _bereich_per_ocr(wp: WorkingPage, anteil: Rechteck, sprachen, ausfuehren=None) -> str:
    """DE: Angezeigte Seite rendern, Schwaerzungen einbrennen, Ausschnitt erkennen.
    EN: Render the displayed page, burn in redactions, recognize the crop."""
    bild, _dpi = rotiertes_bild(wp.source, wp.rotation, wp.spiegel_h, wp.spiegel_v, dpi=OCR_DPI)
    bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
    b, h = bild.size
    kasten = (max(0, int(anteil[0] * b)), max(0, int(anteil[1] * h)),
              min(b, int(round(anteil[2] * b))), min(h, int(round(anteil[3] * h))))
    if kasten[2] - kasten[0] < 2 or kasten[3] - kasten[1] < 2:
        return ""
    ausschnitt = bild.crop(kasten)
    kurz = min(ausschnitt.size)
    if kurz < _MIN_AUSSCHNITT_PX:
        faktor = _MIN_AUSSCHNITT_PX / kurz
        ausschnitt = ausschnitt.resize((max(1, round(ausschnitt.width * faktor)),
                                        max(1, round(ausschnitt.height * faktor))),
                                       Image.Resampling.LANCZOS)
    # DE: Weisser Rand hilft der Erkennung bei knapp gezogenen Rahmen.
    # EN: A white border helps recognition with tightly drawn boxes.
    rand = 16
    mit_rand = Image.new("RGB", (ausschnitt.width + 2 * rand, ausschnitt.height + 2 * rand), (255, 255, 255))
    mit_rand.paste(ausschnitt.convert("RGB"), (rand, rand))
    woerter, _drehung = aufrecht_erkennen(mit_rand, sprachen, ausfuehren)
    return _als_text(woerter)


def text_im_bereich(wp: WorkingPage, anteil: tuple[float, float, float, float],
                    sprachen: list[str] | None = None,
                    ausfuehren: Ausfuehrer | None = None) -> tuple[str, str]:
    """
    DE: Text in einem Rechteck der ANGEZEIGTEN Seite (`anteil` = x0, y0,
        x1, y1 als Anteile 0..1, nach eigener /Rotate und `wp.rotation`).
        Zuerst aus der vorhandenen Textebene (nur PDF-Quelle, Drehung in
        90-Grad-Schritten ohne Spiegelung; Woerter in Lesereihenfolge,
        Zeilen durch Zeilenumbruch getrennt), sonst per Texterkennung nur
        dieses Ausschnitts. Liefert (Text, Quelle) mit Quelle
        "textebene", "ocr" oder "" (nichts gefunden / Texterkennung nicht
        verfuegbar). Geschwaerzte Bereiche erscheinen nie im Ergebnis.
        Wirft keine Ausnahme bei fehlender Texterkennung.
    EN: Text in a rectangle of the DISPLAYED page (`anteil` = x0, y0, x1,
        y1 as fractions 0..1, after own /Rotate and `wp.rotation`). First
        from the existing text layer (PDF source only, rotation in
        90-degree steps without mirroring; words in reading order, lines
        separated by line breaks), otherwise via text recognition of just
        this crop. Returns (text, source) with source "textebene", "ocr" or
        "" (nothing found / text recognition unavailable). Redacted areas
        never appear in the result. Raises no exception if text
        recognition is missing.

    DE: `ausfuehren` -- siehe Ausfuehrer oben (optional, fuer die GUI).
    EN: `ausfuehren` -- see Ausfuehrer above (optional, for the GUI).
    """
    anteil = _normiert(tuple(max(0.0, min(1.0, v)) for v in anteil))  # type: ignore[arg-type]
    if _flaeche(anteil) <= 0:
        return "", ""
    if (wp.source.kind == "pdf" and not wp.spiegel_h and not wp.spiegel_v
            and ist_rechter_winkel(wp.rotation) and hat_textebene(wp.source)):
        text = _bereich_aus_textebene(wp, anteil)
        if text:
            return text, "textebene"
    if not ocr.verfuegbar()[0]:
        return "", ""
    try:
        text = _bereich_per_ocr(wp, anteil, sprachen, ausfuehren)
    except ocr.OcrFehler:
        return "", ""
    return (text, "ocr") if text else ("", "")


# ---------------------------------------------------------------------------
# DE: Unsichtbare Textebene einbauen
# EN: Building in an invisible text layer
# ---------------------------------------------------------------------------

def _pdf_zu_mupdf_ungedreht(seite: fitz.Page) -> fitz.Matrix:
    """DE: Matrix PDF-Koordinaten -> ungedrehte MuPDF-Koordinaten. PyMuPDFs
        `transformation_matrix` beruecksichtigt bei gedrehten Seiten den
        CropBox-Versatz nicht (gemessen) -- daher kurz ungedreht ablesen.
    EN: Matrix PDF coordinates -> unrotated MuPDF coordinates. PyMuPDF's
        `transformation_matrix` ignores the CropBox offset on rotated pages
        (measured) -- hence read it briefly unrotated."""
    rotation = seite.rotation
    if rotation == 0:
        return seite.transformation_matrix
    seite.set_rotation(0)
    try:
        return fitz.Matrix(seite.transformation_matrix)
    finally:
        seite.set_rotation(rotation)


def _schrift_eintragen(doc: fitz.Document, seite: fitz.Page) -> None:
    """DE: Helvetica (WinAnsi) unter eigenem Namen in die Seitenressourcen
        eintragen -- auch wenn /Resources bzw. /Font indirekte Objekte sind.
    EN: Register Helvetica (WinAnsi) under our own name in the page
        resources -- even if /Resources or /Font are indirect objects."""
    schrift_xref = doc.get_new_xref()
    doc.update_object(schrift_xref, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                                    "/Encoding /WinAnsiEncoding >>")
    ziel, pfad = seite.xref, ""
    for schluessel in ("Resources", "Font"):
        art, wert = doc.xref_get_key(ziel, pfad + schluessel)
        if art == "xref":
            ziel, pfad = int(wert.split()[0]), ""
        elif art == "dict":
            pfad += schluessel + "/"
        else:
            doc.xref_set_key(ziel, pfad + schluessel, "<<>>")
            pfad += schluessel + "/"
    doc.xref_set_key(ziel, pfad + _SCHRIFT_NAME, f"{schrift_xref} 0 R")


def textebene_einbauen(seite: fitz.Page, woerter: list[tuple[str, Rechteck]], drehung: int = 0) -> int:
    """
    DE: Unsichtbaren Text (Darstellungsmodus 3) fuer jedes Wort genau in
        seinen Rahmen schreiben: Schriftgroesse = Rahmenhoehe, horizontale
        Skalierung = Rahmenbreite -- so passen Markieren und Suchen in
        Acrobat zum Bild. `woerter` = (Text, Rechteck als Anteile der
        ANGEZEIGTEN Seite, also nach /Rotate). Funktioniert auf gedrehten
        Seiten und mit verschobener CropBox. Zeichen ausserhalb von
        WinAnsi (z. B. Kyrillisch, CJK) landen als "?" in der Textebene.
        Liefert die Anzahl geschriebener Woerter.
    EN: Write invisible text (render mode 3) for every word exactly into
        its box: font size = box height, horizontal scaling = box width --
        so selecting and searching in Acrobat match the image. `woerter` =
        (text, rectangle as fractions of the DISPLAYED page, i.e. after
        /Rotate). Works on rotated pages and with a shifted CropBox.
        Characters outside WinAnsi (e.g. Cyrillic, CJK) end up as "?" in
        the text layer. Returns the number of words written.

    DE: `drehung` (0/90/180/270, im Uhrzeigersinn): steht der Text in der
        Anzeige quer, sind die Rechtecke Anteile des um `drehung` gedrehten,
        aufrechten Bildes (siehe aufrecht_erkennen) -- der unsichtbare Text
        laeuft dann in Schreibrichtung des sichtbaren.
    EN: `drehung` (0/90/180/270, clockwise): if the text is sideways in the
        display, the rectangles are fractions of the image rotated upright
        by `drehung` (see aufrecht_erkennen) -- the invisible text then
        runs in the writing direction of the visible one.
    """
    doc = seite.parent
    breite, hoehe = seite.rect.width, seite.rect.height
    # DE: angezeigt -> ungedreht (MuPDF) -> PDF-Benutzerraum.
    # EN: displayed -> unrotated (MuPDF) -> PDF user space.
    gesamt = seite.derotation_matrix * ~_pdf_zu_mupdf_ungedreht(seite)
    # DE: aufrechtes Bild (Punkte) -> angezeigte Seite (Punkte).
    # EN: upright image (points) -> displayed page (points).
    drehung = int(drehung) % 360
    if drehung in (90, 270):
        breite, hoehe = hoehe, breite  # DE: Masse des aufrechten Rahmens / EN: size of the upright frame
    aufrecht_zu_anzeige = {
        0: fitz.Matrix(1, 0, 0, 1, 0, 0),
        90: fitz.Matrix(0, -1, 1, 0, 0, breite),
        180: fitz.Matrix(-1, 0, 0, -1, breite, hoehe),
        270: fitz.Matrix(0, 1, -1, 0, hoehe, 0),
    }[drehung]
    gesamt = aufrecht_zu_anzeige * gesamt
    aufstieg, abstieg = _SCHRIFT.ascender, _SCHRIFT.descender
    befehle = ["q", "BT", "3 Tr"]
    anzahl = 0
    for text, (x0, y0, x1, y1) in woerter:
        text = text.strip()
        if not text:
            continue
        rx0, ry0, rx1, ry1 = x0 * breite, y0 * hoehe, x1 * breite, y1 * hoehe
        if rx1 - rx0 <= 0 or ry1 - ry0 <= 0:
            continue
        groesse = (ry1 - ry0) / (aufstieg - abstieg)
        roh = text.encode("cp1252", "replace")
        natuerlich = _SCHRIFT.text_length(roh.decode("cp1252", "replace"), groesse)
        if natuerlich <= 0:
            continue
        skala = (rx1 - rx0) / natuerlich
        # DE: Leerzeichen hinter jedem Wort (gleich skaliert, ragt in die
        #     Luecke) -- sonst klebt Acrobat/MuPDF die Woerter beim
        #     Kopieren zusammen ("Prüfberichtfür").
        # EN: A space after every word (same scaling, reaches into the
        #     gap) -- otherwise Acrobat/MuPDF glue words together on copy.
        roh += b" "
        grundlinie = ry1 + abstieg * groesse
        # DE: Textmatrix in angezeigten Koordinaten (y nach unten, daher -groesse).
        # EN: Text matrix in displayed coordinates (y downwards, hence -groesse).
        m = fitz.Matrix(skala * groesse, 0, 0, -groesse, rx0, grundlinie) * gesamt
        befehle.append(f"/{_SCHRIFT_NAME} 1 Tf {m.a:.5f} {m.b:.5f} {m.c:.5f} {m.d:.5f} "
                       f"{m.e:.3f} {m.f:.3f} Tm <{roh.hex()}> Tj")
        anzahl += 1
    if not anzahl:
        return 0
    befehle += ["ET", "Q"]
    seite.wrap_contents()
    _schrift_eintragen(doc, seite)
    strom_xref = doc.get_new_xref()
    doc.update_object(strom_xref, "<<>>")
    doc.update_stream(strom_xref, "\n".join(befehle).encode("latin-1"))
    inhalte = seite.get_contents() + [strom_xref]
    doc.xref_set_key(seite.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in inhalte) + "]")
    return anzahl


def _unsichtbaren_text_entfernen(seite: fitz.Page) -> None:
    """DE: Vorhandenen (unsichtbaren) Text der ganzen Seite loeschen, Bilder
        und Grafik bleiben unberuehrt, Links werden wiederhergestellt --
        fuer "neu erkennen" einer Seite mit alter OCR-Ebene.
    EN: Delete the page's existing (invisible) text, images and graphics
        stay untouched, links are restored -- for "recognize again" on a
        page with an old OCR layer."""
    links = seite.get_links()
    gesamt = (seite.rect * seite.derotation_matrix).normalize()
    seite.add_redact_annot(gesamt, fill=False, cross_out=False)
    seite.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                           graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                           text=fitz.PDF_REDACT_TEXT_REMOVE)
    vorhanden = {tuple(round(v, 1) for v in l["from"]) for l in seite.get_links()}
    for link in links:
        if tuple(round(v, 1) for v in link["from"]) in vorhanden:
            continue
        link.pop("xref", None)
        link.pop("id", None)
        try:
            seite.insert_link(link)
        except Exception:  # noqa: BLE001 -- DE: Link nicht wiederherstellbar / EN: link not restorable
            pass


def seite_erkennen(seite: fitz.Page, sprachen: list[str] | None = None,
                   ausfuehren: Ausfuehrer | None = None) -> tuple[list[tuple[str, Rechteck]], int]:
    """DE: Angezeigte Seite rendern und Woerter erkennen -- Ergebnis wie
        aufrecht_erkennen() (Woerter, Drehung), passend fuer textebene_einbauen().
    EN: Render the displayed page and recognize words -- result as with
        aufrecht_erkennen() (words, rotation), suitable for textebene_einbauen()."""
    langkante = max(seite.rect.width, seite.rect.height) / 72.0
    dpi = min(OCR_DPI, _OCR_MAX_KANTE / langkante) if langkante > 0 else OCR_DPI
    pix = seite.get_pixmap(dpi=int(dpi), colorspace=fitz.csRGB, alpha=False)
    bild = Image.frombytes("RGB", (pix.width, pix.height), bytes(pix.samples))
    return aufrecht_erkennen(bild, sprachen, ausfuehren)


def seite_mit_textebene(wp: WorkingPage, sprachen: list[str] | None = None,
                        alte_textebene_ersetzen: bool = True,
                        ausfuehren: Ausfuehrer | None = None) -> PageSource:
    """
    DE: Erzeugt im Arbeitsordner eine einseitige PDF, die genau wie beim
        Export aussieht (Drehung, Spiegelung und Schwaerzung eingebrannt --
        Schwaerzungen per echter Schwaerzung VOR der Erkennung), plus eine
        unsichtbare Textebene aus der Texterkennung. Stempel, Links,
        Lesezeichen, Seitenbeschriftung und Teilung werden NICHT
        eingebrannt -- sie bleiben an der WorkingPage und werden bei der
        1:1-Ersetzung (liste.mehrere_ersetzen) uebertragen; die neue Seite
        braucht also keine Drehung/Spiegelung mehr. Hat die Seite bereits
        nur unsichtbaren Text (alte OCR) und ist `alte_textebene_ersetzen`
        gesetzt, wird dieser vorher entfernt. Wirft ocr.OcrFehler, wenn
        die Erkennung nicht moeglich ist.
    EN: Creates a single-page PDF in the working folder that looks exactly
        as on export (rotation, mirroring and redaction burned in --
        redactions via true redaction BEFORE recognition), plus an
        invisible text layer from text recognition. Stamps, links,
        bookmarks, page labels and split are NOT burned in -- they stay
        with the WorkingPage and are carried over on the 1:1 replacement
        (liste.mehrere_ersetzen); the new page therefore needs no further
        rotation/mirroring. If the page already has only invisible text
        (old OCR) and `alte_textebene_ersetzen` is set, that is removed
        first. Raises ocr.OcrFehler if recognition isn't possible.

    DE: `ausfuehren` -- siehe Ausfuehrer oben (optional, fuer die GUI);
        Ausnahmen daraus (z. B. Abbruch) werden durchgereicht.
    EN: `ausfuehren` -- see Ausfuehrer above (optional, for the GUI);
        exceptions from it (e.g. cancel) are passed through.
    """
    from .combine import export_pdf  # DE: spaet, gegen Importkreise / EN: late, against import cycles

    ok, hinweis = ocr.verfuegbar()
    if not ok:
        raise ocr.OcrFehler(hinweis)

    kopie = copy.copy(wp)
    kopie.stempel = []
    kopie.links = []
    kopie.lesezeichen_titel = ""
    kopie.weitere_lesezeichen = []
    kopie.beschriftung_stil = None
    kopie.split = None

    ordner = arbeitsordner.pfad() / "texterkennung"
    ordner.mkdir(parents=True, exist_ok=True)
    kennung = uuid.uuid4().hex[:12]
    zwischen = ordner / f"seite_{kennung}.pdf"
    ziel = ordner / f"ocr_{kennung}.pdf"
    export_pdf([kopie], zwischen)
    try:
        with fitz.open(zwischen) as doc:
            seite = doc[0]
            entfernt = False
            if alte_textebene_ersetzen and seite.get_text("text").strip() \
                    and textebene_art(PageSource(zwischen, 0, "pdf")) == "unsichtbar":
                _unsichtbaren_text_entfernen(seite)
                entfernt = True
            woerter, drehung = seite_erkennen(seite, sprachen, ausfuehren)
            textebene_einbauen(seite, woerter, drehung)
            doc.save(ziel, deflate=True, garbage=1 if (entfernt or wp.schwaerzungen) else 0)
    finally:
        Path(zwischen).unlink(missing_ok=True)
    return PageSource(ziel, 0, "pdf")


# DE: Aufloesung fuer die Ausrichtungserkennung -- grob reicht, es geht nur
#     um die Leserichtung, nicht um den Text selbst.
# EN: Resolution for orientation detection -- coarse is enough, it's only
#     about the reading direction, not the text itself.
AUSRICHTUNG_DPI = 120.0
# DE: So viele erkannte Woerter braucht ein Vorschlag mindestens.
# EN: A suggestion needs at least this many recognized words.
AUSRICHTUNG_MIN_WOERTER = 4


def ausrichtung_vorschlag(wp: WorkingPage, sprachen: list[str] | None = None,
                          ausfuehren: Ausfuehrer | None = None) -> int | None:
    """
    DE: Schlaegt vor, um wie viel Grad (im Uhrzeigersinn: 0, 90, 180, 270)
        die ANGEZEIGTE Seite (mit ihrer jetzigen Drehung/Spiegelung)
        zusaetzlich gedreht werden muesste, damit ihr Text aufrecht steht --
        per Texterkennung der Bordmittel (siehe aufrecht_erkennen). Liefert
        None, wenn zu wenig Text erkannt wurde (Foto, leere Seite) oder
        keine Texterkennung verfuegbar ist. Dreht selbst NICHTS.
    EN: Suggests by how many degrees (clockwise: 0, 90, 180, 270) the
        DISPLAYED page (with its current rotation/mirroring) would have to
        be rotated additionally so its text stands upright -- via the
        system's text recognition (see aufrecht_erkennen). Returns None if
        too little text was recognized (photo, blank page) or no text
        recognition is available. Rotates NOTHING itself.
    """
    bild, _dpi = rotiertes_bild(wp.source, wp.rotation, wp.spiegel_h, wp.spiegel_v, dpi=AUSRICHTUNG_DPI)
    bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
    try:
        woerter, drehung = aufrecht_erkennen(bild.convert("RGB"), sprachen, ausfuehren)
    except ocr.OcrFehler:
        return None
    if len(woerter) < AUSRICHTUNG_MIN_WOERTER:
        return None
    return int(drehung) % 360
