"""
DE: Eine kleinere PDF-Datei erzeugen, indem jede Seite verlustbehaftet als
    JPEG statt verlustfrei kodiert wird, wahlweise zusaetzlich auf eine
    Hoechstaufloesung verkleinert. Sinnvoll fuer gescannte Dokumente, bei
    denen die verlustfreie PNG-Kodierung sonst sehr grosse Dateien ergibt.

    Nicht sinnvoll fuer echte Vektor-PDFs (Text/Vektorgrafik wird dabei zu
    Pixeln) -- alle Seiten werden hier bewusst gerastert, anders als bei
    combine.export_pdf, das Vektorinhalt wo moeglich erhaelt.

EN: Produce a smaller PDF file by encoding every page lossy as JPEG
    instead of losslessly, optionally also downsampled to a maximum
    resolution. Useful for scanned documents, where lossless PNG encoding
    otherwise results in very large files.

    Not useful for genuine vector PDFs (text/vector graphics get
    rasterized) -- all pages are deliberately rasterized here, unlike
    combine.export_pdf, which preserves vector content where possible.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Callable

import pymupdf as fitz  # PyMuPDF (neuer Modulname / new module name)
from PIL import Image

from ..info import pdf_metadaten, pdf_metadaten_ergaenzen
from .dokumenteigenschaften import eigenschaften_mit_metadaten
from .document import WorkingPage
from .lesezeichen import toc_erzeugen
from .combine import interne_links_wiederherstellen
from .rotate import _native_dpi_gescannter_seite, ist_rechter_winkel, normalisiert, rotiertes_bild
from .schwaerzung import schwaerzungen_anwenden
from .split import teile_bild

# DE: Filter, die ein Bild bereits in einem Format speichern, bei dem eine
#     JPEG-Neukodierung ueberwiegend keinen Sinn ergibt:
#     - JBIG2/CCITT: reiner Schwarzweiss-/Strichinhalt (Text,
#       Strichzeichnungen), verlustfrei und extrem kompakt. JPEG-
#       Neukodierung ist hier so gut wie immer ein Verlust auf ganzer
#       Linie: groesser UND schlechter (Kantenartefakte auf scharfen
#       Text-/Linienkanten), weil JPEG fuer Halbton-/Fotoinhalt gemacht ist.
#     - JPX (JPEG2000): bereits ein verlustbehafteter Foto-Codec, der bei
#       gleicher Qualitaet in aller Regel kompakter kodiert als JPEG --
#       eine Neukodierung als JPEG macht solche Seiten typischerweise
#       GROESSER statt kleiner (das genaue Symptom, das zu diesem Fix
#       gefuehrt hat: eine 912-seitige, ueberwiegend JPX-basierte Vorlage
#       wuchs beim "Verkleinern" von 139 MB auf 349 MB).
# EN: Filters that already store an image in a format where re-encoding as
#     JPEG mostly doesn't make sense:
#     - JBIG2/CCITT: pure black-and-white/line content (text, line art),
#       lossless and extremely compact. Re-encoding as JPEG here is
#       almost always a lose-lose: bigger AND worse (edge artifacts on
#       sharp text/line edges), since JPEG is built for continuous-tone/
#       photo content.
#     - JPX (JPEG2000): already a lossy photo codec that, at matched
#       quality, typically encodes more compactly than JPEG -- re-encoding
#       such pages as JPEG typically makes them BIGGER, not smaller (the
#       exact symptom that led to this fix: a 912-page source dominated
#       by JPX grew from 139 MB to 349 MB when "shrunk").
_BEREITS_EFFIZIENT_FILTER = {"JBIG2Decode", "CCITTFaxDecode", "JPXDecode"}


def _verkleinert(bild: Image.Image, dpi: float, max_dpi: float | None) -> tuple[Image.Image, float]:
    """DE: Bild auf max_dpi herunterskalieren, falls es darueber liegt.
    EN: Downscale an image to max_dpi if it exceeds it."""
    if not max_dpi or dpi <= max_dpi:
        return bild, dpi
    faktor = max_dpi / dpi
    neue_groesse = (max(1, round(bild.width * faktor)), max(1, round(bild.height * faktor)))
    return bild.resize(neue_groesse, Image.LANCZOS), max_dpi


def _bereits_effizient_komprimiert(page: fitz.Page) -> bool:
    """
    DE: Prueft, ob die Seite von einem einzigen, seitenfuellenden Bild
        dominiert wird, das bereits in einem Format vorliegt, bei dem eine
        JPEG-Neukodierung ueberwiegend keinen Sinn ergibt (JBIG2/CCITT fuer
        Schwarzweiss-/Strichinhalt, JPX/JPEG2000 fuer bereits effizient
        komprimierte Fotoseiten) -- solche Seiten sollen unveraendert
        durchgereicht werden statt sie zu JPEG umzukodieren.

    EN: Checks whether the page is dominated by a single page-filling
        image already stored in a format where re-encoding as JPEG mostly
        doesn't make sense (JBIG2/CCITT for black-and-white/line content,
        JPX/JPEG2000 for already efficiently compressed photo pages) --
        such pages should be passed through unchanged instead of being
        re-encoded as JPEG.
    """
    seitenflaeche = page.rect.width * page.rect.height
    if seitenflaeche <= 0:
        return False
    filter_je_xref = {b[0]: b[8] for b in page.get_images(full=True)}
    for eintrag in page.get_image_info(xrefs=True):
        bbox = eintrag["bbox"]
        breite_pt, hoehe_pt = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if breite_pt <= 0 or hoehe_pt <= 0:
            continue
        if (breite_pt * hoehe_pt) / seitenflaeche < 0.9:
            continue
        if filter_je_xref.get(eintrag["xref"]) in _BEREITS_EFFIZIENT_FILTER:
            return True
    return False


def ausgangsgroesse_falls_eindeutig(seiten: list[WorkingPage]) -> int | None:
    """
    DE: Liefert die Dateigroesse der Quelldatei in Bytes, aber NUR, wenn
        `seiten` eindeutig genau einer einzigen Quelldatei entspricht --
        alle ihre Seiten/Frames sind enthalten, keine anderen Dateien sind
        gemischt. Sonst None, weil sich in allen anderen Faellen (Auswahl
        nur eines Teils, mehrere Quelldateien) keine faire Vergleichsgroesse
        angeben liesse. Wird genutzt, um den Nutzer zu warnen, wenn eine
        "verkleinerte" Ausgabe tatsaechlich groesser als das Original ist --
        kann bei bereits effizient komprimierten Quellen (z. B. JPEG2000-
        Scans) durchaus passieren, JPEG ist nicht immer der effizientere
        Codec.

    EN: Return the source file's size in bytes, but ONLY if `seiten`
        unambiguously corresponds to exactly one single source file -- all
        of its pages/frames are included, no other files are mixed in.
        Otherwise None, since in every other case (only part of a file
        selected, several source files) there's no fair size to compare
        against. Used to warn the user when a "shrunk" export actually
        ends up larger than the original -- which can genuinely happen for
        already efficiently compressed sources (e.g. JPEG2000 scans), as
        JPEG isn't always the more efficient codec.
    """
    quelldateien = {wp.source.path for wp in seiten}
    if len(quelldateien) != 1:
        return None
    pfad = next(iter(quelldateien))
    if pfad.suffix.lower() == ".pdf":
        with fitz.open(pfad) as doc:
            gesamt_seiten = doc.page_count
    else:
        with Image.open(pfad) as im:
            gesamt_seiten = getattr(im, "n_frames", 1)
    if {wp.source.index for wp in seiten} != set(range(gesamt_seiten)):
        return None  # DE: nur ein Teil der Datei / EN: only part of the file
    return pfad.stat().st_size


def codec_analyse(seiten: list[WorkingPage]) -> tuple[int, int]:
    """
    DE: Zaehlt, wie viele der gegebenen Seiten bereits in einem Format
        vorliegen, bei dem eine JPEG-Neukodierung ueberwiegend keinen Sinn
        ergibt (siehe _bereits_effizient_komprimiert()) -- fuer einen
        proaktiven Hinweis im Werkzeug, BEVOR eine (bei vielen Seiten
        langwierige) Komprimierung tatsaechlich angestossen wird. Reine
        Metadaten-Abfrage ohne Rasterung, daher auch bei vielen hundert
        Seiten schnell genug fuer einen Aufruf direkt bei Auswahlaenderung.
        Liefert (Anzahl bereits effizient, Gesamtzahl).

    EN: Counts how many of the given pages are already stored in a format
        where JPEG re-encoding mostly doesn't make sense (see
        _bereits_effizient_komprimiert()) -- for a proactive hint in the
        tool, BEFORE a (for many pages, lengthy) compression is actually
        triggered. Pure metadata lookup without rasterizing, so fast
        enough even for several hundred pages to call directly on
        selection change. Returns (count already efficient, total count).
    """
    offene_pdfs: dict[Path, fitz.Document] = {}
    bereits_effizient = 0
    try:
        for wp in seiten:
            source = wp.source
            if source.kind != "pdf":
                continue
            grad = normalisiert(wp.rotation)
            unveraendert = (
                not wp.schwaerzungen and wp.split is None and not wp.spiegel_h and not wp.spiegel_v
                and ist_rechter_winkel(grad)
            )
            if not unveraendert:
                continue
            quelle = offene_pdfs.setdefault(source.path, fitz.open(source.path))
            if _bereits_effizient_komprimiert(quelle[source.index]):
                bereits_effizient += 1
    finally:
        for doc in offene_pdfs.values():
            doc.close()
    return bereits_effizient, len(seiten)


def export_pdf_komprimiert(seiten: list[WorkingPage], ziel: Path, jpeg_qualitaet: int = 75,
                           max_dpi: float | None = 200.0,
                           fortschritt: Callable[[int, int], None] | None = None,
                           dokument_metadaten: dict[str, str] | None = None,
                           eigenschaften=None) -> tuple[int, int]:
    """
    DE: Seiten wie combine.export_pdf zusammensetzen, dabei aber jede
        Seite als JPEG mit `jpeg_qualitaet` (1-95) kodieren und optional
        auf `max_dpi` verkleinern (None = nicht verkleinern). Ausnahme:
        unveraenderte PDF-Seiten, die bereits in einem Format vorliegen, bei
        dem JPEG-Neukodierung ueberwiegend keinen Sinn ergibt (JBIG2/CCITT
        fuer Schwarzweiss-/Strichinhalt, JPX/JPEG2000 fuer bereits
        effizient komprimierte Fotoseiten), werden unveraendert
        durchgereicht -- JPEG waere hier so gut wie immer groesser (und bei
        JBIG2/CCITT zusaetzlich schlechter), siehe
        _bereits_effizient_komprimiert(). `dokument_metadaten`
        (optional, siehe core/metadaten.py's pdf_felder()) ergaenzt Titel/
        Autor/Thema/Stichwoerter; Lesezeichen (siehe WorkingPage.
        lesezeichen_titel) werden wie bei combine.export_pdf uebernommen.
        Liefert (Anzahl_Ausgabeseiten, Dateigroesse_in_Bytes).

    EN: Assemble pages like combine.export_pdf, but encode every page as
        JPEG at `jpeg_qualitaet` (1-95) and optionally downscale to
        `max_dpi` (None = no downscaling). Exception: unmodified PDF pages
        already stored in a format where JPEG re-encoding mostly doesn't
        make sense (JBIG2/CCITT for black-and-white/line content, JPX/
        JPEG2000 for already efficiently compressed photo pages) are
        passed through unchanged -- JPEG would almost always be bigger
        (and, for JBIG2/CCITT, also worse) there, see
        _bereits_effizient_komprimiert(). `dokument_metadaten`
        (optional, see core/metadaten.py's pdf_felder()) adds title/author/
        subject/keywords; bookmarks (see WorkingPage.lesezeichen_titel) are
        carried over the same way as in combine.export_pdf. Returns
        (output_page_count, file_size_in_bytes).
    """
    if not seiten:
        raise ValueError("Keine Seiten zum Exportieren.")

    ausgabe = fitz.open()
    anzahl_seiten = 0
    offene_pdfs: dict[Path, fitz.Document] = {}
    toc_rohdaten: list[tuple[int, str, int]] = []
    beschriftungs_eintraege: list[dict] = []
    vektor_zuordnung: dict[tuple[Path, int], int] = {}
    try:
        for i, wp in enumerate(seiten, start=1):
            source = wp.source
            grad = normalisiert(wp.rotation)
            erste_ausgabeseite = ausgabe.page_count
            unveraendert_pdf_seite = (
                not wp.schwaerzungen and wp.split is None and not wp.spiegel_h and not wp.spiegel_v
                and source.kind == "pdf" and ist_rechter_winkel(grad)
            )
            if unveraendert_pdf_seite:
                quelle = offene_pdfs.setdefault(source.path, fitz.open(source.path))
                # DE: Auch reine Vektor-/Textseiten (ohne seitenfuellendes
                #     Scanbild) unveraendert durchreichen -- als JPEG
                #     gerastert ging ihr Text verloren und die Datei wurde
                #     bis zu 100-mal GROESSER statt kleiner.
                # EN: Also pass pure vector/text pages (without a
                #     page-filling scan image) through unchanged --
                #     rasterized as JPEG their text was lost and the file
                #     got up to 100 times BIGGER instead of smaller.
                if (_bereits_effizient_komprimiert(quelle[source.index])
                        or _native_dpi_gescannter_seite(quelle[source.index]) is None):
                    neue_seite_nr = ausgabe.page_count
                    ausgabe.insert_pdf(quelle, from_page=source.index, to_page=source.index)
                    vektor_zuordnung.setdefault((source.path, source.index), neue_seite_nr)
                    if abs(grad) > 1e-6:
                        # DE: Siehe ausfuehrlicher Kommentar in
                        #     core/combine.py's export_pdf an derselben
                        #     Stelle -- `insert_pdf` uebernimmt eine
                        #     ggf. bereits vorhandene native Rotation der
                        #     Quellseite, deshalb hier ADDIEREN statt
                        #     `grad` absolut zu setzen.
                        # EN: See the detailed comment in
                        #     core/combine.py's export_pdf at the same
                        #     spot -- `insert_pdf` also carries over any
                        #     native rotation the source page may already
                        #     have, so ADD here instead of setting `grad`
                        #     as an absolute value.
                        neue_seite = ausgabe[neue_seite_nr]
                        neue_seite.set_rotation(round(neue_seite.rotation + grad) % 360)
                    anzahl_seiten += 1
                    if wp.lesezeichen_titel:
                        toc_rohdaten.append((wp.lesezeichen_ebene, wp.lesezeichen_titel, erste_ausgabeseite + 1))
                    for _ebene, _titel in wp.weitere_lesezeichen:
                        toc_rohdaten.append((_ebene, _titel, erste_ausgabeseite + 1))
                    if wp.beschriftung_stil is not None:
                        beschriftungs_eintraege.append({
                            "startpage": erste_ausgabeseite, "prefix": wp.beschriftung_praefix,
                            "style": wp.beschriftung_stil, "firstpagenum": wp.beschriftung_start,
                        })
                    if fortschritt is not None:
                        fortschritt(i, len(seiten))
                    continue

            # DE: Schwaerzung VOR dem Zerschneiden auf das Gesamtbild
            #     anwenden -- die Rechtecke sind als Anteile der GANZEN
            #     Seite definiert, nicht je Teilstueck.
            # EN: Apply redaction to the WHOLE image before splitting --
            #     the rectangles are defined as fractions of the ENTIRE
            #     page, not per split part.
            bild, dpi = rotiertes_bild(source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
            bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
            teile = teile_bild(bild, wp.split) if wp.split is not None else [bild]

            for teil in teile:
                teil, effektive_dpi = _verkleinert(teil, dpi, max_dpi)
                breite_pt = teil.width / effektive_dpi * 72.0
                hoehe_pt = teil.height / effektive_dpi * 72.0
                seite = ausgabe.new_page(width=breite_pt, height=hoehe_pt)
                puffer = io.BytesIO()
                teil.convert("RGB").save(puffer, format="JPEG", quality=jpeg_qualitaet)
                seite.insert_image(seite.rect, stream=puffer.getvalue())
                anzahl_seiten += 1

            if wp.lesezeichen_titel:
                toc_rohdaten.append((wp.lesezeichen_ebene, wp.lesezeichen_titel, erste_ausgabeseite + 1))
            for _ebene, _titel in wp.weitere_lesezeichen:
                toc_rohdaten.append((_ebene, _titel, erste_ausgabeseite + 1))

            if wp.beschriftung_stil is not None:
                beschriftungs_eintraege.append({
                    "startpage": erste_ausgabeseite, "prefix": wp.beschriftung_praefix,
                    "style": wp.beschriftung_stil, "firstpagenum": wp.beschriftung_start,
                })

            if fortschritt is not None:
                fortschritt(i, len(seiten))

        # DE: garbage=4 entfernt nicht mehr benutzte Objekte, deflate
        #     komprimiert die PDF-eigenen Datenstroeme zusaetzlich.
        # EN: garbage=4 drops unused objects, deflate additionally
        #     compresses the PDF's own data streams.
        interne_links_wiederherstellen(ausgabe, vektor_zuordnung, offene_pdfs)
        if toc_rohdaten:
            ausgabe.set_toc(toc_erzeugen(toc_rohdaten))
        if beschriftungs_eintraege:
            ausgabe.set_page_labels(beschriftungs_eintraege)
        ausgabe.set_metadata(pdf_metadaten(dokument_metadaten))
        ausgabe.save(ziel, garbage=4, deflate=True, use_objstms=1)
    finally:
        ausgabe.close()
        for doc in offene_pdfs.values():
            doc.close()
    if eigenschaften is not None:
        # DE: Dokumenteigenschaften (Ansicht, Sprache, XMP, ...) anwenden.
        # EN: Apply document properties (view, language, XMP, ...).
        from ..info import pdf_metadaten_eintrag
        from .dokumenteigenschaften import anwenden
        anwenden(ziel, eigenschaften_mit_metadaten(eigenschaften, dokument_metadaten), pdf_metadaten_eintrag())

    return anzahl_seiten, ziel.stat().st_size


def strukturell_komprimieren(quelle: Path, ziel: Path) -> tuple[int, int]:
    """
    DE: Eine bestehende PDF-Datei verlustfrei verkleinern -- entfernt nicht
        mehr benutzte bzw. doppelte Objekte und komprimiert unkomprimierte
        Datenstroeme, ohne Bilder neu zu kodieren oder irgendetwas an der
        Darstellung zu aendern. Eigenstaendige Funktion (kein automatischer
        Teil des normalen Exports), da sie separat angestossen werden soll.
        Liefert (Groesse_vorher, Groesse_nachher) in Bytes. `quelle` und
        `ziel` duerfen identisch sein (In-Place-Ueberschreiben, z. B. beim
        Stapel-Betrieb mit "Dateinamen behalten") -- PyMuPDF verweigert ein
        direktes Speichern auf den noch geoeffneten Ursprungspfad
        ("save to original must be incremental"), unvereinbar mit der hier
        gewuenschten Garbage-Collection/Deflate-Komprimierung. Es wird
        deshalb zunaechst in eine temporaere Datei im selben Ordner
        geschrieben und diese danach an die Stelle von `ziel` verschoben.

    EN: Losslessly shrink an existing PDF file -- removes unused resp.
        duplicate objects and compresses uncompressed data streams,
        without re-encoding any images or changing anything about how it
        looks. Standalone function (not an automatic part of normal
        export), since it's meant to be triggered separately. Returns
        (size_before, size_after) in bytes. `quelle` and `ziel` may be
        identical (in-place overwrite, e.g. in batch mode with "keep
        filename") -- PyMuPDF refuses to save directly onto the still-open
        source path ("save to original must be incremental"), incompatible
        with the garbage-collection/deflate compression wanted here. So it
        first writes to a temporary file in the same folder and then moves
        that into place at `ziel`.
    """
    groesse_vorher = quelle.stat().st_size
    in_place = quelle == ziel
    schreibziel = ziel.with_name(f".{ziel.name}.tmp") if in_place else ziel
    with fitz.open(quelle) as pdf:
        pdf.set_metadata(pdf_metadaten_ergaenzen(pdf.metadata))
        # DE: use_objstms=1 haelt die kompakte Objekt-Stream-Struktur bei --
        #     ohne dieses Flag schreibt PyMuPDF bei vielseitigen PDFs die
        #     Objekte in einem weniger kompakten Format neu, was die
        #     Garbage-Collection/Deflate-Ersparnis leicht ueberkompensieren
        #     und die Datei am Ende sogar VERGROESSERN kann.
        # EN: use_objstms=1 preserves the compact object-stream structure --
        #     without this flag, PyMuPDF rewrites objects in a less compact
        #     format for many-page PDFs, which can slightly outweigh the
        #     garbage-collection/deflate savings and end up making the file
        #     LARGER instead of smaller.
        pdf.save(schreibziel, garbage=4, deflate=True, use_objstms=1)
    if in_place:
        os.replace(schreibziel, ziel)
    return groesse_vorher, ziel.stat().st_size
