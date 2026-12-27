"""
DE: Gemeinsame, Qt-freie Bausteine fuer Stapelverarbeitungen ganzer Ordner
    ("Verlustfrei verkleinern", "Textschicht uebertragen"): Dateien
    einsammeln (wahlweise mit Unterordnern), Ausgabeziel bestimmen
    (Zielordner mit gleicher Unterordner-Struktur ODER Original ersetzen
    mit Sicherungskopie), Ergebniszeilen fuer den Abschlussbericht und
    TSV-Ausgabe.

    Ergebnisse tragen einen Status- und einen Grund-SCHLUESSEL (keine
    fertigen Saetze), damit die Oberflaeche sie uebersetzen kann; `grund_text()`
    liefert die deutsche Fassung fuer Bericht/TSV ohne Oberflaeche.

EN: Shared, Qt-free building blocks for batch processing of whole folders
    ("Lossless shrink", "Transfer text layer"): collect files (optionally
    including subfolders), determine the output target (target folder with
    the same subfolder structure OR replace the original with a backup
    copy), result rows for the final report and TSV output.

    Results carry a status and a reason KEY (not finished sentences), so
    the GUI can translate them; `grund_text()` returns the German wording
    for report/TSV without a GUI.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# DE: Status-Schluessel. EN: status keys.
OK = "ok"                    # DE: verkleinert bzw. Text uebertragen / EN: shrunk resp. text transferred
UNVERAENDERT = "unveraendert"  # DE: Original behalten (nicht kleiner) / EN: original kept (not smaller)
UEBERSPRUNGEN = "uebersprungen"
FEHLER = "fehler"
# DE: Datei bearbeitet bzw. behalten, aber mit Warnung (z. B. jbig2enc im Betrieb ausgefallen).
# EN: file processed resp. kept, but with a warning (e.g. jbig2enc failed at run time).
WARNUNG = "warnung"

# DE: Deutsche Grundtexte (Schluessel -> Vorlage mit {benannten} Feldern).
#     Die Oberflaeche hat dieselben Schluessel mit tr()-Texten.
# EN: German reason texts (key -> template with {named} fields). The GUI has
#     the same keys with tr() texts.
GRUENDE_DE: dict[str, str] = {
    "jbig2": "{bilder} von {kandidaten} 1-Bit-Bild(ern) als JBIG2 (verlustfrei)",
    "nur_struktur": "nur Struktur verlustfrei komprimiert",
    "nicht_kleiner": "Ergebnis nicht kleiner -- Original behalten",
    "jbig2_fehlt": "jbig2enc nicht gefunden -- 1-Bit-Bilder nicht umgepackt",
    "jbig2_fehler": "WARNUNG: jbig2enc ist bei {anzahl} von {kandidaten} Bild(ern) ausgefallen ({fehler}) -- diese nicht umgepackt",
    "verschluesselt": "verschlüsselt (Passwort nötig)",
    "signiert": "digital signiert -- Signatur würde ungültig",
    "nicht_lesbar": "nicht lesbar: {fehler}",
    "pruefung": "Nachprüfung fehlgeschlagen ({was}) -- Original behalten",
    "fehler": "{fehler}",
    "abgebrochen": "abgebrochen",
    "text_ok": "Text auf {seiten} Seite(n) übertragen",
    "text_gedreht": "Seiten {seiten} übersprungen (gedreht/Lage verschieden)",
    "text_vorhanden": "Original hat bereits Text (Seiten {seiten}) -- nicht gedoppelt",
    "text_vorhanden_seiten": "Seiten mit eigenem Text ausgelassen: {seiten}",
    "kein_partner": "keine OCR-Datei gleichen Namens gefunden",
    "seitenzahl": "Seitenzahl verschieden ({a} / {b})",
    "kein_ocr_text": "OCR-Datei enthält keinen Text",
    "nichts_uebertragen": "keine Seite übertragen",
    "kopiert": "unverändert in den Zielordner kopiert",
}


def grund_text(schluessel: str, daten: dict | None = None) -> str:
    """DE: Deutschen Grundtext zusammensetzen. EN: build the German reason text."""
    vorlage = GRUENDE_DE.get(schluessel, schluessel)
    try:
        return vorlage.format(**(daten or {}))
    except (KeyError, IndexError):
        return vorlage


@dataclass
class Grund:
    """DE: Ein Grund (Schluessel + Werte). EN: one reason (key + values)."""
    schluessel: str
    daten: dict = field(default_factory=dict)

    def text(self) -> str:
        return grund_text(self.schluessel, self.daten)


@dataclass
class Ergebnis:
    """
    DE: Ergebnis fuer EINE Datei: Status, Groesse vorher/nachher (Bytes,
        nachher None = nichts geschrieben), Gruende, Ausgabepfad.
    EN: Result for ONE file: status, size before/after (bytes, after None =
        nothing written), reasons, output path.
    """
    datei: Path
    status: str
    vorher: int = 0
    nachher: int | None = None
    gruende: list[Grund] = field(default_factory=list)
    ausgabe: Path | None = None

    @property
    def ersparnis(self) -> int:
        """DE: Ersparte Bytes (negativ = gewachsen). EN: saved bytes (negative = grew)."""
        return 0 if self.nachher is None else self.vorher - self.nachher

    @property
    def ersparnis_prozent(self) -> float:
        return (self.ersparnis / self.vorher * 100) if self.vorher and self.nachher is not None else 0.0

    def grund_zeile(self) -> str:
        return "; ".join(g.text() for g in self.gruende)


class LaufAbgebrochen(Exception):
    """DE: Der Nutzer hat den Lauf abgebrochen. EN: the user cancelled the run."""


def pdfs_sammeln(ordner: Path, unterordner: bool, ausschliessen: list[Path] | None = None) -> list[Path]:
    """
    DE: Alle PDF-Dateien in `ordner` (sortiert), optional rekursiv. Versteckte
        Dateien (".…", z. B. macOS-"._"-Begleitdateien) und Ordner in
        `ausschliessen` (z. B. Ziel- oder Sicherungsordner, falls sie im
        Quellordner liegen) werden uebergangen.
    EN: All PDF files in `ordner` (sorted), optionally recursive. Hidden
        files (".…", e.g. macOS "._" companion files) and folders in
        `ausschliessen` (e.g. target or backup folder if they lie inside the
        source folder) are skipped.
    """
    ordner = Path(ordner)
    aus = [Path(a).resolve() for a in (ausschliessen or [])]
    ergebnis: list[Path] = []
    for wurzel, unter, dateien in os.walk(ordner):
        w = Path(wurzel)
        unter[:] = sorted(u for u in unter if not u.startswith(".")
                          and not any(_liegt_in((w / u).resolve(), a) for a in aus))
        for name in sorted(dateien):
            if name.startswith(".") or not name.lower().endswith(".pdf"):
                continue
            ergebnis.append(w / name)
        if not unterordner:
            break
    return ergebnis


def _liegt_in(pfad: Path, ordner: Path) -> bool:
    try:
        pfad.relative_to(ordner)
        return True
    except ValueError:
        return False


@dataclass
class Ausgabe:
    """
    DE: Wohin geschrieben wird. `zielordner` gesetzt: Ausgabe dorthin (relative
        Unterordner wie unter `quellwurzel`). Sonst: Original ersetzen, vorher
        Kopie nach `sicherungsordner` (ebenfalls mit relativen Unterordnern).
        `unveraendert_kopieren`: im Zielordner-Modus auch Dateien ablegen, die
        nicht verbessert wurden (vollstaendiger Zielordner).
    EN: Where to write. `zielordner` set: output there (relative subfolders as
        under `quellwurzel`). Otherwise: replace the original, copying it to
        `sicherungsordner` first (also with relative subfolders).
        `unveraendert_kopieren`: in target-folder mode, also place files that
        were not improved (complete target folder).
    """
    quellwurzel: Path
    zielordner: Path | None = None
    sicherungsordner: Path | None = None
    unveraendert_kopieren: bool = False

    def relativ(self, quelle: Path) -> Path:
        try:
            return Path(quelle).relative_to(self.quellwurzel)
        except ValueError:
            return Path(Path(quelle).name)

    def ziel_fuer(self, quelle: Path) -> Path:
        """DE: Endgueltiger Ausgabepfad. EN: final output path."""
        if self.zielordner is not None:
            return self.zielordner / self.relativ(quelle)
        return Path(quelle)

    def ablegen(self, quelle: Path, neue_datei: Path) -> Path:
        """
        DE: Fertige temporaere Datei `neue_datei` an ihr Ziel bringen. Beim
            Ersetzen wird das Original vorher in den Sicherungsordner kopiert
            (copy2, Zeitstempel bleiben). Danach erhaelt die Ausgabe das
            Aenderungs-/Zugriffsdatum des Originals. Atomar per os.replace
            ueber eine Zwischendatei im Zielordner.
        EN: Move the finished temporary file `neue_datei` to its target. When
            replacing, the original is first copied to the backup folder
            (copy2, timestamps kept). Afterwards the output gets the
            original's modification/access time. Atomic via os.replace
            through an intermediate file in the target folder.
        """
        quelle = Path(quelle)
        st = quelle.stat()
        ziel = self.ziel_fuer(quelle)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        if self.zielordner is None:
            if self.sicherungsordner is None:
                raise ValueError("Sicherungsordner fehlt / backup folder missing")
            sicherung = self.sicherungsordner / self.relativ(quelle)
            sicherung.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(quelle, sicherung)
        zwischen = ziel.with_name(f".{ziel.name}.pdfwz-tmp")
        shutil.copyfile(neue_datei, zwischen)
        # DE: Zugriffsrechte und Zeitstempel des Originals uebernehmen.
        # EN: take over the original's permissions and timestamps.
        try:
            os.chmod(zwischen, st.st_mode & 0o7777)
        except OSError:
            pass
        os.utime(zwischen, (st.st_atime, st.st_mtime))
        os.replace(zwischen, ziel)
        return ziel

    def unveraendert_ablegen(self, quelle: Path) -> Path | None:
        """DE: Nur im Zielordner-Modus mit `unveraendert_kopieren`: Original
            unveraendert dorthin kopieren. EN: only in target-folder mode with
            `unveraendert_kopieren`: copy the original there unchanged."""
        if self.zielordner is None or not self.unveraendert_kopieren:
            return None
        ziel = self.ziel_fuer(quelle)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(quelle, ziel)
        return ziel


def standard_sicherungsordner() -> Path:
    """
    DE: Vorgabe fuer Sicherungskopien beim Ersetzen: eigener Ordner je Lauf
        AUSSERHALB der bearbeiteten Ordner (damit z. B. ein Webserver-Abgleich
        die Sicherungen nicht mitnimmt): ~/PDF-Werkzeug-Sicherungen/<Zeit>.
    EN: Default for backup copies when replacing: own folder per run OUTSIDE
        the processed folders (so e.g. a web server sync doesn't pick the
        backups up): ~/PDF-Werkzeug-Sicherungen/<time>.
    """
    return Path.home() / "PDF-Werkzeug-Sicherungen" / time.strftime("%Y-%m-%d %H-%M-%S")


def temp_ordner() -> Path:
    """DE: Arbeitsordner fuer Zwischendateien. EN: work folder for temp files."""
    return Path(tempfile.mkdtemp(prefix="pdfwerkzeug_"))


def tsv_schreiben(pfad: Path, ergebnisse: list[Ergebnis], kopf: list[str] | None = None,
                  status_text: Callable[[str], str] | None = None,
                  grund_zeile: Callable[[Ergebnis], str] | None = None) -> None:
    """
    DE: Abschlussbericht als TSV (UTF-8, Tabulator, eine Zeile je Datei):
        Datei, vorher (Bytes), nachher (Bytes), Ersparnis (Bytes),
        Ersparnis (%), Status, Grund. Tabulatoren/Zeilenumbrueche in Feldern
        werden durch Leerzeichen ersetzt.
    EN: Final report as TSV (UTF-8, tab, one row per file): file, before
        (bytes), after (bytes), saving (bytes), saving (%), status, reason.
        Tabs/newlines inside fields are replaced by spaces.
    """
    kopf = kopf or ["Datei", "vorher (Bytes)", "nachher (Bytes)", "Ersparnis (Bytes)",
                    "Ersparnis (%)", "Status", "Grund"]
    status_text = status_text or (lambda s: s)
    grund_zeile = grund_zeile or (lambda e: e.grund_zeile())

    def sauber(x) -> str:
        return str(x).replace("\t", " ").replace("\r", " ").replace("\n", " ")

    zeilen = ["\t".join(kopf)]
    for e in ergebnisse:
        zeilen.append("\t".join(sauber(x) for x in (
            e.datei, e.vorher, "" if e.nachher is None else e.nachher,
            "" if e.nachher is None else e.ersparnis,
            "" if e.nachher is None else f"{e.ersparnis_prozent:.1f}",
            status_text(e.status), grund_zeile(e))))
    Path(pfad).write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def partner_finden(original: Path, quellwurzel: Path, ocr_wurzel: Path,
                   ocr_index: dict[str, list[Path]] | None = None) -> Path | None:
    """
    DE: Zur Originaldatei die OCR-Datei finden: zuerst gleicher relativer Pfad
        unter `ocr_wurzel`, sonst eine EINDEUTIGE Datei gleichen Namens
        irgendwo darunter (`ocr_index`: Name (klein) -> Pfade). Mehrdeutig ->
        None (lieber auslassen als falsch zuordnen).
    EN: Find the OCR file for an original: first the same relative path
        under `ocr_wurzel`, otherwise a UNIQUE file of the same name anywhere
        below (`ocr_index`: name (lower case) -> paths). Ambiguous -> None
        (better skip than pair wrongly).
    """
    try:
        rel = Path(original).relative_to(quellwurzel)
    except ValueError:
        rel = Path(Path(original).name)
    kandidat = Path(ocr_wurzel) / rel
    if kandidat.is_file():
        return kandidat
    if ocr_index is not None:
        treffer = ocr_index.get(Path(original).name.lower(), [])
        if len(treffer) == 1:
            return treffer[0]
    return None


def namensindex(dateien: list[Path]) -> dict[str, list[Path]]:
    """DE: Name (klein) -> Pfade. EN: name (lower case) -> paths."""
    index: dict[str, list[Path]] = {}
    for d in dateien:
        index.setdefault(d.name.lower(), []).append(d)
    return index
