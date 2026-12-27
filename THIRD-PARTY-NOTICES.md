# Third-party licenses / Drittanbieter-Lizenzen

**DE:** Diese Anwendung bündelt in ihren fertigen App-/exe-Builds (PyInstaller)
den Python-Interpreter und die folgenden Bibliotheken mit und verteilt sie unter
deren jeweiliger Lizenz. Die wichtigsten Punkte stehen darunter.

**EN:** This application bundles the Python interpreter and the following
libraries in its ready-made app/exe builds (PyInstaller) and redistributes them
under their respective licenses. The key points follow below.

| Component | Version | License | Project |
|---|---|---|---|
| PyMuPDF | 1.28.2 | **AGPL-3.0-only** (or commercial) | https://pymupdf.readthedocs.io/ |
| PySide6 / Essentials / Addons | 6.11.2 | **LGPL-3.0-only** (or GPL/commercial) | https://doc.qt.io/qtforpython/ |
| shiboken6 | 6.11.2 | **LGPL-3.0-only** | https://doc.qt.io/qtforpython/ |
| pikepdf | 10.13.0 | MPL-2.0 | https://github.com/pikepdf/pikepdf |
| Pillow | 12.3.0 | HPND (MIT-CMU) | https://python-pillow.github.io/ |
| NumPy | 2.5.3 | BSD-3-Clause | https://numpy.org/ |
| certifi | 2026.7.22 | MPL-2.0 | https://github.com/certifi/python-certifi |

Build tool (not bundled into the app): PyInstaller — GPL-2.0-or-later with a
bootloader exception that permits shipping the produced binaries under any
license.

## PyMuPDF – AGPL-3.0

**DE:** PyMuPDF steht unter der **AGPL-3.0**, nicht unter der GPL. Die GPLv3
erlaubt in **§13** ausdrücklich, ein GPLv3-Werk mit einem AGPLv3-Werk zu einem
kombinierten Gesamtwerk zu verbinden; für den AGPL-Teil gilt dann dessen §13
(Quelltext-Angebot bei Netzwerk-Nutzung). Diese Anwendung ist ein reines
Desktop-Programm ohne Netzwerkdienst, daher greift diese Zusatzpflicht praktisch
nicht. Der vollständige Quelltext dieser Anwendung ist ohnehin öffentlich. Wer
PyMuPDF ohne AGPL nutzen möchte, kann bei Artifex eine kommerzielle Lizenz
erwerben – das betrifft diese GPL-Anwendung nicht.

**EN:** PyMuPDF is licensed under the **AGPL-3.0**, not the GPL. GPLv3 **§13**
explicitly permits combining a GPLv3 work with an AGPLv3 work into a single
combined work; the AGPL's §13 (source offer on network use) then applies to the
AGPL part. This application is a pure desktop program with no network service,
so that extra obligation does not bite in practice, and the full source of this
application is public anyway. A commercial (non-AGPL) PyMuPDF license is
available from Artifex for those who need it – that does not affect this GPL
application.

## PySide6 / shiboken6 – LGPL-3.0

**DE:** Qt for Python (PySide6) und shiboken6 stehen unter der **LGPL-3.0**. Die
LGPL verlangt, dass Nutzer die Bibliothek durch eine eigene, veränderte Fassung
ersetzen können. In den fertigen Builds liegen PySide6/Qt als eigenständige,
austauschbare Shared Libraries im App-Paket; zusätzlich ist der komplette
Quelltext dieser Anwendung verfügbar, sodass sie sich mit einer anderen
PySide6-Fassung neu bauen lässt. Damit ist die LGPL-Pflicht erfüllt.

**EN:** Qt for Python (PySide6) and shiboken6 are licensed under the
**LGPL-3.0**. The LGPL requires that users be able to replace the library with
their own modified version. In the ready-made builds, PySide6/Qt ship as
separate, replaceable shared libraries inside the app bundle; additionally the
full source of this application is available, so it can be rebuilt against a
different PySide6 version. This satisfies the LGPL requirement.

