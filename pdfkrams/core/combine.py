"""
DE: Baut aus einer Liste von WorkingPage-Objekten (PDF-Seiten und/oder
    Bildern, beliebig gemischt, jede mit eigener Drehung/Spiegelung/
    Teilung) eine einzelne PDF-Datei zusammen. Jede Seite bekommt ihre
    physisch korrekte Groesse (siehe document.seitengroesse_pt).

    Fuer PDF-Seiten ohne Spiegelung, die um 0/90/180/270 Grad gedreht sind,
    wird die Drehung verlustfrei ueber den PDF-eigenen /Rotate-Eintrag
    gesetzt -- der Vektorinhalt bleibt Vektor, es wird nichts gerastert.
    In allen anderen Faellen (freier Winkel, Spiegelung oder Teilung) wird
    die Seite gerastert, transformiert und als Bild eingesetzt.

EN: Assembles a single PDF file from a list of WorkingPage objects (PDF
    pages and/or images, freely mixed, each with its own rotation/mirror/
    split). Each page gets its physically correct size (see
    document.seitengroesse_pt).

    For PDF pages without mirroring that are rotated by 0/90/180/270
    degrees, the rotation is applied losslessly via the PDF's own /Rotate
    entry -- vector content stays vector, nothing gets rasterized. In all
    other cases (free angle, mirroring, or splitting) the page is
    rasterized, transformed, and inserted as an image.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

import pymupdf as fitz  # PyMuPDF (neuer Modulname / new module name)
from PIL import Image

from ..info import pdf_metadaten, pdf_metadaten_eintrag
from .dokumenteigenschaften import anwenden, eigenschaften_mit_metadaten
from .document import WorkingPage, _exif_ausrichtung, bild_als_rgb, seitengroesse_pt
from .lesezeichen import toc_erzeugen
from .pdf_tags import als_artefakt_markieren, quellen_sichern, struktur_uebertragen
from .rotate import ist_rechter_winkel, normalisiert, rotiertes_bild
from .schwaerzung import pdf_seite_schwaerzen, schwaerzungen_anwenden
from .split import teile_bild
from .stempel import link_setzen, stempel_zeichnen


def _bild_einfuegen(ausgabe: fitz.Document, bild: Image.Image, dpi: float) -> None:
    """DE: Ein PIL-Bild als neue, passend grosse Seite anhaengen.
    EN: Append a PIL image as a new, appropriately sized page."""
    breite_pt = bild.width / dpi * 72.0
    hoehe_pt = bild.height / dpi * 72.0
    seite = ausgabe.new_page(width=breite_pt, height=hoehe_pt)
    puffer = io.BytesIO()
    bild.save(puffer, format="PNG")
    seite.insert_image(seite.rect, stream=puffer.getvalue())


def _ohne_exif_drehung(im: Image.Image) -> bool:
    return _exif_ausrichtung(im) == 1


def interne_links_wiederherstellen(ausgabe: fitz.Document,
                                   zuordnung: dict[tuple[Path, int], int],
                                   offene_pdfs: dict[Path, fitz.Document]) -> None:
    """
    DE: insert_pdf() wird seitenweise aufgerufen und uebernimmt dabei nur
        Links, deren Ziel im selben Aufruf mit eingefuegt wird -- interne
        Sprunglinks (Inhaltsverzeichnis -> Kapitel) gingen beim Speichern
        deshalb verloren. `zuordnung` bildet (Quelldatei, Quellseite) auf
        die Ausgabeseite ab (nur unveraendert uebernommene Vektorseiten);
        jeder Sprunglink, dessen Ziel ebenfalls in der Ausgabe steht, wird
        mit der neuen Zielseite wieder gesetzt.
    EN: insert_pdf() is called page by page and only carries over links
        whose target is inserted in the same call -- internal jump links
        (table of contents -> chapter) were therefore lost on saving.
        `zuordnung` maps (source file, source page) to the output page
        (only vector pages taken over unchanged); every jump link whose
        target is also in the output is set again with the new target page.
    """
    for (pfad, quellseite), ausgabeseite in zuordnung.items():
        quelle = offene_pdfs.get(pfad)
        if quelle is None:
            continue
        ziel_seite = ausgabe[ausgabeseite]
        vorhandene = {tuple(round(v, 1) for v in l["from"]) for l in ziel_seite.get_links()}
        for link in quelle[quellseite].get_links():
            if link.get("kind") not in (fitz.LINK_GOTO, fitz.LINK_NAMED):
                continue
            neues_ziel = zuordnung.get((pfad, link.get("page", -1)))
            if neues_ziel is None:
                continue
            if tuple(round(v, 1) for v in link["from"]) in vorhandene:
                continue
            ziel_seite.insert_link({
                "kind": fitz.LINK_GOTO, "from": link["from"], "page": neues_ziel,
                "to": link.get("to", fitz.Point(0, 0)), "zoom": link.get("zoom", 0),
            })


def export_pdf(seiten: list[WorkingPage], ziel: Path,
               fortschritt: Callable[[int, int], None] | None = None,
               dokument_metadaten: dict[str, str] | None = None,
               eigenschaften=None) -> str:
    """
    DE: Seiten in der gegebenen Reihenfolge (mit ihren jeweiligen
        Drehungen/Spiegelungen/Teilungen) zu einer PDF-Datei zusammenfuegen
        und unter `ziel` speichern. Eine geteilte Seite wird zu mehreren
        Ausgabeseiten. `fortschritt`, falls angegeben, wird nach jeder
        verarbeiteten Quellseite mit (erledigt, gesamt) aufgerufen -- fuer
        eine Fortschrittsanzeige in der GUI. `dokument_metadaten` (optional,
        siehe core/metadaten.py's pdf_felder()) ergaenzt Titel/Autor/Thema/
        Stichwoerter aus dem Werkzeug "Metadaten bearbeiten". Seiten mit
        gesetztem `lesezeichen_titel` (siehe Lesezeichen-Werkzeug) landen
        automatisch als Gliederung/Inhaltsverzeichnis in der Ausgabedatei.

    EN: Combine pages in the given order (with their respective
        rotations/mirrors/splits) into a single PDF file and save it to
        `ziel`. A split page becomes multiple output pages. `fortschritt`,
        if given, is called with (done, total) after each processed source
        page -- for a progress display in the GUI. `dokument_metadaten`
        (optional, see core/metadaten.py's pdf_felder()) adds title/author/
        subject/keywords from the "Edit metadata" tool. Pages with a
        `lesezeichen_titel` set (see the bookmarks tool) automatically end
        up as an outline/table of contents in the output file.

    DE: Rueckgabe: Hinweistext zur Barrierefreiheits-Struktur (siehe
        core/pdf_tags.py) oder "" -- frueher None.
    EN: Returns: notice about the accessibility structure (see
        core/pdf_tags.py) or "" -- formerly None.
    """
    if not seiten:
        raise ValueError("Keine Seiten zum Exportieren.")

    ausgabe = fitz.open()
    # DE: Bereits geoeffnete PDF-Quellen zwischenspeichern, damit eine Datei
    #     mit vielen Seiten nicht mehrfach geoeffnet werden muss.
    # EN: Cache already-opened PDF sources so a file with many pages isn't
    #     reopened redundantly.
    offene_pdfs: dict[Path, fitz.Document] = {}
    toc_rohdaten: list[tuple[int, str, int]] = []
    beschriftungs_eintraege: list[dict] = []
    vektor_zuordnung: dict[tuple[Path, int], int] = {}
    # DE: uid der Arbeitsseite -> erste Ausgabeseite (Ziel neuer Links) und
    #     vorgemerkte Aufdrucke/Links (erst nach der Schleife, weil dann die
    #     Gesamtseitenzahl und alle Zielseiten feststehen).
    # EN: uid of the working page -> first output page (target of new
    #     links) and queued imprints/links (only after the loop, since the
    #     total page count and all target pages are known by then).
    uid_zu_seite: dict[int, int] = {}
    vorgemerkt: list[tuple[int, int, WorkingPage]] = []
    try:
        for nummer, wp in enumerate(seiten, start=1):
            source = wp.source
            grad = normalisiert(wp.rotation)
            erste_ausgabeseite = ausgabe.page_count

            if wp.split is not None:
                # DE: Teilung wirkt auf das bereits gedrehte/gespiegelte
                #     Bild -- dafuer wird immer gerastert.
                # EN: Splitting acts on the already rotated/mirrored image
                #     -- this always requires rasterizing.
                # DE: Schwaerzung VOR dem Zerschneiden auf das Gesamtbild
                #     anwenden -- die Rechtecke sind als Anteile der
                #     GANZEN Seite definiert, nicht je Teilstueck.
                # EN: Apply redaction to the WHOLE image before splitting
                #     -- the rectangles are defined as fractions of the
                #     ENTIRE page, not per split part.
                bild, dpi = rotiertes_bild(source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
                bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
                for teilbild in teile_bild(bild, wp.split):
                    _bild_einfuegen(ausgabe, teilbild, dpi)

            elif (source.kind == "pdf"
                  and not wp.spiegel_h and not wp.spiegel_v and ist_rechter_winkel(grad)):
                # DE: Als Vektorseite uebernehmen. Schwaerzungen werden hier
                #     seit 1.15 als ECHTE PDF-Schwaerzung angewendet (Text/
                #     Bildpixel darunter geloescht, siehe core/schwaerzung.py
                #     pdf_seite_schwaerzen) -- der Rest der Seite bleibt
                #     Vektor/Text. Laesst sich etwas nicht sicher entfernen,
                #     wird die Seite unten doch gerastert.
                # EN: Take over as a vector page. Since 1.15, redactions are
                #     applied here as TRUE PDF redaction (text/image pixels
                #     underneath deleted, see core/schwaerzung.py
                #     pdf_seite_schwaerzen) -- the rest of the page stays
                #     vector/text. If something can't be removed safely, the
                #     page gets rasterized below after all.
                quelle = offene_pdfs.setdefault(source.path, fitz.open(source.path))
                neue_seite_nr = ausgabe.page_count
                ausgabe.insert_pdf(quelle, from_page=source.index, to_page=source.index)
                if abs(grad) > 1e-6:
                    # DE: `insert_pdf` uebernimmt auch eine ggf. bereits
                    #     vorhandene native Rotation der Quellseite (z. B.
                    #     von der Scan-Software gesetzt) -- deshalb hier
                    #     ADDIEREN statt `grad` als absoluten Wert zu
                    #     setzen. Sonst wuerde eine vorhandene native
                    #     Rotation stillschweigend verworfen: Vorschau und
                    #     Bearbeitungswerkzeuge zeigen/verarbeiten immer
                    #     native Rotation + wp.rotation zusammen (siehe
                    #     core/rotate.py's rotiertes_bild), die gespeicherte
                    #     Datei enthielte sonst nur `grad` allein -- die
                    #     Seite erschiene nach dem Speichern (teilweise)
                    #     zurueckgedreht.
                    # EN: `insert_pdf` also carries over any native
                    #     rotation the source page may already have (e.g.
                    #     set by the scanning software) -- so ADD here
                    #     instead of setting `grad` as an absolute value.
                    #     Otherwise an existing native rotation would be
                    #     silently discarded: the preview and editing tools
                    #     always show/process native rotation + wp.rotation
                    #     combined (see core/rotate.py's rotiertes_bild),
                    #     but the saved file would then only contain `grad`
                    #     alone -- the page would appear (partially)
                    #     rotated back after saving.
                    neue_seite = ausgabe[neue_seite_nr]
                    neue_seite.set_rotation(round(neue_seite.rotation + grad) % 360)
                if wp.schwaerzungen and not pdf_seite_schwaerzen(ausgabe[neue_seite_nr], wp.schwaerzungen):
                    # DE: Nicht sicher schwaerzbar (z. B. Vektorgrafik nur
                    #     teilweise verdeckt) -- Seite verwerfen und wie
                    #     bisher gerastert mit eingebrannten Rechtecken
                    #     einfuegen.
                    # EN: Not safely redactable (e.g. vector graphics only
                    #     partly covered) -- discard the page and insert it
                    #     rasterized with burned-in rectangles as before.
                    ausgabe.delete_page(neue_seite_nr)
                    bild, dpi = rotiertes_bild(source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
                    bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
                    _bild_einfuegen(ausgabe, bild, dpi)
                elif not wp.schwaerzungen:
                    vektor_zuordnung.setdefault((source.path, source.index), neue_seite_nr)

            elif not wp.schwaerzungen and wp.unveraendert and source.kind == "image":
                # DE: Unveraendertes Bild -- einfache Platzierung ohne Umweg
                #     ueber Rasterung/Neucodierung.
                # EN: Unmodified image -- simple placement without a detour
                #     through rasterizing/re-encoding.
                breite_pt, hoehe_pt = seitengroesse_pt(source)
                seite = ausgabe.new_page(width=breite_pt, height=hoehe_pt)
                with Image.open(source.path) as im:
                    im.seek(source.index)
                    if im.format == "JPEG" and im.mode in ("RGB", "L") and _ohne_exif_drehung(im):
                        # DE: Unveraendertes JPEG direkt einbetten statt als PNG
                        #     neu zu kodieren (Datei war sonst doppelt so gross).
                        # EN: Embed an unmodified JPEG directly instead of
                        #     re-encoding as PNG (file was twice as big otherwise).
                        seite.insert_image(seite.rect, filename=str(source.path))
                    else:
                        rgb = bild_als_rgb(im)
                        puffer = io.BytesIO()
                        rgb.save(puffer, format="PNG")
                        seite.insert_image(seite.rect, stream=puffer.getvalue())

            else:
                # DE: Allgemeiner Fall -- freier Winkel und/oder Spiegelung
                #     und/oder ein Bild, das veraendert wurde, und/oder
                #     Schwaerzungen: rastern.
                # EN: General case -- free angle and/or mirroring and/or a
                #     modified image, and/or redactions: rasterize.
                bild, dpi = rotiertes_bild(source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
                bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
                _bild_einfuegen(ausgabe, bild, dpi)

            uid_zu_seite.setdefault(wp.uid, erste_ausgabeseite)
            if wp.stempel or wp.links:
                vorgemerkt.append((erste_ausgabeseite, ausgabe.page_count, wp))

            if wp.lesezeichen_titel:
                toc_rohdaten.append((wp.lesezeichen_ebene, wp.lesezeichen_titel, erste_ausgabeseite + 1))
            for ebene, titel in wp.weitere_lesezeichen:
                toc_rohdaten.append((ebene, titel, erste_ausgabeseite + 1))

            if wp.beschriftung_stil is not None:
                beschriftungs_eintraege.append({
                    "startpage": erste_ausgabeseite, "prefix": wp.beschriftung_praefix,
                    "style": wp.beschriftung_stil, "firstpagenum": wp.beschriftung_start,
                })

            if fortschritt is not None:
                fortschritt(nummer, len(seiten))

        interne_links_wiederherstellen(ausgabe, vektor_zuordnung, offene_pdfs)
        gesamt = ausgabe.page_count
        for von, bis, wp in vorgemerkt:
            for seitennr in range(von, bis):
                seite = ausgabe[seitennr]
                vorher = seite.get_contents()
                for stempel in wp.stempel:
                    stempel_zeichnen(seite, stempel, gesamt)
                if wp.stempel:
                    # DE: Aufdrucke als Artefakt kennzeichnen (getaggte PDFs).
                    # EN: Mark imprints as artifacts (tagged PDFs).
                    als_artefakt_markieren(ausgabe, seite, vorher)
                if seitennr == von:
                    for anteil, ziel_uid in wp.links:
                        zielseite = uid_zu_seite.get(ziel_uid)
                        if zielseite is not None:
                            link_setzen(seite, anteil, zielseite)
        if toc_rohdaten:
            ausgabe.set_toc(toc_erzeugen(toc_rohdaten))
        if beschriftungs_eintraege:
            ausgabe.set_page_labels(beschriftungs_eintraege)
        ausgabe.set_metadata(pdf_metadaten(dokument_metadaten))
        # DE: deflate=True -- komprimiert nur bisher UNkomprimierte Streams.
        #     Noetig, weil apply_redactions (echte Schwaerzung) ein
        #     geschwaerztes Scanbild unkomprimiert zurueckschreibt (Test:
        #     JPX-Seite 0,26 MB -> 6,9 MB). Bereits komprimierte Bilder
        #     bleiben unangetastet (keine Neukodierung, kein Qualitaetsverlust).
        # EN: deflate=True -- only compresses previously UNcompressed
        #     streams. Needed because apply_redactions (true redaction)
        #     writes a redacted scan image back uncompressed (test: JPX page
        #     0.26 MB -> 6.9 MB). Already compressed images stay untouched
        #     (no re-encoding, no quality loss).
        # DE: garbage=1 bei Schwaerzungen PFLICHT: apply_redactions legt fuer
        #     ein geschwaerztes Bild ein NEUES Objekt an, das ungeschwaerzte
        #     Original bliebe sonst als verwaistes Objekt in der Datei und
        #     liesse sich mit jedem PDF-Analysewerkzeug wieder herausholen
        #     (im Test so nachgewiesen). garbage=1 entfernt nur
        #     unbenutzte Objekte -- keine Neukodierung.
        # EN: garbage=1 is MANDATORY with redactions: apply_redactions
        #     creates a NEW object for a redacted image, the unredacted
        #     original would otherwise remain as an orphaned object in the
        #     file and could be pulled out again with any PDF analysis tool
        #     (demonstrated in testing). garbage=1 only removes unused
        #     objects -- no re-encoding.
        hat_schwaerzungen = any(wp.schwaerzungen for wp in seiten)
        # DE: Getaggte Quellen VOR dem Speichern sichern -- "Speichern"
        #     ueberschreibt oft genau die Quelldatei (siehe core/pdf_tags.py).
        # EN: Secure tagged sources BEFORE saving -- "Save" often
        #     overwrites exactly the source file (see core/pdf_tags.py).
        getaggte_quellen = quellen_sichern(seiten)
        ausgabe.save(ziel, deflate=True, garbage=1 if hat_schwaerzungen else 0)
    finally:
        ausgabe.close()
        for doc in offene_pdfs.values():
            doc.close()
    # DE: Barrierefreiheits-Struktur (Tags) der unveraendert uebernommenen
    #     Seiten uebertragen; liefert ggf. einen Hinweis fuer den Nutzer.
    # EN: Transfer the accessibility structure (tags) of the pages taken
    #     over unchanged; returns a notice for the user if needed.
    hinweis = struktur_uebertragen(
        ziel, seiten, vektor_zuordnung, getaggte_quellen,
        lebenszeichen=(lambda: fortschritt(len(seiten), len(seiten))) if fortschritt else None)
    if eigenschaften is not None:
        # DE: Dokumenteigenschaften (Ansicht beim Oeffnen, Sprache,
        #     benutzerdefinierte Felder, XMP, schnelle Webanzeige, ...)
        #     per pikepdf in die fertige Datei schreiben.
        # EN: Write document properties (initial view, language, custom
        #     fields, XMP, fast web view, ...) into the finished file via
        #     pikepdf.
        anwenden(ziel, eigenschaften_mit_metadaten(eigenschaften, dokument_metadaten), pdf_metadaten_eintrag())
    return hinweis
