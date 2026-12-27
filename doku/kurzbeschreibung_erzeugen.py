#!/usr/bin/env python3
"""
DE: Erzeugt die Kurzbeschreibung (ca. 2 Seiten A4) von „Mathias' kleines
    PDF-Werkzeug“ als PDF, deutsch und englisch -- Gestaltung, Länge und
    Aufbau nach dem Vorbild der Diskettenretter-Kurzbeschreibung
    (Diskettenretter/Anleitung/erzeugen.py + druck.css). Kopfbild aus
    symbol/Kopf_Anleitung.png (gemeinsame Gestaltung, siehe
    ~/Softwareentwicklung/Gemeinsame-Grafik/GESTALTUNG.md), Bildschirmfoto
    des PDF-Betrachters aus der Programmhilfe (je Sprache).
    Die Kurzbeschreibung enthält KEINE Mailadresse: Fehlerberichte per
    GitHub-Issue oder an die Adresse in der PDF-Bedienungsanleitung.
    Ablauf: HTML in einen Zeitordner schreiben -> Chrome headless druckt
    (Lesezeichen aus den Überschriften) -> PyMuPDF setzt Metadaten,
    entfernt die <h1>-Wurzel der Gliederung und prüft Seitenzahl,
    Lesezeichen, Links und daß keine Adresse im Text steht.
    Deutsch in alter Rechtschreibung (daß, muß).
EN: Builds the short description (about 2 A4 pages) of "Mathias' kleines
    PDF-Werkzeug" as PDF, German and English -- design, length and
    structure modelled on the Diskettenretter short description. Header
    image from symbol/Kopf_Anleitung.png (shared design), viewer screenshot
    from the in-app help (per language). Contains NO e-mail address: bug
    reports via GitHub issue or to the address in the PDF user manual.
    Flow: write HTML to a temp folder -> headless Chrome prints (outline
    from headings) -> PyMuPDF sets metadata, drops the <h1> outline root
    and checks pages, bookmarks, links and that no address is in the text.

Aufruf / usage (braucht pymupdf, z. B. aus der Programmumgebung /
needs pymupdf, e.g. from the app's venv):
    app/.venv/bin/python app/doku/kurzbeschreibung_erzeugen.py [Zielordner]
Vorgabe für den Zielordner / default output folder:
    <PDF-KramsSW>/Release_<Version>/Dokumentation
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf as fitz

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
from pdfkrams import info  # noqa: E402

VERSION = info.VERSION
# DE: Archivkonvention: "2.0" bei x.y.0, sonst "2.0.1". EN: archive naming.
KURZ = VERSION[:-2] if VERSION.endswith(".0") else VERSION
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
KOPF = APP / "symbol" / "Kopf_Anleitung.png"
BILD = {"de": APP / "pdfkrams" / "hilfe" / "de" / "bilder" / "19_pdf_betrachter.jpg",
        "en": APP / "pdfkrams" / "hilfe" / "en" / "bilder_en" / "19_pdf_betrachter.jpg"}
P = "Mathias kleines PDF-Werkzeug"
NAMEN = {"de": f"{P} Ver. {KURZ} Kurzbeschreibung 2026-12-#00-00#.pdf",
         "en": f"{P} Ver. {KURZ} Kurzbeschreibung EN 2026-12-#00-00#.pdf"}
TITEL = {"de": f"Mathias' kleines PDF-Werkzeug {KURZ} – Kurzbeschreibung",
         "en": f"Mathias' kleines PDF-Werkzeug {KURZ} – Short description"}
WEB = "https://www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug"
WEB_ANL = WEB + "-anleitung"
GITHUB = f"https://github.com/8818freak/Mathias-kleines-PDF-Werkzeug/releases/tag/{VERSION}"
# DE: Darf im fertigen PDF-Text nicht vorkommen. EN: must not appear in the PDF text.
# DE: Pruefmuster zur Laufzeit aus pdfkrams.kontakt (nie als Klartext im Repo).
# EN: check patterns built at run time from pdfkrams.kontakt (never plain text in the repo).
from pdfkrams import kontakt  # noqa: E402
VERBOTEN = (kontakt.mailadresse(), kontakt.mailadresse().split(chr(64))[0],
            chr(64) + kontakt.mailadresse().split(chr(64))[1].split(".")[0])

# DE: Druck-Stylesheet wie beim Diskettenretter (Anleitung/druck.css), gekürzt.
# EN: print stylesheet as for Diskettenretter (Anleitung/druck.css), trimmed.
CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
:root { --ink: #1C2430; --soft: #52606D; --faint: #7C8791; --blau: #4A6A80; --blau-dunkel: #344D5E;
        --linie: #C9CFC7; --flaeche: #F3F5F2; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; color: var(--ink); font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
       font-size: 10.4pt; line-height: 1.48; }
.kopf { display: block; height: 20mm; width: auto; margin: 0 0 6mm; }
h1 { font-size: 22pt; line-height: 1.15; margin: 0 0 1mm; color: var(--blau-dunkel); }
.untertitel { font-size: 12pt; color: var(--soft); margin: 0 0 6mm; }
h2 { font-size: 14.5pt; color: var(--blau-dunkel); margin: 7mm 0 2.5mm; padding-bottom: 1.2mm;
     border-bottom: 1.5px solid var(--blau); break-after: avoid; }
p { margin: 0 0 2.4mm; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 2.6mm; padding-left: 6mm; }
li { margin: 0 0 1mm; }
a { color: var(--blau-dunkel); }
.abb { margin: 2mm 0 4mm; break-inside: avoid; text-align: center; }
.abb img { max-width: 56%; height: auto; border: 1px solid var(--linie); border-radius: 3px; }
.abb .unter { font-size: 8.8pt; color: var(--soft); margin-top: 1mm; text-align: left; }
.toc { border: 1px solid var(--linie); background: var(--flaeche); padding: 3mm 5mm; margin: 0 0 6mm;
       break-inside: avoid; }
.toc b { color: var(--blau-dunkel); }
.toc ol { margin: 1.5mm 0 0; padding-left: 6mm; columns: 2; column-gap: 8mm; }
.toc li { margin: 0 0 0.6mm; }
.toc a { text-decoration: none; }
.fuss { margin-top: 6mm; padding-top: 2mm; border-top: 1px solid var(--linie); color: var(--faint); font-size: 8.5pt; }
"""

