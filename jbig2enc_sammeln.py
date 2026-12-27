"""jbig2enc samt Bibliotheken fuer das Mac-Bundle einsammeln.
Collect jbig2enc with its libraries for the Mac bundle.

DE: Kopiert das installierte Programm ``jbig2`` (z. B. aus Homebrew) und alle
    Nicht-System-Bibliotheken, von denen es (rekursiv) abhaengt, in einen
    Ordner, schreibt die Verweise auf ``@loader_path`` um und signiert alles
    ad hoc neu (build_mac.sh signiert die fertige App danach ohnehin erneut).
    Ergebnis: ein Ordner, der ohne Homebrew lauffaehig ist und per
    ``--add-binary``/``--add-data`` nach ``jbig2enc/`` ins Bundle kommt
    (dort sucht ``pdfkrams/core/jbig2.py`` zuerst). Lizenz: jbig2enc
    Apache-2.0, Leptonica BSD-2-Clause, siehe THIRD-PARTY-NOTICES.md.
EN: Copies the installed ``jbig2`` program (e.g. from Homebrew) and every
    non-system library it depends on (recursively) into one folder, rewrites
    the references to ``@loader_path`` and re-signs everything ad hoc
    (build_mac.sh signs the finished app again anyway). Result: a folder that
    runs without Homebrew and goes into the bundle under ``jbig2enc/``
    (where ``pdfkrams/core/jbig2.py`` looks first).

Aufruf / usage: python jbig2enc_sammeln.py <zielordner>   (Exit 2 = jbig2 fehlt / missing)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

# DE: Bibliotheken unter diesen Praefixen bringt macOS selbst mit.
# EN: libraries under these prefixes ship with macOS itself.
_SYSTEM = ("/usr/lib/", "/System/")


def _abhaengigkeiten(datei: Path) -> list[str]:
    """DE: Verweise laut ``otool -L`` (ohne eigene ID). EN: references per otool -L (without own id)."""
    zeilen = subprocess.run(["otool", "-L", str(datei)], capture_output=True, text=True,
                            check=True).stdout.splitlines()[1:]
    eigene_id = subprocess.run(["otool", "-D", str(datei)], capture_output=True, text=True).stdout.splitlines()
    eigene_id = eigene_id[1].strip() if len(eigene_id) > 1 else None
    pfade = [z.strip().split(" (")[0] for z in zeilen if z.strip()]
    return [p for p in pfade if p != eigene_id]


def _aufloesen(verweis: str, von: Path) -> Path | None:
    """DE: Verweis in echten Pfad aufloesen (@loader_path/@rpath einfach behandelt).
    EN: resolve a reference to a real path (@loader_path/@rpath handled simply)."""
    if verweis.startswith(_SYSTEM):
        return None
    if verweis.startswith("@loader_path/") or verweis.startswith("@rpath/"):
        kandidat = von.parent / verweis.split("/", 1)[1]
        return kandidat.resolve() if kandidat.exists() else None
    p = Path(verweis)
    return p.resolve() if p.exists() else None


_LIZENZ_MUSTER = ("COPYING*", "LICENSE*", "NOTICE*")


def lizenzen_kopieren(ziel: Path, originale: list[Path]) -> None:
    """DE: Lizenztexte der Herkunftspakete (Homebrew-Keg: <Cellar>/<name>/<version>/) nach
        ``ziel/LIZENZEN`` kopieren; fehlt eine Datei (Leptonica), den Lizenzkopf aus
        ``allheaders.h`` nehmen. Fehlt ganz etwas, nur eine Warnung.
    EN: copy the license texts of the source packages (Homebrew keg) into ``ziel/LIZENZEN``;
        if a file is missing (Leptonica), take the license header from ``allheaders.h``.
        If something is missing entirely, only warn."""
    lizenzordner = ziel / "LIZENZEN"
    lizenzordner.mkdir(exist_ok=True)
    gesehen = set()
    for original in originale:
        teile = original.parts
        if "Cellar" not in teile:
            print(f"Warnung: Herkunft unbekannt, Lizenz bitte von Hand beilegen: {original}")
            continue
        i = teile.index("Cellar")
        keg = Path(*teile[: i + 3])
        name = teile[i + 1]
        if name in gesehen:
            continue
        gesehen.add(name)
        funde = [f for muster in _LIZENZ_MUSTER for f in keg.glob(muster) if f.is_file()]
        for f in funde:
            shutil.copy2(f, lizenzordner / f"{name}-{f.name}")
        if not funde:
            kopf = keg / "include" / name / "allheaders.h"
            if kopf.exists():
                text = kopf.read_text(encoding="utf-8", errors="replace")
                anfang, ende = text.find("/*"), text.find("*/")
                (lizenzordner / f"{name}-LICENSE.txt").write_text(text[anfang:ende + 2] + "\n", encoding="utf-8")
            else:
                print(f"Warnung: keine Lizenzdatei fuer {name} gefunden")


def sammeln(ziel: Path, programm: Path) -> list[Path]:
    """DE: Programm + Bibliotheken nach ``ziel`` kopieren und umschreiben; liefert die Dateien.
    EN: copy program + libraries into ``ziel`` and rewrite them; returns the files."""
    ziel.mkdir(parents=True, exist_ok=True)
    haupt = ziel / "jbig2"
    shutil.copy2(programm.resolve(), haupt)
    os.chmod(haupt, 0o755)
    offen, erledigt, kopien = [(haupt, programm.resolve())], set(), [haupt]
    herkunft: list[str] = []
    while offen:
        kopie, original = offen.pop()
        for verweis in _abhaengigkeiten(kopie):
            echt = _aufloesen(verweis, original)
            if echt is None:
                if not verweis.startswith(_SYSTEM):
                    raise SystemExit(f"Bibliothek nicht gefunden / library not found: {verweis}")
                continue
            name = Path(verweis).name
            neu = ziel / name
            if name not in erledigt:
                erledigt.add(name)
                shutil.copy2(echt, neu)
                herkunft.append(str(echt))
                os.chmod(neu, 0o755)
                subprocess.run(["install_name_tool", "-id", f"@loader_path/{name}", str(neu)],
                               check=True, capture_output=True)
                kopien.append(neu)
                offen.append((neu, echt))
            subprocess.run(["install_name_tool", "-change", verweis, f"@loader_path/{name}", str(kopie)],
                           check=True, capture_output=True)
    for datei in kopien:
        subprocess.run(["codesign", "--force", "--sign", "-", str(datei)], check=True, capture_output=True)
    lizenzen_kopieren(ziel, [programm.resolve()] + [Path(o) for o in herkunft])
    # DE: Kontrolle: nur noch @loader_path oder System. EN: check: only @loader_path or system left.
    for datei in kopien:
        for verweis in _abhaengigkeiten(datei):
            if not (verweis.startswith("@loader_path/") or verweis.startswith(_SYSTEM)):
                raise SystemExit(f"{datei.name}: Verweis nicht umgeschrieben / not rewritten: {verweis}")
    return kopien


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    programm = shutil.which("jbig2") or next(
        (p for p in ("/opt/homebrew/bin/jbig2", "/usr/local/bin/jbig2") if Path(p).exists()), None)
    if not programm:
        print("jbig2enc nicht gefunden (brew install jbig2enc) / not found")
        return 2
    ziel = Path(sys.argv[1])
    if ziel.exists():
        shutil.rmtree(ziel)
    dateien = sammeln(ziel, Path(programm))
    print(f"{len(dateien)} Dateien nach {ziel}: " + ", ".join(d.name for d in dateien))
    return 0


if __name__ == "__main__":
    sys.exit(main())
