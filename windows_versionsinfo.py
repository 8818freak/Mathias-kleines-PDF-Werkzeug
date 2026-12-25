"""
DE: Erzeugt die Windows-Versionsressource (Datei > Eigenschaften > Details:
    Dateibeschreibung, Produktname, Datei-/Produktversion, Firma, Copyright,
    Originaldateiname) fuer PyInstaller (--version-file) aus pdfkrams/info.py
    -- wird von build_windows.bat vor jedem Bau aufgerufen, damit die Angaben
    nie von Hand gepflegt werden muessen.
EN: Generates the Windows version resource (File > Properties > Details:
    description, product name, file/product version, company, copyright,
    original file name) for PyInstaller (--version-file) from
    pdfkrams/info.py -- called by build_windows.bat before every build so
    the details never have to be maintained by hand.

Aufruf / usage:  python windows_versionsinfo.py [Zieldatei]
    (Vorgabe / default: build/versionsinfo.txt)
"""
from __future__ import annotations

import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

from pdfkrams import info  # noqa: E402

EXE_NAME = "Mathias kleines PDF-Werkzeug"


def versionstupel(version: str) -> tuple[int, int, int, int]:
    """DE: "2.0.0" -> (2, 0, 0, 0); Nicht-Ziffern werden ignoriert.
    EN: "2.0.0" -> (2, 0, 0, 0); non-digits are ignored."""
    teile = []
    for teil in version.split("."):
        ziffern = "".join(z for z in teil if z.isdigit())
        teile.append(int(ziffern or 0))
    return tuple((teile + [0, 0, 0, 0])[:4])  # type: ignore[return-value]


def versionsinfo_text() -> str:
    """DE: Inhalt der Versionsdatei (PyInstaller-VSVersionInfo-Syntax).
    EN: Content of the version file (PyInstaller VSVersionInfo syntax)."""
    v = versionstupel(info.VERSION)
    v_text = ".".join(str(z) for z in v)
    felder = [
        ("CompanyName", info.ANBIETER),
        ("FileDescription", EXE_NAME),
        ("FileVersion", v_text),
        ("InternalName", EXE_NAME),
        ("LegalCopyright", f"\u00a9 {info.COPYRIGHT_JAHR} Mathias Herbers (8818freak), GPL-3.0"),
        ("OriginalFilename", EXE_NAME + ".exe"),
        ("ProductName", EXE_NAME),
        ("ProductVersion", v_text),
        ("Comments", f"{info.PROGRAMMNAME} -- {info.WEBSITE}"),
    ]
    zeilen = ",\n".join(f"            StringStruct({k!r}, {w!r})" for k, w in felder)
    return f"""# -*- coding: utf-8 -*-
# DE: Automatisch erzeugt von windows_versionsinfo.py -- nicht von Hand aendern.
# EN: Generated automatically by windows_versionsinfo.py -- do not edit.
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={v},
    prodvers={v},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040704B0',
        [
{zeilen}
        ])
    ]),
    VarFileInfo([VarStruct('Translation', [0x0407, 1200])])
  ]
)
"""


def main() -> None:
    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else HIER / "build" / "versionsinfo.txt"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(versionsinfo_text(), encoding="utf-8")
    print(f"Versionsinfo {info.VERSION} -> {ziel}")


if __name__ == "__main__":
    main()