# =====================================================================
# DE: Texte (Deutsch in alter Rechtschreibung). EN: texts.
# =====================================================================
TEXT = {
    "de": f"""
<img class="kopf" src="{{KOPF}}" alt="Mathias' kleines PDF-Werkzeug – telefonanleitungen.de">
<h1>Mathias' kleines PDF-Werkzeug {KURZ}</h1>
<div class="untertitel">Kurzbeschreibung · Scans als PDF nachbearbeiten · macOS, Windows, Linux</div>

<div class="toc">
<b>Inhalt</b>
<ol>
<li><a href="#k-was">Worum es geht</a></li>
<li><a href="#k-kann">Was es kann</a></li>
<li><a href="#k-neu">Neu in Version {KURZ}</a></li>
<li><a href="#k-start">In vier Schritten</a></li>
<li><a href="#k-mehr">Gut zu wissen</a></li>
</ol>
</div>

<h2 id="k-was">Worum es geht</h2>
<p>Für das Archiv von Telefonanleitungen.de werden viele Unterlagen gescannt; nicht alle dafür nötigen Funktionen
gab es fertig – daher dieses Werkzeug. Es bringt Scans nachträglich in Ordnung: gerade rücken, zuschneiden, teilen,
sortieren, durchsuchbar machen und einheitlich benennen. Alles geschieht in <b>einer</b> App: Dateien einmal laden und mit mehreren
Werkzeugen nacheinander bearbeiten, ohne zwischendurch exportieren zu müssen. Die native Auflösung der Scans bleibt
dabei unangetastet.</p>

<div class="abb"><img src="{{BILD}}" alt="PDF-Betrachter">
<div class="unter">Der PDF-Betrachter zeigt die Seiten so, wie sie gespeichert würden – mit Lesezeichenleiste, Zoom
und Textsuche (Treffer gelb markiert). Links die Werkzeugliste, daneben die gemeinsame Dateiliste.</div></div>

<h2 id="k-kann">Was es kann</h2>
<ul>
<li><b>Ansehen:</b> PDF-Betrachter mit allen Bearbeitungen, auch als eigenes Fenster für einen zweiten Monitor, das
jede Änderung live mitzeichnet.</li>
<li><b>Zusammenstellen:</b> PDF/JPG/BMP/TIFF zu einer PDF zusammenfügen, Seiten entnehmen, Reihenfolge per
Zielnummer oder nach Aufnahmedatum ändern, gescannte Heftseiten automatisch in Lesereihenfolge bringen.</li>
<li><b>Seiten bearbeiten:</b> drehen und frei mit der Maus gerade ziehen, spiegeln, zerteilen (Raster, Ausschießen),
mehrere Teile zu einer großen Seite zusammenfügen, zuschneiden (Ränder auch automatisch), Seitenmaß auf DIN-,
US- oder freies Format normieren, leere Seiten finden und entfernen.</li>
<li><b>Aufbereiten und gliedern:</b> Bildbereinigung, Text und Bilder echt schwärzen, Seitenzahlen und Stempel,
Texterkennung (OCR) mit Bordmitteln des Betriebssystems, Seitenbeschriftungen, Lesezeichen, Verzeichniseditor
(gedrucktes Inhaltsverzeichnis wird zu Lesezeichen und Links).</li>
<li><b>Beschreiben und benennen:</b> Metadaten und Archivangaben (Gerät, Dokumentart, Version, Sprachen,
Ausgabedatum …), Dokumenteigenschaften wie in Acrobat, Namensbaukasten für einheitliche Dateinamen, Batch-Umbenennen.</li>
<li><b>Ausgeben und retten:</b> PDF in Bilder oder einzelne PDFs zerteilen, verkleinern und PDF/A-2b, beschädigte PDFs
reparieren, Passwortschutz setzen und entfernen, Schwarzweiß-Scans verlustfrei verkleinern, OCR-Text auf das
Original übertragen.</li>
</ul>

<h2 id="k-neu">Neu in Version {KURZ}</h2>
<ul>
<li><b>Verlustfrei verkleinern (JBIG2):</b> Schwarzweiß-Scans werden Bit für Bit gleich nach JBIG2 umgepackt
(nur das verlustfreie Verfahren, nie Zeichen-Mustererkennung) – oft nur noch halb so groß; JPEG, Farbe und Grau
bleiben unberührt. Für eine Datei oder ganze Ordner.</li>
<li><b>Textschicht übertragen:</b> den unsichtbaren Text einer OCR-Fassung (z. B. aus ABBYY FineReader) auf die
unveränderten Seiten des Original-Scans legen – auch für zwei Ordner auf einmal.</li>
<li><b>Stapelverarbeitung</b> für beide: im Hintergrund, mit Abbrechen, Ausgabe in einen Zielordner oder Ersetzen mit
Sicherungskopie, Abschlussbericht als Tabelle und TSV.</li>
<li><b>Aus Version 2.0:</b> Archivangaben und Namensbaukasten, „Seitenzahlen und Stempel“, „Texterkennung (OCR)“,
„Verzeichniseditor“, Ränder und Ausrichtung automatisch erkennen.</li>
</ul>

<h2 id="k-start">In vier Schritten</h2>
<ol>
<li>PDFs oder Bilder in die Dateiliste ziehen oder „Dateien hinzufügen …“ wählen.</li>
<li>Links ein Werkzeug wählen, Seiten markieren, einstellen und „Anwenden“ – beliebig viele Werkzeuge nacheinander.</li>
<li>Im PDF-Betrachter das Ergebnis prüfen; jeder Schritt läßt sich rückgängig machen.</li>
<li>Speichern – auf Wunsch mit dem Namensbaukasten, der den Dateinamen aus den Archivangaben bildet.</li>
</ol>

<h2 id="k-mehr">Gut zu wissen</h2>
<ul>
<li>macOS 11 oder neuer (Apple Silicon und Intel), Windows 10 (64 Bit) oder neuer; unter Linux aus dem Quellcode
lauffähig. Python, Ghostscript o. ä. muß man nicht installieren – alles ist eingebaut.</li>
<li>Keine Internetverbindung nötig (Update-Prüfung ab Werk aus). Texterkennung: macOS eingebaut, Windows braucht das
OCR-Sprachpaket der Sprache, Linux Tesseract.</li>
<li>Bedienungsanleitung (auch als PDF, mit Kontaktadresse für Fehlerberichte):
<a href="{WEB_ANL}">www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug-anleitung</a></li>
<li>Download: <a href="{WEB}">www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug</a>
und <a href="{GITHUB}">GitHub</a> (auch für Fehlerberichte).</li>
</ul>

<div class="fuss">Mathias' kleines PDF-Werkzeug {VERSION} – ein Programm von Mathias, kostenlos bereitgestellt von
Telefonanleitungen.de · GPL-3.0 · © 2026 Mathias Herbers (8818freak)</div>
""",
    "en": f"""
<img class="kopf" src="{{KOPF}}" alt="Mathias' kleines PDF-Werkzeug – telefonanleitungen.de">
<h1>Mathias' kleines PDF-Werkzeug {KURZ}</h1>
<div class="untertitel">Short description · Post-processing scans as PDF · macOS, Windows, Linux</div>

<div class="toc">
<b>Contents</b>
<ol>
<li><a href="#k-was">What it is about</a></li>
<li><a href="#k-kann">What it does</a></li>
<li><a href="#k-neu">New in version {KURZ}</a></li>
<li><a href="#k-start">In four steps</a></li>
<li><a href="#k-mehr">Good to know</a></li>
</ol>
</div>

<h2 id="k-was">What it is about</h2>
<p>For the archive of Telefonanleitungen.de, many documents are scanned and made available as PDF. Not every function
needed for that could be found in existing programs – hence this tool (the name means “Mathias' little PDF tool”).
It puts scans in order afterwards: straighten, crop, split, merge, sort and label pages, make them searchable and save
them with consistent file names. Everything happens in <b>one</b> app: load files once and work on them with several
tools in a row, without exporting in between. The native resolution of the scans stays untouched.</p>

<div class="abb"><img src="{{BILD}}" alt="PDF viewer">
<div class="unter">The PDF viewer shows the pages exactly as they would be saved – with bookmark pane, zoom and text
search (hits highlighted in yellow). On the left the tool list, next to it the shared file list.</div></div>

<h2 id="k-kann">What it does</h2>
<ul>
<li><b>View:</b> PDF viewer showing all edits, also as a separate window for a second monitor that redraws every
change live.</li>
<li><b>Assemble:</b> combine PDF/JPG/BMP/TIFF into one PDF, extract pages, reorder by target number or capture date,
put scanned booklet spreads into reading order automatically.</li>
<li><b>Edit pages:</b> rotate and straighten freely with the mouse, mirror, split (grid, imposition), merge several
parts into one large page, crop (borders also automatically), normalise page size to DIN, US or custom formats,
find and remove blank pages.</li>
<li><b>Clean up and structure:</b> image cleanup, true redaction of text and images, page numbers and stamps, text
recognition (OCR) using the operating system's own means, page labels, bookmarks, table-of-contents editor (a printed
table of contents becomes bookmarks and links).</li>
<li><b>Describe and name:</b> metadata and archive details (device, document type, version, languages, issue date …),
document properties as in Acrobat, name builder for consistent file names, batch renaming.</li>
<li><b>Output and rescue:</b> split a PDF into images or single PDFs, shrink and PDF/A-2b, repair damaged PDFs, add
and remove password protection, losslessly shrink black-and-white scans, transfer OCR text onto the original.</li>
</ul>

<h2 id="k-neu">New in version {KURZ}</h2>
<ul>
<li><b>Lossless shrink (JBIG2):</b> black-and-white scans are repacked bit-exactly to JBIG2 (lossless procedure only,
never character pattern matching) – often only half the size; JPEG, colour and grey stay untouched. For one file
or whole folders.</li>
<li><b>Transfer text layer:</b> put the invisible text of an OCR version (e.g. from ABBYY FineReader) onto the
unchanged pages of the original scan – also for two folders at once.</li>
<li><b>Batch processing</b> for both: in the background, with cancel, output into a target folder or replace with a
backup copy, final report as a table and TSV.</li>
<li><b>From version 2.0:</b> archive details and name builder, “Page numbers and stamps”, “Text recognition (OCR)”,
“Table of contents editor”, automatic border and orientation detection.</li>
</ul>

<h2 id="k-start">In four steps</h2>
<ol>
<li>Drag PDFs or images into the file list or choose “Add files …”.</li>
<li>Pick a tool on the left, select pages, adjust and “Apply” – as many tools in a row as you like.</li>
<li>Check the result in the PDF viewer; every step can be undone. User interface in German or English.</li>
<li>Save – optionally with the name builder, which forms the file name from the archive details.</li>
</ol>

<h2 id="k-mehr">Good to know</h2>
<ul>
<li>macOS 11 or later (Apple Silicon and Intel), Windows 10 (64-bit) or later; runs on Linux from source. No need to
install Python, Ghostscript or the like – everything is built in.</li>
<li>No internet connection needed (update check off by default). Text recognition: built into macOS, Windows needs
the OCR language pack of the language, Linux Tesseract.</li>
<li>Full user manual (also as PDF, with the contact address for bug reports):
<a href="{WEB_ANL}">www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug-anleitung</a></li>
<li>Download: <a href="{WEB}">www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug</a>
and <a href="{GITHUB}">GitHub</a> (also for bug reports as an issue).</li>
</ul>

<div class="fuss">Mathias' kleines PDF-Werkzeug {VERSION} – a program by Mathias, provided free of charge by
Telefonanleitungen.de · GPL-3.0 · © 2026 Mathias Herbers (8818freak)</div>
""",
}