## Texterkennung / Text recognition – MIT

**DE:** Für die Texterkennung mit Bordmitteln des Betriebssystems werden
plattformabhängig eingebunden: unter macOS **PyObjC** (`pyobjc-core`,
`pyobjc-framework-Cocoa/-Quartz/-CoreML/-Vision`, © Ronald Oussoren u. a.,
MIT-Lizenz), unter Windows **PyWinRT** (`winrt-runtime` und
`winrt-Windows.*`, © Microsoft Corporation und PyWinRT-Mitwirkende,
MIT-Lizenz). Die MIT-Lizenz ist mit der GPLv3 kombinierbar. Die eigentliche
Erkennung leisten Apple Vision bzw. Windows.Media.Ocr, die Bestandteil des
Betriebssystems sind und nicht mitgeliefert werden. Unter Linux wird ein
eventuell installiertes Tesseract (Apache-2.0) als eigenes Programm
aufgerufen, aber nicht mitgeliefert.

**EN:** For text recognition with the operating system's built-in means the
following are included per platform: on macOS **PyObjC** (`pyobjc-core`,
`pyobjc-framework-Cocoa/-Quartz/-CoreML/-Vision`, © Ronald Oussoren et al.,
MIT license), on Windows **PyWinRT** (`winrt-runtime` and `winrt-Windows.*`,
© Microsoft Corporation and PyWinRT contributors, MIT license). The MIT license
is compatible with the GPLv3. The actual recognition is done by Apple Vision
resp. Windows.Media.Ocr, which are part of the operating system and are not
bundled. On Linux an installed Tesseract (Apache-2.0), if present, is called as
a separate program but not bundled.

## MPL-2.0 / BSD / HPND

**DE:** pikepdf und certifi (MPL-2.0), NumPy (BSD-3-Clause) und Pillow (HPND)
sind mit der GPLv3 kombinierbar. Die vollständigen Lizenztexte liegen jeweils in
den installierten Paketen bzw. in den gebündelten Builds bei.

**EN:** pikepdf and certifi (MPL-2.0), NumPy (BSD-3-Clause) and Pillow (HPND) are
compatible with the GPLv3. The full license texts are included with each
installed package and in the bundled builds.

## jbig2enc – Apache-2.0 (seit / since 2.1)

