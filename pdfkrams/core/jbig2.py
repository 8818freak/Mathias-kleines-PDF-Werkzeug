"""
DE: Anbindung an das externe Programm jbig2enc (Apache-2.0,
    https://github.com/agl/jbig2enc) fuer die VERLUSTFREIE JBIG2-Kodierung
    von 1-Bit-Bildern.

    Es wird ausschliesslich der "generic region"-Kodierer benutzt
    (Aufruf `jbig2 -p -d <datei>`, also OHNE `-s`). Der Symbol-/Textmodus
    (`-s`, auch mit `-r`) ist hier ausdruecklich verboten: er sucht aehnlich
    aussehende Zeichen und ersetzt sie durch EIN gemeinsames Muster -- genau
    das hat bei Xerox-Kopierern Ziffern vertauscht (6 statt 8). Generic
    region kodiert dagegen jedes Pixel arithmetisch und ist bitgenau
    umkehrbar. `-d` (TPGD, doppelte Zeilen ueberspringen) ist Teil des
    verlustfreien Generic-Verfahrens.

    jbig2enc ist kein Python-Paket. Gesucht wird es (in dieser Reihenfolge):
    Umgebungsvariable PDFKRAMS_JBIG2, im App-Paket mitgeliefert
    (PyInstaller-Ordner bzw. neben der exe), im Suchpfad, in den ueblichen
    Homebrew-Ordnern. Fehlt es, liefert `programm_finden()` None -- die
    Oberflaeche zeigt dann eine Meldung statt abzustuerzen.

EN: Bridge to the external program jbig2enc (Apache-2.0,
    https://github.com/agl/jbig2enc) for LOSSLESS JBIG2 encoding of 1-bit
    images.

    Only the "generic region" coder is used (`jbig2 -p -d <file>`, i.e.
    WITHOUT `-s`). Symbol/text mode (`-s`, also with `-r`) is explicitly
    forbidden here: it looks for similar-looking characters and replaces
    them with ONE shared pattern -- exactly what swapped digits on Xerox
    copiers (6 instead of 8). Generic region instead codes every pixel
    arithmetically and is bit-exactly reversible. `-d` (TPGD, skip
    duplicate lines) is part of the lossless generic procedure.

    jbig2enc is not a Python package. It is searched for (in this order):
    environment variable PDFKRAMS_JBIG2, bundled with the app (PyInstaller
    folder resp. next to the exe), the search path, the usual Homebrew
    folders. If missing, `programm_finden()` returns None -- the GUI then
    shows a message instead of crashing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROGRAMMNAME = "jbig2.exe" if sys.platform == "win32" else "jbig2"

# DE: Fester Aufruf -- NIE um "-s"/"--symbol-mode", "-r", "-t", "-w", "-a"
#     ergaenzen (verlustbehaftete Mustererkennung, siehe Moduldoku).
# EN: Fixed invocation -- NEVER add "-s"/"--symbol-mode", "-r", "-t", "-w",
#     "-a" (lossy pattern matching, see module docs).
_ARGUMENTE = ["-p", "-d"]
_VERBOTEN = {"-s", "--symbol-mode", "-r", "--refine", "-t", "-w", "-a", "--auto-thresh"}
assert not _VERBOTEN & set(_ARGUMENTE)


class Jbig2Fehler(RuntimeError):
    """DE: jbig2enc lief nicht oder lieferte nichts.
    EN: jbig2enc did not run or returned nothing."""


def _kandidaten() -> list[Path]:
    """DE: Moegliche Fundorte, wichtigste zuerst.
    EN: Possible locations, most important first."""
    liste: list[Path] = []
    umgebung = os.environ.get("PDFKRAMS_JBIG2")
    if umgebung:
        liste.append(Path(umgebung))
    # DE: Im App-Paket mitgeliefert (build_mac.sh/build_windows.bat legen es
    #     nach "jbig2enc/"). EN: Bundled with the app (build scripts put it
    #     into "jbig2enc/").
    basis = getattr(sys, "_MEIPASS", None)
    if basis:
        liste.append(Path(basis) / "jbig2enc" / PROGRAMMNAME)
    if getattr(sys, "frozen", False):
        liste.append(Path(sys.executable).resolve().parent / PROGRAMMNAME)
        liste.append(Path(sys.executable).resolve().parent / "jbig2enc" / PROGRAMMNAME)
    gefunden = shutil.which(PROGRAMMNAME)
    if gefunden:
        liste.append(Path(gefunden))
    # DE: Aus dem Finder gestartete Mac-Apps haben einen sehr kurzen PATH
    #     ohne Homebrew -- daher die ueblichen Ordner ausdruecklich.
    # EN: Mac apps started from Finder have a very short PATH without
    #     Homebrew -- hence the usual folders explicitly.
    if sys.platform == "darwin":
        liste += [Path("/opt/homebrew/bin/jbig2"), Path("/usr/local/bin/jbig2")]
    elif sys.platform.startswith("linux"):
        liste += [Path("/usr/bin/jbig2"), Path("/usr/local/bin/jbig2")]
    return liste


def programm_finden() -> Path | None:
    """DE: Pfad zu jbig2enc oder None, wenn es nicht gefunden wurde.
    EN: Path to jbig2enc, or None if it was not found."""
    for pfad in _kandidaten():
        try:
            if pfad.is_file() and os.access(pfad, os.X_OK):
                return pfad
        except OSError:
            continue
    return None


def _startoptionen() -> dict:
    """DE: Unter Windows kein Konsolenfenster aufblitzen lassen.
    EN: On Windows, don't flash a console window."""
    if sys.platform == "win32":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {}


