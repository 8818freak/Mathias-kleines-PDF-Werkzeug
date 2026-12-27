"""
DE: "Verlustfrei verkleinern": eine PDF-Datei ohne jeden Qualitaetsverlust
    kleiner machen.

    1. 1-Bit-Seitenbilder (CCITT G3/G4, Flate/LZW/RunLength/unkomprimiert
       mit 1 Bit je Pixel, auch Bildmasken /ImageMask) werden mit jbig2enc
       im verlustfreien "generic region"-Verfahren nach JBIG2 umgepackt
       (siehe core/jbig2.py -- NIE Symbol-/Textmodus). Ein Bild wird nur
       ersetzt, wenn sein Datenstrom dadurch kleiner wird UND die neu
       dekodierten Pixel bitgenau den alten entsprechen (Pruefung je Bild
       durch Dekodieren mit MuPDF und Vergleichen); sonst bleibt es, wie es
       war. Das Bild-Woerterbuch (Groesse, Farbraum, /Decode, Masken …)
       bleibt unveraendert, nur Filter und Daten wechseln.
    2. Danach verlustfrei: unbenutzte und doppelte Objekte entfernen,
       unkomprimierte Datenstroeme komprimieren, Flate-Stroeme mit hoechster
       Stufe neu packen, Objekt-Streams erzeugen. JPEG, JPEG2000, Farb- und
       Graustufenbilder werden NICHT neu kodiert.
    3. Nachpruefung: gleiche Seitenzahl, gleicher Text je Seite. Uebernommen
       wird das Ergebnis nur, wenn die Datei insgesamt kleiner ist; sonst
       bleibt das Original. Das Aenderungsdatum der Datei bleibt erhalten.

    Digital signierte Dateien werden uebersprungen (jedes Neuschreiben
    machte die Signatur ungueltig), verschluesselte ebenfalls.

EN: "Lossless shrink": make a PDF file smaller without any loss of quality.

    1. 1-bit page images (CCITT G3/G4, Flate/LZW/RunLength/uncompressed at
       1 bit per pixel, also image masks /ImageMask) are repacked to JBIG2
       with jbig2enc using the lossless "generic region" procedure (see
       core/jbig2.py -- NEVER symbol/text mode). An image is only replaced
       if its data stream gets smaller AND the newly decoded pixels match
       the old ones bit for bit (checked per image by decoding with MuPDF
       and comparing); otherwise it stays as it was. The image dictionary
       (size, colour space, /Decode, masks …) stays unchanged, only filter
       and data change.
    2. Then losslessly: remove unused and duplicate objects, compress
       uncompressed streams, repack Flate streams at the highest level,
       generate object streams. JPEG, JPEG2000, colour and greyscale images
       are NOT re-encoded.
    3. Verification: same page count, same text per page. The result is
       only taken over if the file as a whole is smaller; otherwise the
       original stays. The file's modification date is preserved.

    Digitally signed files are skipped (any rewrite would invalidate the
    signature), encrypted ones as well.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pymupdf as fitz

from . import jbig2
from .stapel import (
    FEHLER, OK, UEBERSPRUNGEN, UNVERAENDERT, WARNUNG, Ausgabe, Ergebnis, Grund, LaufAbgebrochen,
)

# DE: Filter, deren Bilder schon optimal bzw. verlustbehaftet sind -- nie anfassen.
# EN: Filters whose images are already optimal resp. lossy -- never touch.
_NICHT_ANFASSEN = ("/JBIG2Decode", "/DCTDecode", "/JPXDecode")


@dataclass
class Analyse:
    """DE: Was in einer Datei umpackbar waere. EN: what could be repacked in a file."""
    seiten: int = 0
    bilder_1bit: int = 0
    bytes_1bit: int = 0
    signiert: bool = False
    verschluesselt: bool = False


@dataclass
class _Bild:
    xref: int
    breite: int
    hoehe: int
    filter_wert: tuple[str, str]
    parms_wert: tuple[str, str]


def _schluessel(doc: fitz.Document, xref: int, name: str) -> tuple[str, str]:
    return doc.xref_get_key(xref, name)


def _bild_kandidaten(doc: fitz.Document) -> list[_Bild]:
    """
    DE: Alle Bild-XObjects mit 1 Bit je Pixel (oder /ImageMask true), deren
        Filter nicht schon JBIG2/JPEG/JPEG2000 ist. Inline-Bilder (BI … EI im
        Inhaltsstrom) bleiben unberuehrt.
    EN: All image XObjects with 1 bit per pixel (or /ImageMask true) whose
        filter is not already JBIG2/JPEG/JPEG2000. Inline images (BI … EI in
        the content stream) stay untouched.
    """
    liste: list[_Bild] = []
    for xref in range(1, doc.xref_length()):
        try:
            if _schluessel(doc, xref, "Subtype")[1] != "/Image" or not doc.xref_is_stream(xref):
                continue
            maske = _schluessel(doc, xref, "ImageMask")[1] == "true"
            bpc = _schluessel(doc, xref, "BitsPerComponent")[1]
            if not (maske or bpc == "1"):
                continue
            filter_wert = _schluessel(doc, xref, "Filter")
            if any(f in filter_wert[1] for f in _NICHT_ANFASSEN):
                continue
            # DE: Mehrere Filter mit Aufloesung ueber /JBIG2Globals o. ae. gibt
            #     es hier nicht; SMask-Stroeme (Bit 8) sind keine 1-Bit-Bilder.
            # EN: no multi-filter with globals here; SMask streams are not 1-bit.
            breite = int(_schluessel(doc, xref, "Width")[1])
            hoehe = int(_schluessel(doc, xref, "Height")[1])
        except Exception:  # noqa: BLE001
            # DE: auch MuPDF-FzErrorFormat (keine RuntimeError-Unterklasse), z. B. xref-Eintrag
            #     ohne Objekt ("cannot find object in xref") -- Objekt einfach auslassen.
            # EN: also MuPDF FzErrorFormat (not a RuntimeError subclass), e.g. an xref entry
            #     without an object -- simply skip the object.
            continue
        if breite <= 0 or hoehe <= 0:
            continue
        liste.append(_Bild(xref, breite, hoehe, filter_wert, _schluessel(doc, xref, "DecodeParms")))
    return liste


def _bits(daten: bytes, breite: int, hoehe: int) -> np.ndarray | None:
    """DE: Rohdaten -> Bitmatrix (ohne Fuellbits am Zeilenende), None wenn zu kurz.
    EN: raw data -> bit matrix (without padding bits at row end), None if too short."""
    zb = (breite + 7) // 8
    if len(daten) < zb * hoehe:
        return None
    a = np.frombuffer(daten, dtype=np.uint8, count=zb * hoehe).reshape(hoehe, zb)
    return np.unpackbits(a, axis=1)[:, :breite]


def ist_signiert(doc: fitz.Document) -> bool:
    """DE: Hat die Datei digitale Signaturen? EN: does the file have digital signatures?"""
    try:
        if doc.get_sigflags() > 0:
            return True
    except Exception:  # noqa: BLE001 -- aeltere/ungewoehnliche Dateien
        pass
    try:
        for seite in doc:
            for w in seite.widgets() or []:
                if w.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE and w.field_value:
                    return True
    except Exception:  # noqa: BLE001
        pass
    return False


def analysieren(quelle: Path) -> Analyse:
    """DE: Kurzanalyse ohne Veraenderung. EN: quick analysis without changes."""
    a = Analyse()
    with fitz.open(quelle) as doc:
        a.verschluesselt = bool(doc.needs_pass)
        if a.verschluesselt:
            return a
        a.seiten = doc.page_count
        a.signiert = ist_signiert(doc)
        for b in _bild_kandidaten(doc):
            a.bilder_1bit += 1
            a.bytes_1bit += len(doc.xref_stream_raw(b.xref) or b"")
    return a


def _seitentexte(doc: fitz.Document) -> list[str]:
    return [seite.get_text("text") for seite in doc]


def _zuruecksetzen(doc: fitz.Document, b: _Bild, roh_alt: bytes) -> None:
    """DE: Bild wieder auf den urspruenglichen Datenstrom setzen.
    EN: reset the image to its original data stream."""
    doc.update_stream(b.xref, roh_alt, compress=0)
    doc.xref_set_key(b.xref, "Filter", b.filter_wert[1] if b.filter_wert[0] != "null" else "null")
    doc.xref_set_key(b.xref, "DecodeParms", b.parms_wert[1] if b.parms_wert[0] != "null" else "null")


def bilder_umpacken(doc: fitz.Document, programm: Path,
                    abbrechen: Callable[[], bool] | None = None,
                    fortschritt: Callable[[int, int], None] | None = None,
                    arbeitsordner: Path | None = None,
                    ausfaelle: list[str] | None = None) -> tuple[int, int, int]:
    """
    DE: Alle geeigneten 1-Bit-Bilder in `doc` (im Speicher) verlustfrei nach
        JBIG2 umpacken. Liefert (Kandidaten, ersetzt, ersparte Bytes der
        Bilddatenstroeme). Jedes ersetzte Bild ist bitgenau geprueft.
    EN: Losslessly repack all suitable 1-bit images in `doc` (in memory) to
        JBIG2. Returns (candidates, replaced, saved bytes of the image data
        streams). Every replaced image is checked bit for bit.
    DE: `ausfaelle` (Liste) sammelt die Fehlermeldungen, wenn jbig2enc im
        Betrieb ausfaellt -- damit das gemeldet wird statt still nur die
        Struktur zu verkleinern.
    EN: `ausfaelle` (list) collects the error messages when jbig2enc fails at
        run time -- so it is reported instead of silently shrinking only the
        structure.
    """
    kandidaten = _bild_kandidaten(doc)
    ersetzt = 0
    gespart = 0
    for i, b in enumerate(kandidaten, start=1):
        if abbrechen is not None and abbrechen():
            raise LaufAbgebrochen()
        if fortschritt is not None:
            fortschritt(i - 1, len(kandidaten))
        try:
            roh_alt = doc.xref_stream_raw(b.xref)
            dekodiert = doc.xref_stream(b.xref)
        except Exception:  # noqa: BLE001 -- nicht dekodierbares Bild: lassen
            continue
        bits_alt = _bits(dekodiert, b.breite, b.hoehe)
        if bits_alt is None:
            continue
        try:
            neu = jbig2.generisch_kodieren(programm, dekodiert, b.breite, b.hoehe, arbeitsordner)
        except jbig2.Jbig2Fehler as exc:
            if ausfaelle is not None:
                ausfaelle.append(str(exc)[:160])
            continue
        if len(neu) >= len(roh_alt):
            continue
        doc.update_stream(b.xref, neu, compress=0)
        doc.xref_set_key(b.xref, "Filter", "/JBIG2Decode")
        doc.xref_set_key(b.xref, "DecodeParms", "null")
        # DE: Pruefung: neu dekodieren und Bit fuer Bit vergleichen.
        # EN: check: decode anew and compare bit for bit.
        gleich = False
        try:
            bits_neu = _bits(doc.xref_stream(b.xref), b.breite, b.hoehe)
            gleich = bits_neu is not None and np.array_equal(bits_alt, bits_neu)
        except Exception:  # noqa: BLE001
            gleich = False
        if gleich:
            ersetzt += 1
            gespart += len(roh_alt) - len(neu)
        else:
            _zuruecksetzen(doc, b, roh_alt)
    if fortschritt is not None:
        fortschritt(len(kandidaten), len(kandidaten))
    return len(kandidaten), ersetzt, gespart


def _pikepdf_nachpacken(daten: bytes) -> bytes | None:
    """
    DE: Zweiter verlustfreier Durchgang mit pikepdf/qpdf: Flate-Stroeme mit
        Stufe 9 neu packen, Objekt-Streams erzeugen. JPEG/JPX/JBIG2/CCITT
        bleiben unberuehrt (qpdf dekodiert nur "generalisierte" Filter).
        None bei Fehler.
    EN: Second lossless pass with pikepdf/qpdf: repack Flate streams at
        level 9, generate object streams. JPEG/JPX/JBIG2/CCITT stay
        untouched (qpdf only decodes "generalized" filters). None on error.
    """
    try:
        import pikepdf
        pikepdf.settings.set_flate_compression_level(9)
        with pikepdf.open(io.BytesIO(daten)) as pdf:
            # DE: MuPDF laesst "/DecodeParms null" stehen -- entfernen (bedeutet dasselbe).
            # EN: MuPDF leaves "/DecodeParms null" -- remove it (means the same).
            for obj in pdf.objects:
                if isinstance(obj, pikepdf.Stream) and obj.get("/Filter") == pikepdf.Name.JBIG2Decode \
                        and "/DecodeParms" in obj and obj.DecodeParms is None:
                    del obj["/DecodeParms"]
            puffer = io.BytesIO()
            pdf.save(puffer, compress_streams=True, recompress_flate=True,
                     stream_decode_level=pikepdf.StreamDecodeLevel.generalized,
                     object_stream_mode=pikepdf.ObjectStreamMode.generate)
            return puffer.getvalue()
    except Exception:  # noqa: BLE001 -- dann eben ohne zweiten Durchgang
        return None
    finally:
        try:
            pikepdf.settings.set_flate_compression_level(-1)
        except Exception:  # noqa: BLE001
            pass


def _pruefen(daten: bytes, seiten: int, texte: list[str]) -> str | None:
    """DE: Nachpruefung; liefert None (in Ordnung) oder was abweicht.
    EN: verification; returns None (fine) or what differs."""
    try:
        with fitz.open(stream=daten, filetype="pdf") as d:
            if d.page_count != seiten:
                return "Seitenzahl"
            if _seitentexte(d) != texte:
                return "Text"
    except Exception:  # noqa: BLE001
        return "lesbar"
    return None


def verlustfrei_verkleinern(quelle: Path, ausgabe: Ausgabe, programm: Path | None,
                            abbrechen: Callable[[], bool] | None = None,
                            fortschritt: Callable[[int, int], None] | None = None) -> Ergebnis:
    """
    DE: Eine Datei verlustfrei verkleinern und je nach `ausgabe` ablegen
        (Zielordner oder Original ersetzen mit Sicherung). `programm` = Pfad
        zu jbig2enc oder None (dann nur Struktur-Komprimierung, mit Hinweis,
        falls 1-Bit-Bilder vorhanden sind). Liefert ein Ergebnis fuer den
        Abschlussbericht; Fehler werden als Ergebnis gemeldet, nicht
        ausgeloest (ausser LaufAbgebrochen).
    EN: Losslessly shrink one file and place it according to `ausgabe`
        (target folder or replace original with backup). `programm` = path
        to jbig2enc or None (then structural compression only, with a note
        if 1-bit images exist). Returns a result for the final report;
        errors are reported as a result, not raised (except LaufAbgebrochen).
    """
    quelle = Path(quelle)
    vorher = quelle.stat().st_size
    erg = Ergebnis(datei=quelle, status=UEBERSPRUNGEN, vorher=vorher)
    try:
        doc = fitz.open(quelle)
    except Exception as exc:  # noqa: BLE001
        erg.status = FEHLER
        erg.gruende.append(Grund("nicht_lesbar", {"fehler": str(exc)[:200]}))
        return erg
    try:
        if doc.needs_pass:
            erg.gruende.append(Grund("verschluesselt"))
            return erg
        if ist_signiert(doc):
            erg.gruende.append(Grund("signiert"))
            return erg
        seiten = doc.page_count
        texte = _seitentexte(doc)
        kandidaten = ersetzt = 0
        ausfaelle: list[str] = []
        if programm is not None:
            kandidaten, ersetzt, _gespart = bilder_umpacken(doc, programm, abbrechen, fortschritt,
                                                            ausfaelle=ausfaelle)
        else:
            kandidaten = len(_bild_kandidaten(doc))
        if abbrechen is not None and abbrechen():
            raise LaufAbgebrochen()
        # DE: use_objstms=1 (siehe CLAUDE.md, Lektion 5). EN: see CLAUDE.md, lesson 5.
        daten_a = doc.tobytes(garbage=4, deflate=True, use_objstms=1)
    except LaufAbgebrochen:
        raise
    except Exception as exc:  # noqa: BLE001
        erg.status = FEHLER
        erg.gruende.append(Grund("fehler", {"fehler": str(exc)[:200]}))
        return erg
    finally:
        doc.close()

    # DE: Kleinste GEPRUEFTE Fassung waehlen. EN: choose the smallest VERIFIED version.
    fassungen = [daten_a]
    daten_b = _pikepdf_nachpacken(daten_a)
    if daten_b is not None:
        fassungen.append(daten_b)
    fassungen.sort(key=len)
    gewaehlt = None
    abweichung = None
    for daten in fassungen:
        if len(daten) >= vorher:
            break
        abweichung = _pruefen(daten, seiten, texte)
        if abweichung is None:
            gewaehlt = daten
            break

    if programm is None and kandidaten:
        erg.gruende.append(Grund("jbig2_fehlt"))
    # DE: jbig2enc im Betrieb ausgefallen: deutlich melden (Status WARNUNG, Grund vorn).
    # EN: jbig2enc failed at run time: report clearly (status WARNUNG, reason first).
    ausfall = (Grund("jbig2_fehler", {"anzahl": len(ausfaelle), "kandidaten": kandidaten,
                                      "fehler": ausfaelle[0]}) if ausfaelle else None)
    if gewaehlt is None:
        if abweichung is not None:
            erg.gruende.insert(0, Grund("pruefung", {"was": abweichung}))
        else:
            erg.gruende.insert(0, Grund("nicht_kleiner"))
        erg.status = UNVERAENDERT
        kopie = ausgabe.unveraendert_ablegen(quelle)
        if kopie is not None:
            erg.ausgabe = kopie
            erg.gruende.append(Grund("kopiert"))
        if ausfall is not None:
            erg.status = WARNUNG
            erg.gruende.insert(0, ausfall)
        return erg

    import tempfile
    with tempfile.TemporaryDirectory(prefix="pdfwerkzeug_") as ordner:
        tmp = Path(ordner) / "ergebnis.pdf"
        tmp.write_bytes(gewaehlt)
        erg.ausgabe = ausgabe.ablegen(quelle, tmp)
    erg.status = OK
    erg.nachher = len(gewaehlt)
    if ersetzt:
        erg.gruende.append(Grund("jbig2", {"bilder": ersetzt, "kandidaten": kandidaten}))
    else:
        erg.gruende.append(Grund("nur_struktur"))
    if ausfall is not None:
        erg.status = WARNUNG
        erg.gruende.insert(0, ausfall)
    return erg
