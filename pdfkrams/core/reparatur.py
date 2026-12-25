"""
DE: Zwei eigenstaendige Werkzeuge fuer beschaedigte bzw. gesperrte
    PDF-Dateien, unabhaengig von der gemeinsamen Seitenliste -- passend
    zu den bereits vorhandenen Einzeldatei-Werkzeugen "PDF/A eigenstaendig"
    und "Struktur-Kompression eigenstaendig" (siehe pdfa.py bzw.
    komprimierung.py).

    Reparatur: pikepdf (bzw. das dahinterliegende qpdf) rekonstruiert beim
    Oeffnen automatisch eine kaputte Querverweistabelle (xref), einen
    falschen/fehlenden startxref-Offset oder eine defekte inkrementelle
    Aktualisierung -- die mit Abstand haeufigsten Ursachen fuer "PDF laesst
    sich nicht oeffnen". Schlaegt das fehl, wird zusaetzlich PyMuPDF
    versucht, das eine eigene, andersartige Wiederherstellungslogik hat.
    Fuer BEIDE Bibliotheken unlesbare Dateien (z. B. mitten im Schreiben
    abgebrochene/abgeschnittene Dateien ohne jede Seitenstruktur) lassen
    sich damit nicht retten -- eine Reparatur ist kein Ersatz fuer ein
    Backup.

    Passwort entfernen: setzt voraus, dass das Passwort BEKANNT ist (kein
    Passwort-Knacken) -- oeffnet damit und speichert ohne Verschluesselung
    neu.

EN: Two standalone tools for damaged resp. locked PDF files, independent
    of the shared page list -- matching the existing single-file tools
    "PDF/A standalone" and "Structural compression standalone" (see
    pdfa.py resp. komprimierung.py).

    Repair: pikepdf (i.e. the underlying qpdf) automatically reconstructs
    a broken cross-reference table (xref), a wrong/missing startxref
    offset, or a broken incremental update when opening -- by far the
    most common causes of "PDF won't open". If that fails, PyMuPDF is
    tried as well, which has its own, different recovery logic. Files
    unreadable by BOTH libraries (e.g. files cut off mid-write with no
    page structure left at all) can't be rescued this way -- a repair
    tool is no substitute for a backup.

    Remove password: requires the password to be KNOWN (no password
    cracking) -- opens with it and saves again without encryption.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import pikepdf
import pymupdf as fitz

from ..info import pdf_metadaten, pdf_metadaten_ergaenzen


class ReparaturFehlgeschlagen(Exception):
    """DE: Kein Verfahren konnte auch nur eine Seite retten.
    EN: No method could rescue even a single page."""


@dataclass
class Pruefung:
    """DE: Ergebnis der ehrlichen Pruefung einer (reparierten) Datei.
    EN: Result of the honest check of a (repaired) file."""
    seiten: int = 0
    probleme: list[str] = field(default_factory=list)
    unlesbare_seiten: list[int] = field(default_factory=list)   # 1-basiert / 1-based
    textzeichen: int = 0

    @property
    def fehlerfrei(self) -> bool:
        return not self.probleme and not self.unlesbare_seiten


@dataclass
class ReparaturErgebnis:
    """DE: Was die Reparatur erreicht hat -- Grundlage fuer die Meldung.
        vollstaendig nur, wenn die Zieldatei fehlerfrei geprueft wurde UND
        alle erwarteten Seiten enthaelt.
    EN: What the repair achieved -- basis for the message. vollstaendig
        only if the target file passed the check AND has all expected pages."""
    seiten: int
    erwartet: int | None
    verfahren: str
    pruefung: Pruefung
    fehlende_seiten: list[int] = field(default_factory=list)    # 1-basiert / 1-based
    gerasterte_seiten: list[int] = field(default_factory=list)  # 1-basiert / 1-based
    # DE: Seiten, deren Inhalt schon in der Quelle defekt ist (z. B. kaputter
    #     Datenstrom) -- sie sind nur so weit gerettet, wie lesbar war.
    # EN: Pages whose content is already broken in the source -- rescued
    #     only as far as readable.
    beschaedigte_seiten: list[int] = field(default_factory=list)

    @property
    def vollstaendig(self) -> bool:
        return (self.pruefung.fehlerfrei and not self.fehlende_seiten and not self.gerasterte_seiten
                and not self.beschaedigte_seiten
                and (self.erwartet is None or self.seiten >= self.erwartet))

    def __int__(self) -> int:  # DE: Abwaertsvertraeglich (frueher: Seitenzahl). EN: backwards compatible.
        return self.seiten


def ist_verschluesselt(pfad: Path) -> bool:
    """DE: Ob eine PDF-Datei ein Passwort zum Oeffnen benoetigt.
    EN: Whether a PDF file requires a password to open."""
    with fitz.open(pfad) as doc:
        return bool(doc.needs_pass)


def datei_pruefen(pfad: Path) -> Pruefung:
    """
    DE: Prueft eine PDF-Datei so streng wie ein pingeliger Betrachter
        (macOS-Vorschau/PDFKit lehnt z. B. einen Trailer ohne /Size ab):
        qpdf/pikepdf darf beim Oeffnen nichts reparieren muessen (keine
        Warnungen), die Syntaxpruefung muss leer sein, PyMuPDF darf die
        Datei nicht "repariert" geoeffnet haben, und jede Seite muss sich
        ohne Fehler zeichnen lassen.
    EN: Checks a PDF as strictly as a picky viewer (macOS Preview/PDFKit
        e.g. rejects a trailer without /Size): qpdf/pikepdf must not need
        to repair anything on opening (no warnings), the syntax check must
        be empty, PyMuPDF must not have opened it "repaired", and every page
        must render without errors.
    """
    ergebnis = Pruefung()
    try:
        with pikepdf.open(pfad) as pdf:
            for w in pdf.get_warnings():
                ergebnis.probleme.append(f"qpdf: {w}")
            for w in pdf.check_pdf_syntax():
                ergebnis.probleme.append(f"qpdf: {w}")
            if "/Size" not in pdf.trailer:
                ergebnis.probleme.append("Trailer ohne /Size")
    except Exception as exc:  # noqa: BLE001 -- jeder Fehler ist ein Befund
        ergebnis.probleme.append(f"qpdf kann die Datei nicht öffnen: {exc}")
    fitz.TOOLS.mupdf_warnings()  # DE: Puffer leeren. EN: clear buffer.
    try:
        with fitz.open(pfad) as doc:
            if doc.is_repaired:
                ergebnis.probleme.append("MuPDF musste die Datei beim Öffnen reparieren")
            ergebnis.seiten = doc.page_count
            for nr in range(doc.page_count):
                try:
                    seite = doc[nr]
                    seite.get_pixmap(dpi=24)
                    ergebnis.textzeichen += len(seite.get_text())
                except Exception:  # noqa: BLE001
                    ergebnis.unlesbare_seiten.append(nr + 1)
    except Exception as exc:  # noqa: BLE001
        ergebnis.probleme.append(f"MuPDF kann die Datei nicht öffnen: {exc}")
    warnungen = fitz.TOOLS.mupdf_warnings().strip()
    if warnungen:
        ergebnis.probleme.append("MuPDF: " + warnungen.splitlines()[0])
    return ergebnis


def _erwartete_seiten(quelle: Path) -> int | None:
    """DE: Seitenzahl, die die Quelle laut Seitenbaum haben sollte (Maximum
        dessen, was qpdf und MuPDF erkennen). EN: expected page count."""
    zahlen = []
    try:
        with pikepdf.open(quelle) as pdf:
            zahlen.append(len(pdf.pages))
    except Exception:  # noqa: BLE001
        pass
    try:
        with fitz.open(quelle) as doc:
            zahlen.append(doc.page_count)
    except Exception:  # noqa: BLE001
        pass
    return max(zahlen) if zahlen else None


def _beschaedigte_seiten(quelle: Path) -> list[int]:
    """DE: Seiten der Quelle, bei deren Darstellung MuPDF Datenfehler meldet
        (z. B. zlib-Fehler im Inhaltsstrom), 1-basiert.
    EN: Source pages for which MuPDF reports data errors while rendering."""
    kaputt = []
    try:
        with fitz.open(quelle) as doc:
            for nr in range(doc.page_count):
                fitz.TOOLS.mupdf_warnings()
                try:
                    doc[nr].get_pixmap(dpi=24)
                except Exception:  # noqa: BLE001
                    kaputt.append(nr + 1)
                    continue
                if "error" in fitz.TOOLS.mupdf_warnings().lower():
                    kaputt.append(nr + 1)
    except Exception:  # noqa: BLE001 -- Quelle gar nicht lesbar / unreadable
        pass
    return kaputt


def _mit_pikepdf(quelle: Path, ziel: Path) -> tuple[list[int], list[int]]:
    """DE: qpdf-Rekonstruktion. Fehlt im wiederhergestellten Trailer /Size
        (abgeschnittene Datei), schreibt qpdf sonst einen Trailer ohne /Size,
        den die macOS-Vorschau nicht oeffnet -- daher /Size setzen (qpdf
        ersetzt den Wert beim Schreiben durch den richtigen) und /Info aus
        MuPDFs Sicht uebernehmen, falls vorhanden.
    EN: qpdf reconstruction. If the recovered trailer lacks /Size (truncated
        file), qpdf would otherwise write a trailer without /Size, which
        macOS Preview refuses -- so set /Size (qpdf replaces the value with
        the correct one when writing)."""
    with pikepdf.open(quelle) as pdf:
        pdf.trailer.Size = len(pdf.objects) + 1
        pdf.save(ziel)
    return [], []


def _mit_pymupdf(quelle: Path, ziel: Path) -> tuple[list[int], list[int]]:
    """DE: MuPDF-Wiederherstellung, aufgeraeumt neu geschrieben.
    EN: MuPDF recovery, rewritten cleanly."""
    with fitz.open(quelle) as pdf:
        pdf.set_metadata(pdf_metadaten_ergaenzen(pdf.metadata))
        pdf.save(ziel, garbage=4, deflate=True, clean=True)
    return [], []


def _seitenweise(quelle: Path, ziel: Path) -> tuple[list[int], list[int]]:
    """DE: Neuaufbau Seite fuer Seite: jede Seite einzeln uebernehmen; laesst
        sich eine nicht als Vektorseite uebernehmen oder zeichnen, wird sie
        (falls ueberhaupt zeichenbar) als Bild mit 200 dpi eingesetzt, sonst
        ausgelassen. Liefert (fehlende, gerasterte) Seiten, 1-basiert.
    EN: Page-by-page rebuild; a page that can't be taken over as a vector
        page is inserted as a 200 dpi image (if renderable at all), else
        left out. Returns (missing, rasterised) pages, 1-based."""
    fehlend, gerastert = [], []
    with fitz.open(quelle) as src, fitz.open() as neu:
        for nr in range(src.page_count):
            vorher = neu.page_count
            try:
                neu.insert_pdf(src, from_page=nr, to_page=nr)
                neu[-1].get_pixmap(dpi=24)
                continue
            except Exception:  # noqa: BLE001 -- dann rastern / then rasterise
                while neu.page_count > vorher:
                    neu.delete_page(-1)
            # DE: Vektor-Uebernahme gescheitert -> rastern. EN: rasterise.
            try:
                seite = src[nr]
                bild = seite.get_pixmap(dpi=200)
                ziel_seite = neu.new_page(width=seite.rect.width, height=seite.rect.height)
                ziel_seite.insert_image(ziel_seite.rect, pixmap=bild)
                gerastert.append(nr + 1)
            except Exception:  # noqa: BLE001
                fehlend.append(nr + 1)
        if neu.page_count == 0:
            raise ReparaturFehlgeschlagen("Keine einzige Seite lesbar.")
        neu.set_metadata(pdf_metadaten_ergaenzen(src.metadata or {}))
        neu.save(ziel, garbage=4, deflate=True)
    return fehlend, gerastert


VERFAHREN = (
    ("qpdf-Rekonstruktion", _mit_pikepdf),
    ("MuPDF-Wiederherstellung", _mit_pymupdf),
    ("Neuaufbau Seite für Seite", _seitenweise),
)


def pdf_reparieren(quelle: Path, ziel: Path) -> ReparaturErgebnis:
    """
    DE: Versucht nacheinander mehrere Verfahren (qpdf-Rekonstruktion,
        MuPDF-Wiederherstellung, Neuaufbau Seite fuer Seite mit Rastern
        unlesbarer Seiten als letzter Ausweg) und PRUEFT jedes Ergebnis
        streng (datei_pruefen). Das erste vollstaendige Ergebnis wird
        genommen; sonst das beste Teilergebnis (meiste Seiten, wenigste
        Probleme) -- die Meldung muss dann ehrlich sagen, was fehlt.
        Loest ReparaturFehlgeschlagen aus, wenn nichts zu retten war.
    EN: Tries several methods in turn and STRICTLY checks each result.
        The first complete result wins; otherwise the best partial result
        -- the message must then honestly say what is missing. Raises
        ReparaturFehlgeschlagen if nothing could be rescued.
    """
    fitz.TOOLS.mupdf_display_errors(False)
    erwartet = _erwartete_seiten(quelle)
    beschaedigt = _beschaedigte_seiten(quelle)
    fehler: list[str] = []
    bestes: tuple[tuple, ReparaturErgebnis, Path] | None = None
    ordner = Path(tempfile.mkdtemp(prefix="pdfkrams_reparatur_"))
    try:
        for i, (name, verfahren) in enumerate(VERFAHREN):
            kandidat = ordner / f"kandidat_{i}.pdf"
            try:
                fehlend, gerastert = verfahren(quelle, kandidat)
            except Exception as exc:  # noqa: BLE001
                fehler.append(f"{name}: {exc}")
                continue
            pruefung = datei_pruefen(kandidat)
            ergebnis = ReparaturErgebnis(pruefung.seiten, erwartet, name, pruefung, fehlend, gerastert,
                                         [n for n in beschaedigt if n not in fehlend and n not in gerastert])
            if ergebnis.vollstaendig:
                _kopieren(kandidat, ziel)
                return ergebnis
            guete = (pruefung.seiten - len(pruefung.unlesbare_seiten) - len(gerastert),
                     -len(pruefung.probleme))
            if pruefung.seiten and (bestes is None or guete > bestes[0]):
                bestes = (guete, ergebnis, kandidat)
        if bestes is None:
            raise ReparaturFehlgeschlagen("\n".join(fehler) or "Keine Seite lesbar.")
        _kopieren(bestes[2], ziel)
        return bestes[1]
    finally:
        for f in ordner.glob("*"):
            f.unlink(missing_ok=True)
        ordner.rmdir()


def _kopieren(quelle: Path, ziel: Path) -> None:
    ziel.write_bytes(quelle.read_bytes())


def passwort_entfernen(quelle: Path, ziel: Path, passwort: str) -> None:
    """
    DE: Oeffnet `quelle` mit dem bekannten `passwort` und speichert sie
        unverschluesselt als `ziel`. Loest pikepdf.PasswordError aus, wenn
        das Passwort falsch ist.
    EN: Opens `quelle` with the known `passwort` and saves it unencrypted
        as `ziel`. Raises pikepdf.PasswordError if the password is wrong.
    """
    with pikepdf.open(quelle, password=passwort) as pdf:
        pdf.save(ziel, encryption=False)