# DE: Fusszeile auf jeder Seite (seit 2.1): "Seite X von Y · Programm Ver. · Stand".
# EN: footer on every page (since 2.1): "page X of Y · program version · as of".
STAND = {"de": "27.12.2026", "en": "2026-12-27"}


def fusszeile_css(sprache: str) -> str:
    """DE: @page-Randfeld mit Seitenzaehler. EN: @page margin box with page counter."""
    if sprache == "de":
        inhalt = (f'"Seite " counter(page) " von " counter(pages) " · Mathias\\27  kleines PDF-Werkzeug '
                  f'Ver. {VERSION} · Stand {STAND["de"]}"')
    else:
        inhalt = (f'"Page " counter(page) " of " counter(pages) " · Mathias\\27  kleines PDF-Werkzeug '
                  f'Ver. {VERSION} · as of {STAND["en"]}"')
    return ("@page { @bottom-center { content: " + inhalt + "; font-family: Helvetica, Arial, sans-serif; "
            "font-size: 8pt; color: #555; } }\n")


def html_seite(sprache: str) -> str:
    """DE: Vollständiges HTML-Dokument mit absoluten Bildpfaden.
    EN: complete HTML document with absolute image paths."""
    rumpf = TEXT[sprache].replace("{KOPF}", KOPF.as_uri()).replace("{BILD}", BILD[sprache].as_uri())
    return (f'<!DOCTYPE html>\n<html lang="{sprache}">\n<head>\n<meta charset="utf-8">\n'
            f"<title>{TITEL[sprache]}</title>\n<style>{CSS}{fusszeile_css(sprache)}</style>\n</head>\n"
            f"<body>{rumpf}</body>\n</html>\n")


