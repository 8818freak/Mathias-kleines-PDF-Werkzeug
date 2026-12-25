"""
DE: Erzeugt das Programmsymbol aus dem Telefonanleitungen.de-Logo
    (pdfkrams/logo/telefonanleitungen.png): Hoererbild + "PDF" auf einer
    abgerundeten Flaeche. Ergebnis:
      - pdfkrams/logo/programmsymbol.png (1024 px, Fenstersymbol zur Laufzeit)
      - symbol/Programmsymbol.icns (macOS-Bundle, alle Groessen bis 1024)
      - symbol/Programmsymbol.ico (Windows-exe)
    Aufruf: .venv/bin/python symbol/symbol_erzeugen.py (aus app/).
    Grund: ohne eigenes Symbol nahm PyInstaller sein Standardsymbol, das im
    Befehl-Tab-Umschalter nicht (bzw. nur als Python-Diskette) erschien.
EN: Builds the program icon from the Telefonanleitungen.de logo
    (pdfkrams/logo/telefonanleitungen.png): handset picture + "PDF" on a
    rounded tile. Output:
      - pdfkrams/logo/programmsymbol.png (1024 px, runtime window icon)
      - symbol/Programmsymbol.icns (macOS bundle, all sizes up to 1024)
      - symbol/Programmsymbol.ico (Windows exe)
    Run: .venv/bin/python symbol/symbol_erzeugen.py (from app/).
    Reason: without an own icon PyInstaller used its default icon, which did
    not show (or only as the Python floppy) in the Cmd-Tab switcher.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

APP = Path(__file__).resolve().parent.parent
LOGO = APP / "pdfkrams" / "logo" / "telefonanleitungen.png"
PNG = APP / "pdfkrams" / "logo" / "programmsymbol.png"
ICNS = APP / "symbol" / "Programmsymbol.icns"
ICO = APP / "symbol" / "Programmsymbol.ico"

GROESSE = 1024


def _schrift(punkte: int) -> ImageFont.FreeTypeFont:
    """DE: Fette Systemschrift suchen (Mac/Windows/Linux), sonst Standard.
    EN: Look for a bold system font (Mac/Windows/Linux), else default."""
    for kandidat in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(kandidat).exists():
            return ImageFont.truetype(kandidat, punkte)
    return ImageFont.load_default()


def symbol() -> Image.Image:
    """DE: Das 1024er-Symbol zeichnen (macOS-Raster: 824er Flaeche mit Rand).
    EN: Draw the 1024 icon (macOS grid: 824 tile with margin)."""
    bild = Image.new("RGBA", (GROESSE, GROESSE), (0, 0, 0, 0))
    zeichnen = ImageDraw.Draw(bild)
    rand = 100
    flaeche = (rand, rand, GROESSE - rand, GROESSE - rand)
    zeichnen.rounded_rectangle(flaeche, radius=185, fill=(250, 250, 247, 255),
                               outline=(70, 120, 170, 255), width=14)

    # DE: Hoerer aus dem Logo ausschneiden, Weiss transparent machen.
    # EN: Cut the handset out of the logo, make white transparent.
    logo = Image.open(LOGO).convert("RGBA")
    hoerer = logo.crop((120, 280, 790, 560))
    # DE: Den Schriftzug-Anfang ("Sammler-") rechts unten im Ausschnitt weiss
    #     uebermalen -- nur der Hoerer soll bleiben.
    # EN: Paint over the lettering start ("Sammler-") at the bottom right of
    #     the crop -- only the handset should remain.
    ImageDraw.Draw(hoerer).rectangle((260, 175, hoerer.width, hoerer.height), fill=(255, 255, 255, 255))
    pixel = [
        (r, g, b, 0) if min(r, g, b) > 200 else (r, g, b, a)
        for (r, g, b, a) in (hoerer.get_flattened_data() if hasattr(hoerer, 'get_flattened_data') else hoerer.getdata())
    ]
    hoerer.putdata(pixel)
    breite = 700
    hoehe = round(hoerer.height * breite / hoerer.width)
    hoerer = hoerer.resize((breite, hoehe), Image.LANCZOS)
    bild.alpha_composite(hoerer, ((GROESSE - breite) // 2, 190))

    # DE: Grosses "PDF" darunter.
    # EN: Large "PDF" below.
    schrift = _schrift(300)
    text = "PDF"
    kasten = zeichnen.textbbox((0, 0), text, font=schrift)
    x = (GROESSE - (kasten[2] - kasten[0])) // 2 - kasten[0]
    zeichnen.text((x, 520), text, font=schrift, fill=(200, 45, 35, 255))
    return bild


def main() -> int:
    bild = symbol()
    bild.save(PNG)
    bild.save(ICO, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            satz = Path(tmp) / "Programmsymbol.iconset"
            satz.mkdir()
            for basis in (16, 32, 128, 256, 512):
                bild.resize((basis, basis), Image.LANCZOS).save(satz / f"icon_{basis}x{basis}.png")
                bild.resize((basis * 2, basis * 2), Image.LANCZOS).save(satz / f"icon_{basis}x{basis}@2x.png")
            subprocess.run(["iconutil", "-c", "icns", "-o", str(ICNS), str(satz)], check=True)
    print(f"Geschrieben: {PNG}, {ICO}" + (f", {ICNS}" if ICNS.exists() else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
