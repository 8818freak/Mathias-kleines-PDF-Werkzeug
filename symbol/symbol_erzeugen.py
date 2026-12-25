"""
DE: Erzeugt das Programmsymbol nach der gemeinsamen Gestaltungslinie
    (symbol/gestaltung.py, Kopie aus ~/Softwareentwicklung/Gemeinsame-Grafik):
    Entwurf D1: abgerundeter Rahmen wie das Favicon, Punktreihe des
    Schriftzugs, Telefonhoerer (Vektor, nach dem Favicon nachgezeichnet) und
    rotes PDF-Blatt rechts unten. Jede Groesse wird eigens gezeichnet (bis
    32 px kraeftigerer Hoerer ohne Punktreihe, 16 px ohne Text).
    Ergebnis:
      - pdfkrams/logo/programmsymbol.png (1024 px, Fenstersymbol zur Laufzeit)
      - symbol/Programmsymbol.icns (macOS-Bundle, 16..1024)
      - symbol/Programmsymbol.ico (Windows-exe, 16..256)
      - symbol/Kopf_Anleitung.png (Kopf der Handbuch-PDFs: Symbol + Schriftzug)
    Aufruf: .venv/bin/python symbol/symbol_erzeugen.py (aus app/).
EN: Builds the program icon following the shared design line
    (symbol/gestaltung.py, copy from ~/Softwareentwicklung/Gemeinsame-Grafik):
    draft D1: rounded frame like the favicon, dot row of the lettering,
    telephone handset (vector, traced from the favicon) and a red PDF sheet
    bottom right. Every size is drawn separately (up to 32 px stronger
    handset without dot row, 16 px without text). Output:
      - pdfkrams/logo/programmsymbol.png (1024 px, runtime window icon)
      - symbol/Programmsymbol.icns (macOS bundle, 16..1024)
      - symbol/Programmsymbol.ico (Windows exe, 16..256)
      - symbol/Kopf_Anleitung.png (header of the manual PDFs: icon + lettering)
    Run: .venv/bin/python symbol/symbol_erzeugen.py (from app/).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gestaltung import kopfbild, rahmen_symbol  # noqa: E402


def dokument_symbol(n: int):
    """DE: Gewaehltes Symbol (Entwurf D1, 25.12.2026). EN: chosen icon (draft D1)."""
    return rahmen_symbol(n, variante="D1")

APP = Path(__file__).resolve().parent.parent
PNG = APP / "pdfkrams" / "logo" / "programmsymbol.png"
ICNS = APP / "symbol" / "Programmsymbol.icns"
ICO = APP / "symbol" / "Programmsymbol.ico"
KOPF = APP / "symbol" / "Kopf_Anleitung.png"


def main() -> int:
    gross = dokument_symbol(1024)
    gross.save(PNG)
    # DE: ICO mit eigens gezeichneten Groessen. EN: ICO with per-size drawings.
    ico_groessen = (16, 24, 32, 48, 64, 128, 256)
    bilder = [dokument_symbol(g) for g in ico_groessen]
    bilder[-1].save(ICO, sizes=[(g, g) for g in ico_groessen], append_images=bilder[:-1])
    kopfbild(dokument_symbol(512), hoehe=240).save(KOPF)
    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            satz = Path(tmp) / "Programmsymbol.iconset"
            satz.mkdir()
            for basis in (16, 32, 128, 256, 512):
                dokument_symbol(basis).save(satz / f"icon_{basis}x{basis}.png")
                dokument_symbol(basis * 2).save(satz / f"icon_{basis}x{basis}@2x.png")
            subprocess.run(["iconutil", "-c", "icns", "-o", str(ICNS), str(satz)], check=True)
    print(f"Geschrieben: {PNG}, {ICO}, {KOPF}" + (f", {ICNS}" if ICNS.exists() else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