def pdf_erzeugen(quelle: Path, ziel: Path) -> None:
    """DE: Chrome headless, Lesezeichen aus den Überschriften.
    EN: headless Chrome, outline from headings."""
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--generate-pdf-document-outline", "--run-all-compositor-stages-before-draw",
                    "--virtual-time-budget=8000", "--allow-file-access-from-files",
                    f"--print-to-pdf={ziel}", quelle.as_uri()],
                   check=True, capture_output=True, timeout=180)


def pdf_nacharbeiten(pfad: Path, sprache: str) -> dict:
    """DE: <h1>-Wurzel aus der Gliederung nehmen, Metadaten setzen, prüfen.
    EN: drop the <h1> outline root, set metadata, check."""
    doc = fitz.open(pfad)
    toc = doc.get_toc(simple=False)
    if toc and toc[0][0] == 1 and sum(1 for e in toc if e[0] == 1) == 1:
        doc.set_toc([[e[0] - 1, e[1], e[2]] + list(e[3:]) for e in toc[1:]])
    doc.set_metadata({**doc.metadata, "title": TITEL[sprache], "author": "Telefonanleitungen.de",
                      "subject": f"Mathias' kleines PDF-Werkzeug {VERSION}",
                      "creator": "Mathias' kleines PDF-Werkzeug – Kurzbeschreibung (Chrome + PyMuPDF)",
                      "keywords": "PDF-Werkzeug, PDF tool, Scan, OCR, Telefonanleitungen.de"})
    doc.set_language("de-DE" if sprache == "de" else "en-GB")
    doc.save(str(pfad) + ".tmp", garbage=3, deflate=True)
    doc.close()
    Path(str(pfad) + ".tmp").replace(pfad)

    doc = fitz.open(pfad)
    fehler = []
    text = "".join(s.get_text() for s in doc).lower()
    for wort in VERBOTEN:
        if wort in text:
            fehler.append(f"verbotener Text im PDF: {wort}")
    links = [l for s in doc for l in s.get_links()]
    for l in links:
        if l["kind"] == fitz.LINK_URI and "mailto:" in l.get("uri", ""):
            fehler.append("mailto-Link im PDF")
        if l["kind"] in (fitz.LINK_GOTO, fitz.LINK_NAMED) and not 0 <= (-1 if l.get("page") is None else l["page"]) < doc.page_count:
            fehler.append("interner Link ohne Ziel")
    toc = doc.get_toc()
    if doc.page_count > 2:
        fehler.append(f"{doc.page_count} Seiten statt höchstens 2")
    erg = {"seiten": doc.page_count, "lesezeichen": len(toc),
           "interne_links": sum(l["kind"] in (fitz.LINK_GOTO, fitz.LINK_NAMED) for l in links),
           "externe_links": sum(l["kind"] == fitz.LINK_URI for l in links), "fehler": fehler}
    doc.close()
    return erg


