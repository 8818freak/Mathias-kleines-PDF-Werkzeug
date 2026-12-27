"""
DE: "Textschicht uebertragen": den unsichtbaren Text eines OCR-Ergebnisses
    (z. B. von ABBYY FineReader) auf die UNVERAENDERTEN Seiten des
    Original-Scans legen.

    Hintergrund: OCR-Programme schreiben beim Speichern meist jedes
    Seitenbild neu (oft groesser, manchmal schlechter). Hier bleiben die
    Seitenbilder des Originals Byte fuer Byte erhalten; uebernommen werden
    nur die Textobjekte der OCR-Seite:
      - aus dem Inhaltsstrom der OCR-Seite nur BT … ET (Textobjekte) sowie
        q/Q/cm (Grafikzustand/Koordinaten) behalten, alles andere (Bilder,
        Pfade) faellt weg;
      - Darstellungsart "3 Tr" (unsichtbar) wird erzwungen, andere Tr-Werte
        entfernt;
      - das Ergebnis als Form-XObject ueber die Originalseite gelegt
        (MediaBox der OCR-Seite -> MediaBox der Originalseite);
      - die Schriftprogramme (FontFile/FontFile2/FontFile3) der neu
        hinzugekommenen Schriften werden entfernt -- unsichtbarer Text
        braucht keine Glyphenformen, die Zeichenzuordnung (ToUnicode) bleibt.
    Seiten, deren Drehung (/Rotate) oder Hoch-/Querlage zwischen Original
    und OCR-Datei verschieden ist, werden uebersprungen und gemeldet. Hat
    das Original schon Text, wird die Datei nicht angefasst (kein doppelter
    Text) -- oder auf Wunsch werden nur die Seiten ohne eigenen Text belegt.

    Abgeleitet von der erprobten Funktion textschicht_uebertragen() der
    OCR-Pipeline (27.12.2026).

EN: "Transfer text layer": put the invisible text of an OCR result (e.g.
    from ABBYY FineReader) onto the UNCHANGED pages of the original scan.

    Background: OCR programs usually rewrite every page image on saving
    (often larger, sometimes worse). Here the original's page images stay
    byte for byte; only the text objects of the OCR page are taken over:
      - from the OCR page's content stream keep only BT … ET (text objects)
        plus q/Q/cm (graphics state/coordinates), everything else (images,
        paths) is dropped;
      - rendering mode "3 Tr" (invisible) is forced, other Tr values removed;
      - the result is laid over the original page as a form XObject (OCR
        page MediaBox -> original page MediaBox);
      - the font programs (FontFile/FontFile2/FontFile3) of the newly added
        fonts are removed -- invisible text needs no glyph shapes, the
        character mapping (ToUnicode) stays.
    Pages whose rotation (/Rotate) or portrait/landscape orientation differs
    between original and OCR file are skipped and reported. If the original
    already has text, the file is left alone (no duplicate text) -- or, on
    request, only the pages without own text are filled.

    Derived from the proven function textschicht_uebertragen() of the OCR
    pipeline (27.12.2026).
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable

import pikepdf
import pymupdf as fitz
from pikepdf import Array, Dictionary, Name, Page, Pdf, Rectangle

from .stapel import (
    FEHLER, OK, UEBERSPRUNGEN, Ausgabe, Ergebnis, Grund, LaufAbgebrochen,
)


def seitenliste(nummern: list[int], hoechstens: int = 12) -> str:
    """DE: [1,2,3,7] -> "1–3, 7" (gekuerzt mit "…"). EN: compact page list."""
    teile: list[str] = []
    i = 0
    while i < len(nummern):
        j = i
        while j + 1 < len(nummern) and nummern[j + 1] == nummern[j] + 1:
            j += 1
        teile.append(str(nummern[i]) if i == j else f"{nummern[i]}–{nummern[j]}")
        i = j + 1
    if len(teile) > hoechstens:
        teile = teile[:hoechstens] + ["…"]
    return ", ".join(teile)


def textoperatoren(seite) -> list:
    """
    DE: Aus dem Inhaltsstrom einer Seite nur die Textobjekte (BT … ET) und
        q/Q/cm behalten; direkt nach jedem BT "3 Tr" einfuegen, vorhandene
        Tr-Operatoren innerhalb der Textobjekte weglassen.
    EN: Keep only the text objects (BT … ET) and q/Q/cm from a page's
        content stream; insert "3 Tr" right after each BT, drop existing Tr
        operators inside text objects.
    """
    behalten = []
    im_text = False
    for operanden, op in pikepdf.parse_content_stream(seite):
        o = str(op)
        if o == "BT":
            im_text = True
            behalten.append((operanden, op))
            behalten.append(([3], pikepdf.Operator("Tr")))
        elif o == "ET":
            im_text = False
            behalten.append((operanden, op))
        elif im_text:
            if o != "Tr":
                behalten.append((operanden, op))
        elif o in ("q", "Q", "cm"):
            behalten.append((operanden, op))
    return behalten


def _hochformat(box) -> bool:
    return (float(box[3]) - float(box[1])) >= (float(box[2]) - float(box[0]))


def seiten_mit_text(pfad: Path) -> list[int]:
    """DE: 1-basierte Nummern der Seiten, die schon Text enthalten.
    EN: 1-based numbers of the pages that already contain text."""
    with fitz.open(pfad) as d:
        return [i + 1 for i, s in enumerate(d) if s.get_text("text").strip()]


def _schriftbeschreibungen(pdf: Pdf) -> set:
    return {o.objgen for o in pdf.objects
            if isinstance(o, Dictionary) and o.get("/Type") == "/FontDescriptor"}


def uebertragen_in_datei(original: Path, ocr: Path, ziel: Path, auslassen: set[int] | None = None,
                         abbrechen: Callable[[], bool] | None = None,
                         fortschritt: Callable[[int, int], None] | None = None) -> tuple[list[int], list[int]]:
    """
    DE: Kern der Uebertragung: schreibt das Original mit Textschicht nach
        `ziel`. `auslassen`: 1-basierte Seitennummern, die nicht belegt
        werden. Liefert (belegte Seiten, uebersprungene gedrehte Seiten).
        Loest ValueError bei verschiedener Seitenzahl aus.
    EN: Core of the transfer: writes the original with text layer to
        `ziel`. `auslassen`: 1-based page numbers not to fill. Returns
        (filled pages, skipped rotated pages). Raises ValueError if the page
        counts differ.
    """
    auslassen = auslassen or set()
    with Pdf.open(original) as orig, Pdf.open(ocr) as ab:
        if len(orig.pages) != len(ab.pages):
            raise ValueError(f"seitenzahl:{len(orig.pages)}:{len(ab.pages)}")
        vorher = _schriftbeschreibungen(orig)
        belegt: list[int] = []
        gedreht: list[int] = []
        n = len(orig.pages)
        for i, (po, pa) in enumerate(zip(orig.pages, ab.pages), start=1):
            if abbrechen is not None and abbrechen():
                raise LaufAbgebrochen()
            if fortschritt is not None:
                fortschritt(i - 1, n)
            if i in auslassen:
                continue
            mo, ma = po.mediabox, pa.mediabox
            if int(po.obj.get("/Rotate", 0)) % 360 != int(pa.obj.get("/Rotate", 0)) % 360 \
                    or _hochformat(mo) != _hochformat(ma):
                gedreht.append(i)
                continue
            ops = textoperatoren(pa)
            if not any(str(op) == "BT" for _, op in ops):
                continue
            res = Dictionary()
            if "/Resources" in pa.obj and "/Font" in pa.obj.Resources:
                res.Font = orig.copy_foreign(pa.obj.Resources.Font)
            form = pikepdf.Stream(orig, pikepdf.unparse_content_stream(ops))
            form.Type = Name.XObject
            form.Subtype = Name.Form
            form.BBox = Array([float(x) for x in ma])
            form.Resources = res
            Page(po).add_overlay(form, Rectangle(*[float(x) for x in mo]))
            belegt.append(i)
        neu = _schriftbeschreibungen(orig) - vorher
        for o in orig.objects:
            if isinstance(o, Dictionary) and o.objgen in neu:
                for k in ("/FontFile", "/FontFile2", "/FontFile3"):
                    if k in o:
                        del o[k]
        # DE: stream_decode_level none: vorhandene Stroeme (Seitenbilder)
        #     bleiben Byte fuer Byte, nur neue unkomprimierte werden gepackt.
        # EN: stream_decode_level none: existing streams (page images) stay
        #     byte for byte, only new uncompressed ones get compressed.
        orig.save(ziel, compress_streams=True, stream_decode_level=pikepdf.StreamDecodeLevel.none,
                  object_stream_mode=pikepdf.ObjectStreamMode.generate)
        if fortschritt is not None:
            fortschritt(n, n)
    return belegt, gedreht


def textschicht_uebertragen(original: Path, ocr: Path | None, ausgabe: Ausgabe,
                            vorhandene_seiten_auslassen: bool = False,
                            abbrechen: Callable[[], bool] | None = None,
                            fortschritt: Callable[[int, int], None] | None = None) -> Ergebnis:
    """
    DE: Eine Datei bearbeiten und je nach `ausgabe` ablegen. `ocr` None =
        kein Partner gefunden. Hat das Original schon Text: ohne
        `vorhandene_seiten_auslassen` wird die Datei uebersprungen, mit
        werden nur die Seiten ohne eigenen Text belegt. Fehler werden als
        Ergebnis gemeldet (ausser LaufAbgebrochen).
    EN: Process one file and place it according to `ausgabe`. `ocr` None =
        no partner found. If the original already has text: without
        `vorhandene_seiten_auslassen` the file is skipped, with it only the
        pages without own text are filled. Errors are reported as a result
        (except LaufAbgebrochen).
    """
    original = Path(original)
    erg = Ergebnis(datei=original, status=UEBERSPRUNGEN, vorher=original.stat().st_size)
    if ocr is None:
        erg.gruende.append(Grund("kein_partner"))
        return erg
    try:
        with fitz.open(original) as d:
            if d.needs_pass:
                erg.gruende.append(Grund("verschluesselt"))
                return erg
            seitenzahl = d.page_count
            mit_text = [i + 1 for i, s in enumerate(d) if s.get_text("text").strip()]
        with fitz.open(ocr) as d:
            if d.needs_pass:
                erg.gruende.append(Grund("verschluesselt"))
                return erg
            if d.page_count != seitenzahl:
                erg.gruende.append(Grund("seitenzahl", {"a": seitenzahl, "b": d.page_count}))
                return erg
            if not any(s.get_text("text").strip() for s in d):
                erg.gruende.append(Grund("kein_ocr_text"))
                return erg
    except Exception as exc:  # noqa: BLE001
        erg.status = FEHLER
        erg.gruende.append(Grund("nicht_lesbar", {"fehler": str(exc)[:200]}))
        return erg

    if mit_text and not vorhandene_seiten_auslassen:
        erg.gruende.append(Grund("text_vorhanden", {"seiten": seitenliste(mit_text)}))
        return erg

    with tempfile.TemporaryDirectory(prefix="pdfwerkzeug_") as ordner:
        tmp = Path(ordner) / "ergebnis.pdf"
        try:
            belegt, gedreht = uebertragen_in_datei(original, ocr, tmp, set(mit_text), abbrechen, fortschritt)
        except LaufAbgebrochen:
            raise
        except Exception as exc:  # noqa: BLE001
            erg.status = FEHLER
            erg.gruende.append(Grund("fehler", {"fehler": str(exc)[:200]}))
            return erg
        if gedreht:
            erg.gruende.append(Grund("text_gedreht", {"seiten": seitenliste(gedreht)}))
        if mit_text:
            erg.gruende.append(Grund("text_vorhanden_seiten", {"seiten": seitenliste(mit_text)}))
        if not belegt:
            erg.gruende.insert(0, Grund("nichts_uebertragen"))
            return erg
        # DE: Nachpruefung: gleiche Seitenzahl, belegte Seiten haben Text.
        # EN: verification: same page count, filled pages have text.
        try:
            with fitz.open(tmp) as d:
                if d.page_count != seitenzahl:
                    raise ValueError("Seitenzahl")
                if not any(d[i - 1].get_text("text").strip() for i in belegt):
                    raise ValueError("Text")
        except Exception as exc:  # noqa: BLE001
            erg.status = FEHLER
            erg.gruende.insert(0, Grund("pruefung", {"was": str(exc)[:80]}))
            return erg
        erg.ausgabe = ausgabe.ablegen(original, tmp)
        erg.nachher = tmp.stat().st_size
    erg.status = OK
    erg.gruende.insert(0, Grund("text_ok", {"seiten": len(belegt)}))
    return erg