def version(programm: Path) -> str:
    """DE: Versionszeile von jbig2enc (fuer Anzeige/Bericht), "" bei Fehler.
    EN: Version line of jbig2enc (for display/report), "" on error."""
    try:
        r = subprocess.run([str(programm), "-V"], capture_output=True, timeout=20, **_startoptionen())
    except (OSError, subprocess.SubprocessError):
        return ""
    text = (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines()
    return text[0] if text else ""


def generisch_kodieren(programm: Path, zeilen_bits: bytes, breite: int, hoehe: int,
                       arbeitsordner: Path | None = None) -> bytes:
    """
    DE: 1-Bit-Rohdaten (zeilenweise, je Zeile auf volle Bytes aufgefuellt,
        PDF-Konvention: Bit 1 = Abtastwert 1) verlustfrei als JBIG2 "generic
        region" kodieren und den PDF-fertigen Datenstrom (ohne Dateikopf,
        ohne Globals) liefern. Fuer den PDF-JBIG2Decode-Filter gilt: Pixel 1
        im JBIG2-Bild ergibt Abtastwert 0 -- daher wird hier invertiert in
        eine PBM-Datei geschrieben (PBM: 1 = schwarz = JBIG2-Pixel 1). Ob das
        Ergebnis bitgleich ist, prueft der Aufrufer (core/verlustfrei.py)
        nach dem Einsetzen durch Dekodieren und Vergleichen.
    EN: Losslessly encode 1-bit raw data (row by row, each row padded to
        full bytes, PDF convention: bit 1 = sample value 1) as a JBIG2
        "generic region" and return the PDF-ready data stream (no file
        header, no globals). For the PDF JBIG2Decode filter, pixel 1 in the
        JBIG2 image yields sample value 0 -- hence the data are written
        inverted into a PBM file (PBM: 1 = black = JBIG2 pixel 1). Whether
        the result is bit-identical is checked by the caller
        (core/verlustfrei.py) after insertion, by decoding and comparing.
    """
    zeilenbytes = (breite + 7) // 8
    if len(zeilen_bits) < zeilenbytes * hoehe:
        raise Jbig2Fehler("zu wenige Bilddaten / too little image data")
    roh = zeilen_bits[: zeilenbytes * hoehe]
    invertiert = bytes(b ^ 0xFF for b in roh) if len(roh) < 4096 else _invertieren(roh)
    with tempfile.TemporaryDirectory(prefix="pdfkrams_jbig2_", dir=arbeitsordner) as ordner:
        pbm = Path(ordner) / "seite.pbm"
        with open(pbm, "wb") as f:
            f.write(b"P4\n%d %d\n" % (breite, hoehe))
            f.write(invertiert)
        try:
            r = subprocess.run([str(programm), *_ARGUMENTE, str(pbm)], capture_output=True,
                               timeout=600, cwd=ordner, **_startoptionen())
        except (OSError, subprocess.SubprocessError) as exc:
            raise Jbig2Fehler(str(exc)) from exc
    if r.returncode != 0 or not r.stdout:
        raise Jbig2Fehler(r.stderr.decode("utf-8", "replace").strip()[:300] or f"Rueckgabewert {r.returncode}")
    return r.stdout


def _invertieren(daten: bytes) -> bytes:
    """DE: Alle Bits umkehren (schnell ueber numpy).
    EN: Flip all bits (fast via numpy)."""
    import numpy as np
    return np.bitwise_not(np.frombuffer(daten, dtype=np.uint8)).tobytes()