# =====================================================================
# DE: CMS-Fassung der Programmseite (e107). Seit 27.12.2026 ein EIGENER, laengerer Text (nicht aus
#     der kurzen PDF-Beschreibung erzeugt): gepflegt in beschreibung_cms_quelle.de.html / .en.html
#     neben diesem Skript. Hier wird sie nur nach den CMS-Regeln (Anleitung/CMS-HINWEISE.md)
#     geprueft und nach Release_<Version>/Webseite/ kopiert.
# EN: CMS version of the program page. Since 2026-12-27 its OWN, longer text (not generated from the
#     short PDF description), maintained in beschreibung_cms_quelle.de.html / .en.html; this script
#     only checks it against the CMS rules and copies it into Release_<version>/Webseite/.
# =====================================================================
CMS_QUELLEN = {"de": Path(__file__).with_name("beschreibung_cms_quelle.de.html"),
               "en": Path(__file__).with_name("beschreibung_cms_quelle.en.html")}
CMS_NAMEN = {"de": "beschreibung_cms.html", "en": "beschreibung_cms.en.html"}
_VERBOTENE_TAGS = ("style", "nav", "figure", "figcaption", "section", "main", "p")


def cms_pruefen(html: str) -> list[str]:
    """DE: CMS-Regeln pruefen (Tags, Windows-1252, Bilder, Adresse). EN: check the CMS rules."""
    fehler = []
    for tag in _VERBOTENE_TAGS:
        if re.search(rf"<{tag}[\s>/]", html, re.I):
            fehler.append(f"verbotenes Tag <{tag}>")
    for z in sorted(set(html)):
        try:
            z.encode("cp1252")
        except UnicodeEncodeError:
            fehler.append(f"Zeichen außerhalb Windows-1252: U+{ord(z):04X}")
    for img in re.findall(r"<img[^>]*>", html):
        if "max-width: 100%" not in img or "height: auto" not in img:
            fehler.append("Bild ohne max-width/height:auto")
    if "class=" in html:
        fehler.append("class-Attribut (wirkt im CMS nicht)")
    for wort in VERBOTEN:
        if wort in html.lower():
            fehler.append("Adresse/Adressteil im HTML")
    if "mailto:" in html:
        fehler.append("mailto im HTML")
    return fehler