**DE:** Das Werkzeug „Verlustfrei verkleinern (JBIG2)“ ruft das eigenständige
Programm **jbig2enc** (https://github.com/agl/jbig2enc, Apache-2.0) als
getrennten Prozess auf, ausschließlich im verlustfreien Modus „generic region“
(`jbig2 -p -d`). Die macOS-App bringt es mit, wenn es beim Bauen installiert war
(`build_mac.sh` → `jbig2enc_sammeln.py`, Ordner `jbig2enc/` im Bundle), zusammen
mit den Bibliotheken, die es braucht, und deren Lizenztexten in
`jbig2enc/LIZENZEN/`:

| Komponente / component | Lizenz / license |
|---|---|
| jbig2enc 0.32 | Apache-2.0 |
| Leptonica 1.87 | BSD-2-Clause |
| libpng | libpng License (PNG Reference Library License v2) |
| libjpeg-turbo | IJG License + BSD-3-Clause + zlib |
| giflib | MIT |
| libtiff | libtiff License (BSD-artig / BSD-like) |
| libwebp, libwebpmux, libsharpyuv | BSD-3-Clause |
| OpenJPEG | BSD-2-Clause |
| zstd | BSD-3-Clause (wahlweise / or GPL-2.0) |
| xz / liblzma | 0BSD |

Apache-2.0 ist mit der GPLv3 vereinbar; als eigener Prozess ist jbig2enc ohnehin
kein Teil des GPL-Programms. Ohne jbig2enc verkleinert das Werkzeug nur die
Struktur und zeigt einen Hinweis.

**Windows (seit / since 2.1.0):** Die exe enthält jbig2enc fest (Ordner
`jbig2enc/`, Lizenztexte in `jbig2enc/LICENSES/`, im Zip zusätzlich als Ordner
`jbig2enc-LICENSES/`). Herkunft: MSYS2, Zweig ucrt64, Paket
`mingw-w64-ucrt-x86_64-jbig2enc` 0.32-1, unverändert. Vor dem Bauen gehören
`jbig2.exe`, alle DLLs (mit `ntldd -R` ermitteln) und `LICENSES/` nach
`build/jbig2enc/`.

| Komponente / component (Windows) | Version | Lizenz / license |
|---|---|---|
| jbig2enc | 0.32 | Apache-2.0 |
| Leptonica | 1.87.0 | BSD-2-Clause |
| libpng | 1.6.59 | libpng License |
| libjpeg-turbo | 3.2.2 | IJG License + BSD-3-Clause + zlib |
| giflib | 6.1.3 | MIT |
| libtiff | 4.7.2 | libtiff License |
| libwebp, libwebpmux, libsharpyuv | 1.6.0 | BSD-3-Clause |
| OpenJPEG | 2.5.4 | BSD-2-Clause |
| zstd | 1.6.0 | BSD-3-Clause (wahlweise / or GPL-2.0) |
| liblzma (xz) | 5.8.5 | 0BSD |
| zlib | 1.4 | Zlib |
| libdeflate | 1.27 | MIT |
| JBIG-KIT (libjbig) | 2.2 | GPL-2.0-or-later |
| LERC | 4.3.1 | Apache-2.0 |
| libgcc, libstdc++ | 16.2.0 | GPL-3.0 mit / with GCC Runtime Library Exception 3.1 |
| winpthreads | 14.0.0 | MIT + BSD-3-Clause |

**Quelltext / corresponding source (GPL):** `libjbig-0.dll` (JBIG-KIT 2.2,
GPL-2.0-or-later, von libtiff eingebunden / pulled in by libtiff) verlangt die
Beigabe des Quelltexts. Die vollständigen Quelltexte genau der mitgelieferten
Versionen von JBIG-KIT, jbig2enc, Leptonica und libtiff liegen dem Release als
MSYS2-Quellpakete bei (Ordner `Quellen-Drittbibliotheken/` neben der exe bzw.
als Release-Datei auf GitHub): `mingw-w64-jbigkit-2.2-1.src.tar.zst`,
`mingw-w64-jbig2enc-0.32-1.src.tar.zst`, `mingw-w64-leptonica-1.87.0-2.src.tar.zst`,
`mingw-w64-libtiff-4.7.2-2.src.tar.zst` (Herkunft: https://repo.msys2.org/mingw/sources/).
Die gcc-Laufzeit steht unter der GCC Runtime Library Exception (keine
Quelltextpflicht); die übrigen Pakete sind BSD/MIT/Zlib/0BSD/Apache. Paketnamen
und Versionen aller DLLs: `jbig2enc/LICENSES/UEBERSICHT.txt`.
The Mac bundle contains no libjbig (checked with otool), so it only needs the
license texts in `jbig2enc/LIZENZEN/`.

**EN:** The "Lossless shrink (JBIG2)" tool calls the standalone program
**jbig2enc** (Apache-2.0) as a separate process, exclusively in the lossless
"generic region" mode (`jbig2 -p -d`). The macOS app bundles it if it was
installed at build time (folder `jbig2enc/` in the bundle), together with the
libraries it needs (table above) and their license texts in
`jbig2enc/LIZENZEN/`. Apache-2.0 is compatible with the GPLv3; as a separate
process jbig2enc is not part of the GPL program anyway. **Windows (since
2.1.0):** the exe includes jbig2enc from MSYS2 ucrt64 (table above, license
texts in `jbig2enc/LICENSES/`, also as folder `jbig2enc-LICENSES/` in the zip).

---

**DE:** Dieses Programm selbst steht unter der **GPL-3.0** – siehe `LICENSE`.
**EN:** This program itself is licensed under the **GPL-3.0** – see `LICENSE`.