def main() -> int:
    ziel_ordner = Path(sys.argv[1]) if len(sys.argv) > 1 else APP.parent / f"Release_{VERSION}" / "Dokumentation"
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    gut = True
    with tempfile.TemporaryDirectory() as tmp:
        for sprache in ("de", "en"):
            quelle = Path(tmp) / f"kurz_{sprache}.html"
            quelle.write_text(html_seite(sprache), encoding="utf-8")
            ziel = ziel_ordner / NAMEN[sprache]
            pdf_erzeugen(quelle, ziel)
            erg = pdf_nacharbeiten(ziel, sprache)
            gut &= not erg["fehler"]
            print("OK  " if not erg["fehler"] else "FEHL", ziel, erg)
    # DE: CMS-Fassungen in den Webseiten-Ordner neben Dokumentation/.
    # EN: CMS versions into the website folder next to Dokumentation/.
    web_ordner = ziel_ordner.parent / "Webseite"
    web_ordner.mkdir(parents=True, exist_ok=True)
    for sprache in ("de", "en"):
        html = CMS_QUELLEN[sprache].read_text(encoding="utf-8")
        fehler = cms_pruefen(html)
        # DE: Versionsnummer in den Download-Links muss zur Programmversion passen.
        # EN: the version in the download links must match the program version.
        if f"Ver.%20{KURZ}%20" not in html or re.search(r"Ver\.%20(?!" + re.escape(KURZ) + r"%20)[0-9.]+%20", html):
            fehler.append(f"Download-Links nicht auf Version {KURZ}")
        (web_ordner / CMS_NAMEN[sprache]).write_text(html, encoding="utf-8")
        gut &= not fehler
        print("OK  " if not fehler else "FEHL", web_ordner / CMS_NAMEN[sprache], fehler or "CMS-Regeln eingehalten")
    return 0 if gut else 1


if __name__ == "__main__":
    sys.exit(main())
