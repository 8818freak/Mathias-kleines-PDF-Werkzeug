# Mathias' kleines PDF-Werkzeug

**English** | [Deutsch](README.de.md)

A graphical tool for post-processing scanned documents -- for macOS and
Windows, with no additional software to install. (The name means "Mathias'
little PDF tool".)

Provided free of charge by [Telefonanleitungen.de](https://www.telefonanleitungen.de).

![Screenshot](docs/screenshot.png)

## Ideal input for OCR

Because this tool straightens scans non-destructively, crops black borders,
restores the order of scrambled booklet spreads and cleans up text/line pages
-- **without changing the scans' native resolution** -- it works well as a
preparation step before optical character recognition (OCR). Since version
2.0, a simple text recognition is also built in (tool "Text recognition
(OCR)") -- it uses the operating system's own means: Apple Vision on macOS,
Windows OCR on Windows, Tesseract on Linux if installed. For demanding
originals, dedicated software (e.g. ABBYY FineReader) remains the better
choice; this program provides cleanly aligned, correctly cropped images at
unchanged resolution for it.

![Straightening a page with the mouse](docs/pdf-werkzeug-drehen.gif)

*Straightening with a colored spirit level: drag freely with the mouse or
fine-tune in 0.1° steps with the arrow keys -- the native resolution stays
untouched.*

## What it does

Shows PDFs in a built-in viewer exactly as they would be saved (also as a
separate window on a second monitor), combines pages from different files
into one PDF, straightens crooked scans, splits multiple pages out of a
single scan, conversely merges several parts (e.g. A4 scans of an A1
drawing) into one large page, automatically puts scanned saddle-stitch
booklet spreads back into the correct reading order, reorders a scrambled
page sequence, brings pages to an exact DIN format or size in mm (including
automatically cropping black scan borders), truly and permanently redacts
text and images, prints page numbers and stamps, makes scans searchable
with the operating system's text recognition, turns a printed table of
contents into bookmarks and links, records archive details (device,
document type, version, languages, issue date …) and builds consistent
file names from them, edits the document properties like Acrobat does
(including encryption), breaks a PDF apart into individual image files,
and substantially shrinks the file size of large scans. All in one app, no internet connection and no
additional software required.

![PDF viewer](docs/pdf-werkzeug-betrachter.jpg)

*"PDF viewer": the first tool shows the pages with all edits applied, with a
bookmarks pane, zoom and text search (matches highlighted in yellow) -- also
available as a separate window that redraws every change live. (Screenshots
show the German user interface; English is available in Preferences.)*

![Normalize page size](docs/pdf-werkzeug-seitenmass.jpg)

*"Normalize page size": exact DIN/US/custom size with automatic detection and
cropping of black scan borders.*

![Combine pages](docs/pdf-werkzeug-zusammenfuegen.jpg)

*"Combine pages": several part-scans of a large original (e.g. a schematic)
edge-to-edge into one page, with per-part fine rotation and edge crop.*

![Split pages](docs/pdf-werkzeug-teilen.gif)

*"Split pages": place cut lines with the mouse and separate a scanned spread
into individual pages -- columns and rows form an arbitrary grid.*

## Features

The tools in the order they are listed in the program (Cmd-1 through Cmd-9
jump straight to the first nine):

- **PDF viewer** (new in 1.15) -- a normal PDF viewer as the first tool,
  showing the pages of the shared file list exactly as they would be saved
  (including rotation, mirroring, redactions and planned cut lines in red):
  paging, jump to page number, zoom (whole page, page width, percent,
  Cmd +/-, Cmd+scroll, pinch-to-zoom), bookmarks pane and text search with
  highlighted matches. Also available as a separate, non-modal window
  (View > "PDF viewer in separate window", Cmd-Option-B), e.g. for a
  second monitor -- it stays open and redraws every edit live while you
  keep working in the main window. "Follow list" keeps the viewer and the
  file list on the same page.
  Since 2.0: select an area with the mouse and right-click to copy its
  text or take it over into a metadata field -- for scans without a text
  layer, the area is read with the system's text recognition.
- **Create PDF** -- combine PDF/JPG/BMP/TIF(F) files (including multi-page
  TIFFs) into one PDF. Also take out just the marked pages into their own
  new file (copied or moved). Saving an opened PDF preserves its
  bookmarks, page labels and document properties.
- **Rotate pages** -- rotate pages freehand by dragging, or by 90°/180°,
  mirror, or alternate rotation for scanned spreads; skew can also be
  suggested automatically via text-line detection, since 2.0 also the
  orientation (upside down/sideways; blank pages by their neighbours,
  suggestion with a question). The color of the
  reference lines (spirit level) is freely selectable -- handy for colored
  originals where the default color is hard to make out.
- **Split pages** -- split a page into an arbitrary row × column grid, drag
  the cut lines by hand, with automatic alignment to quiet image areas.
  New in 2.0: **imposition** -- assign each part of an imposed sheet its
  logical page number, save the layout as a template, check the reading
  order and split and sort all sheets in one go.
- **Split booklet pages and reorder** -- automatically reorder scanned
  saddle-stitch booklet spreads into the correct page sequence (including
  overwide cover/foldout pages).
- **Combine pages** -- combine several parts (e.g. A4 scans of a large
  drawing) into one page: grid layout, freely draggable, per-part fine
  rotation and edge crop.
- **Crop pages** -- crop pages on all four edges by a freely chosen amount
  (e.g. to remove a punch-hole strip or binding margin), with draggable
  lines in the preview and a live display of the resulting size including
  a format suggestion. New in 2.0: **detect borders automatically** --
  separates the content from a black, white or mixed scanner background
  with a 0--3 mm safety margin, as a suggestion in the margin fields,
  optionally straightening the skew and detecting each page individually.
- **Change page order** -- rearrange a scrambled page sequence by
  assigning target numbers, plus automatic sorting by capture date. Also
  includes a dialog that sequentially renames files on disk (sorted by
  date or name), optionally with a date appended (creation/capture date,
  modification date or -- new in 2.0 -- the PDF's oldest creation date) in
  a freely selectable format, or -- new in 2.0 -- named by the **name
  builder** from each PDF's own archive details; with a live preview, the
  files' own timestamps stay unchanged.
- **Name pages** -- assigns PDF-native page labels (like in Acrobat's page
  navigator), independent of the actual sheet order -- e.g. cover pages
  in roman numerals before and after a book block numbered in arabic
  numerals.
- **Page numbers and stamps** (new in 2.0) -- click into the preview to
  print a page number or stamp text ("12", "Page 12", "- 12 -",
  "Page 12 of 40", Roman, custom text with placeholders) onto a range of
  pages; font, size, colour, start number, mirrored on even pages. Written
  as real, searchable vector text.
- **Image cleanup** -- for scanned black-and-white/text originals:
  binarizing (threshold, optionally auto-suggested via Otsu's method) and
  despeckling (removing small dark specks/dust), both steps
  independently toggleable, with a live preview.
- **Remove pages** -- manually delete marked pages right away, or search
  automatically for likely blank pages (typical with automated ADF
  scanning), shown as suggestions to deselect instead of deleting
  automatically.
- **Normalize page size** -- normalize pages to an exact DIN A format, a
  US format (Letter, Legal, …), or a free size (millimeters or inches,
  switchable in Preferences); black scan borders are automatically
  detected and cropped, including a per-page size suggestion. Automatic
  mode: detects each page's nearest format on its own and normalizes it
  accordingly -- handy for documents with e.g. an A3 cover before A4
  inner pages, in a single pass.
- **Set bookmarks** -- for booklets/books, optionally give each page a
  chapter or sub-chapter title -- automatically becomes a bookmark/table
  of contents in the PDF file when saving.
- **Text recognition (OCR)** (new in 2.0) -- adds an invisible text layer
  to scanned pages using the operating system's built-in means (Apple
  Vision on macOS, Windows OCR on Windows, Tesseract on Linux if
  installed), so they become searchable and copyable. Pages with visible
  text are skipped.
- **Table of contents editor** (new in 2.0) -- detects printed tables of contents
  (also on plain scans via text recognition), maps the printed page
  numbers to the PDF pages and creates bookmarks and/or clickable links on
  the contents pages; all entries editable in a table.
- **Redact text and images** -- permanently obscure any number of areas on
  a page (freely drawn, movable rectangles), with a selectable color and a
  button to transfer them onto further pages. Since 1.15 this is true PDF
  redaction: text under the rectangles is deleted from the file, image
  pixels underneath are overwritten, and the rest of the page stays
  text/vector and therefore searchable; if something can't be removed
  safely (or the page is freely rotated/mirrored), the page is rasterized
  for safety. Leftovers of the unredacted original image are removed from
  the file.
- **Split PDF into images and PDFs** -- export as individually numbered
  image or PDF files or as one multi-page TIFF. Also take out just the
  marked pages as their own, still multi-page PDF file (copied or moved),
  instead of breaking them up into single pages.
- **Shrink PDF & PDF/A** -- substantially shrink file size via JPEG
  encoding (detects already efficiently compressed black-and-white pages
  and leaves them untouched), lossless structural compression, and
  PDF/A-2b marking for archival. Each of the three functions also
  available as a batch variant for several, completely independent files
  at once.
- **Lossless shrink (JBIG2)** (new in 2.1) -- makes existing PDF files
  smaller without any loss of quality: black-and-white scans (CCITT,
  Flate/LZW at 1 bit per pixel) are repacked bit-exactly to JBIG2 --
  exclusively with the lossless "generic region" procedure, never in
  symbol/text mode with character pattern matching. Every image is
  verified (pixel by pixel), JPEG/colour/grey stay untouched, the result is
  only taken over if the file gets smaller. For one file or whole folders
  (with subfolders), output into a target folder or replace originals with
  backup, final report as a table and TSV. Needs the free program jbig2enc
  (see system requirements).
- **Transfer text layer** (new in 2.1) -- puts the invisible text of an OCR
  version (e.g. ABBYY FineReader) onto the unchanged pages of the original
  scan; the page images stay byte for byte. For one pair of files or two
  folders (paired by the same file name); rotated pages are skipped and
  reported, existing text is not doubled.
- **Repair & unlock PDF** -- three separate functions: repair a damaged
  PDF file that can no longer be opened (several methods in turn, every
  result strictly checked, honest report of what was rescued); remove a file's password
  protection when the password is known; or recover a forgotten password
  (dictionary attack or brute force by character type and length, with a
  time estimate and a cancel button).
- **Password protection** -- four separate functions with shared
  encryption settings (RC4/AES, permissions password, permissions):
  protect a single file, encrypt an entire folder including subfolders,
  encrypt files from a CSV list, and an exportable log of passwords that
  have been set.
- **Edit metadata** -- document-wide PDF metadata (title, author,
  provider, keywords) instead of per page, and since 2.0 the **archive
  details** device, parent product and extension (each with its own
  version, all optional), document type, language(s)
  (detectable from the text layer), issue date (oldest date from the PDF
  on request), revision, manufacturer and brand -- stored
  in the Info dictionary and XMP. They are the building blocks of the
  **name builder**, which assembles the file name on "Save As" (e.g.
  `Tiptel 195 Bedienungsanleitung V 2.1 DE EN 1998-05.pdf` with the built-in
  "Telefonanleitungen-Archiv" preset); several named presets, freely
  selectable date format, can be switched off.
- **Document properties** (new in 1.15) -- view and edit everything
  Acrobat shows under File > Document Properties (Cmd-D), in the same
  tabs: Description (title, author, subject, keywords, creation/
  modification date, application, plus PDF version, page size, file size
  and more), Security (encryption and permissions), Fonts, Initial View
  (navigation tab, page layout incl. two-up with/without a separate cover
  page, magnification, start page, window options; when combining, the
  first file's values apply, the built-in viewer follows the page layout), Custom (your own Info fields) and Advanced (language, base
  URL, reading direction, fast web view/linearized, print presets: page
  scaling, duplex, paper source, number of copies). Since 2.0 the Security
  tab is editable: encrypt on saving (method, open and permissions
  password, permissions) or remove the encryption. Also reachable via the
  File menu resp. Cmd-D (Ctrl-D); the XMP metadata is kept in sync, and
  opening a single PDF takes over its existing properties.

![Edit metadata with archive details](docs/pdf-werkzeug-archivangaben.jpg)

*"Edit metadata": the archive details and the file name formed from them.*

![Name builder](docs/pdf-werkzeug-namensbaukasten.jpg)

*The name builder before "Save As": choose name parts, order them by digit,
prefix and separator per part, named presets.*

![Page numbers and stamps](docs/pdf-werkzeug-stempel.jpg)

*"Page numbers and stamps": click where the number should go.*

![Text recognition](docs/pdf-werkzeug-texterkennung.jpg)

*"Text recognition (OCR)" with the operating system's built-in means.*

![Table of contents editor](docs/pdf-werkzeug-verzeichnis.jpg)

*"Table of contents editor": a printed table of contents becomes bookmarks and links.*

![Crop with automatic border detection](docs/pdf-werkzeug-zuschneiden-autorand.jpg)

*"Crop pages" with "Detect margins automatically" on a scan with a dark
scanner background.*

![Document properties](docs/pdf-werkzeug-dokumenteigenschaften.jpg)

*"Document properties": the same tabs as Acrobat's Cmd-D dialog, for viewing and
editing.*

![Split booklet pages and reorder](docs/pdf-werkzeug-heftseiten.gif)

*"Split booklet pages and reorder": one click turns the double-page scans of a
stapled booklet into single pages in the correct reading order --
automatically, with no manual dragging.*

![Renaming files with a date](docs/pdf-werkzeug-umbenennen-datum.jpg)

*Renaming files on disk with an appended " YY-MM" date and a live preview.*

All tools operate on the same shared file list -- load once, work through
several tools one after another without exporting in between. Pages can
also be reordered directly by dragging them in the overview (or via
"Reverse order" in the Edit menu), plus: a native menu with Close file/
Save/Save As/Undo/Redo (asks for confirmation on unsaved changes), drag &
drop insertion of new files at a specific spot in the file list, a
searchable user manual built right into the app (Help menu resp.
Cmd+?/F1), and progress indicators for every longer-running operation.
macOS also remembers that the program can open PDF and image files
(Finder's "Open With" menu) -- correspondingly via the registry on
Windows.

In every tool, the page currently being edited is marked clearly in the
file list (orange frame, corner triangle, bold text), and the marking stays
after "Apply" and undo. After editing a page, the list can advance by
itself -- per tool to the next, the previous or the next marked page, or
not at all (Preferences). Success and info messages appear as short
notifications at the bottom of the window instead of message boxes that
need clicking away. All zoomable views support pinch-to-zoom on the
trackpad. Tagged PDFs (accessibility structure) keep their structure on
saving for pages taken over unchanged.

Keyboard shortcuts at a glance -- all are visible in the menus; where Adobe
Acrobat (Mac) has or had a shortcut for the same function, that one is
used; every tool has one (own ones with Cmd-Option + initial letter where
Acrobat 4 to DC had none). On Windows, use Ctrl instead of Cmd and Alt
instead of Option:

| Function | Mac | Windows | Origin |
|---|---|---|---|
| Open files | ⌘O | Ctrl+O | system standard |
| Close file | ⌘W | Ctrl+W | system standard |
| Save / Save as | ⌘S / ⇧⌘S | Ctrl+S / Ctrl+Shift+S | system standard |
| Undo / Redo | ⌘Z / ⇧⌘Z | Ctrl+Z / Ctrl+Y | system standard |
| Remove selected pages | ⌫ / ⌦ | Backspace / Del | own |
| Preferences | ⌘, | Ctrl+, | system standard |
| Show/hide tool list | ⌥⌘L | Ctrl+Alt+L | own |
| Viewer in its own window | ⌥⌘B | Ctrl+Alt+B | own |
| Zoom in / out | ⌘+ (⌘=) / ⌘- | Ctrl++ / Ctrl+- | Acrobat |
| Fit page | ⌘0 | Ctrl+0 | Acrobat |
| Find (in the viewer) | ⌘F | Ctrl+F | Acrobat |
| Find next / previous | ⌘G / ⇧⌘G | Ctrl+G / Ctrl+Shift+G | Acrobat |
| Go to page | ⇧⌘N | Ctrl+Shift+N | Acrobat |
| Next / previous page | ⌘Bild ab / ⌘Bild auf | Ctrl+PgDn / Ctrl+PgUp | Acrobat |
| First / last page | ⇧⌘↑ / ⇧⌘↓ | Ctrl+Shift+Up / Down | Acrobat |
| Toggle full screen | ⌃⌘F | F11 | system standard (Acrobat's Cmd-L is "rotate left" here) |
| Insert pages (after the current page) | ⇧⌘I | Ctrl+Shift+I | Acrobat ("Insert files") |
| Delete pages (selected) | ⇧⌘D | Ctrl+Shift+D | Acrobat |
| Tool: PDF viewer | ⌘1 | Ctrl+1 | own (Acrobat has no viewer tool; Acrobat's Cmd-1 = actual size) |
| Tool: Create PDF | ⌘2 | Ctrl+2 | own (Acrobat "Combine files"/"Create PDF": no shortcut) |
| Tool: Rotate pages | ⇧⌘R, ⌘3 | Ctrl+Shift+R, Ctrl+3 | Acrobat up to XI ("Rotate pages") |
| Tool: Split pages | ⌘4 | Ctrl+4 | own (Acrobat "Split document"/"Extract pages": no shortcut) |
| Tool: Split booklet pages and reorder | ⌘5 | Ctrl+5 | own (no Acrobat equivalent) |
| Tool: Combine pages | ⌘6 | Ctrl+6 | own (Acrobat "Combine files": no shortcut) |
| Tool: Crop pages | ⇧⌘T, ⌘7 | Ctrl+Shift+T, Ctrl+7 | Acrobat up to XI ("Crop pages"; from DC there "Insert blank page") |
| Tool: Change page order | ⌘8 | Ctrl+8 | own (Acrobat "Organize pages": no shortcut) |
| Tool: Name pages | ⌘9 | Ctrl+9 | own (Acrobat "Number pages/Page labels": no shortcut) |
| Tool: Page numbers and stamps | ⌥⌘Z | Ctrl+Alt+Z | own, Z = numbers (Acrobat "Header & footer"/"Bates": no shortcut) |
| Tool: Image cleanup | ⌥⌘G | Ctrl+Alt+G | own, G = graphics (no Acrobat equivalent) |
| Tool: Remove pages | ⌥⌘X | Ctrl+Alt+X | own (Acrobat's Shift-Cmd-D deletes the marked pages directly here, Document menu) |
| Tool: Normalize page size | ⌥⌘N | Ctrl+Alt+N | own, N = normalize (no Acrobat equivalent) |
| Tool: Set bookmarks | ⌘B | Ctrl+B | Acrobat ("New bookmark", all versions) |
| Tool: Text recognition (OCR) | ⌥⌘O | Ctrl+Alt+O | own, O = OCR (Acrobat "Recognize text": no shortcut) |
| Tool: Table of contents editor | ⌥⌘V | Ctrl+Alt+V | own, V = contents (no Acrobat equivalent) |
| Tool: Redact text and images | ⌥⌘S | Ctrl+Alt+S | own, S = redact/„schwärzen“ (Acrobat "Redact": no shortcut) |
| Tool: Split PDF into images and PDFs | ⌥⌘J | Ctrl+Alt+J | own, J = JPEG (Acrobat "Export PDF": no shortcut) |
| Tool: Shrink PDF & PDF/A | ⌥⌘K | Ctrl+Alt+K | own, K = smaller/„kleiner“ (Acrobat "Optimize/Reduce size": no shortcut) |
| Tool: Lossless shrink (JBIG2) | ⌥⌘U | Ctrl+Alt+U | own, U = "umpacken" (repack) (no Acrobat equivalent) |
| Tool: Transfer text layer | ⌥⌘T | Ctrl+Alt+T | own, T = text (no Acrobat equivalent) |
| Tool: Repair & unlock PDF | ⌥⌘R | Ctrl+Alt+R | own, R = repair (no Acrobat equivalent) |
| Tool: Password protection | ⌥⌘P | Ctrl+Alt+P | own, P = password (Acrobat "Protect"/"Security": no shortcut) |
| Tool: Edit metadata | ⌥⌘I | Ctrl+Alt+I | own, I = info (in Acrobat part of Cmd-D document properties) |
| Tool: Document properties | ⌘D | Ctrl+D | Acrobat (all versions; also in the File menu) |
| Next / previous tool | ⌥⌘↓ / ⌥⌘↑ (also ⌘] / ⌘[) | Ctrl+Tab / Ctrl+Shift+Tab | own |
| In the rotate tool: rotate left / right | ⌘L / ⌘R | Ctrl+L / Ctrl+R | own |
| User manual | ⌘? | F1 | system standard |

The interface is available in German and English (switchable in
Preferences, German stays the default), plus a freely selectable
measurement unit (mm/inch) for "Normalize page size" -- both deliberately
not tied to the system language, since the PDFs being edited can come
from any country.

## System requirements

- **macOS** 11 (Big Sur) or later, 64-bit (Apple Silicon or Intel).
- **Windows** 10 (64-bit) or later.
- **Linux**: no pre-built version, but since the app is plain Python +
  PySide6, it also runs/builds there -- see "Build from source" below.
- About 250 MB free disk space for the app, plus free space for temporary
  files while working (roughly 2--3x the size of the PDF files being
  processed).
- No internet connection needed (optional, off-by-default update check
  excepted, see below), nothing to install yourself: the ready-to-run
  app/exe already has Python and all libraries (see
  [Tech stack](#tech-stack) below) built in -- runs standalone, without
  Python or external programs like ImageMagick/Ghostscript needing to be
  present on the target machine beforehand.
- Text recognition uses what the operating system brings along: Apple
  Vision on macOS, Windows OCR on Windows (an OCR language pack for each
  language must be installed in the Windows settings), on Linux the
  `tesseract` program if it is installed (e.g. `sudo apt install
  tesseract-ocr tesseract-ocr-deu`) -- without it, everything else works,
  just not the text recognition.
- "Lossless shrink (JBIG2)" needs the free program
  [jbig2enc](https://github.com/agl/jbig2enc) (Apache-2.0) for repacking to
  JBIG2. It is bundled with the finished macOS and Windows versions. When
  running from source: macOS `brew install jbig2enc`, Linux e.g.
  `sudo apt install jbig2enc` or from source, Windows: put `jbig2.exe` into
  the program folder. Without it only the structure is
  compressed losslessly.
- Optional update check (**off** by default): once on program startup,
  a single, anonymous request to GitHub to check whether a newer
  version is available -- can be toggled in Preferences, and can
  additionally be triggered manually at any time via "Check for
  Updates …" in the application menu.

## Note on Windows

Developed and tested exclusively on macOS -- the Windows version is not
tested by the author, but hopefully works correctly. If you run into a bug,
please report it with a precise, reproducible description as a [GitHub issue](https://github.com/8818freak/Mathias-kleines-PDF-Werkzeug/issues)
or to the address given in the PDF manual, and it will be fixed as soon as possible.

## Installation

### Pre-built version

See [Releases](../../releases) for a ready-to-run macOS app (.dmg) or
Windows exe, if available. Recommended for anyone who just wants to use
the app without dealing with Python etc. -- everything is already
included (see System requirements above). The ready-to-run versions and
the manuals as PDF are also available in the
[Telefonanleitungen.de download area](https://www.telefonanleitungen.de/downloads/Verschiedenes/Mathias%20kleines%20PDF-Werkzeug)
(login required).

### Via PyPI

Alternative for anyone with an existing Python installation who prefers
a smaller download (the pre-built app bundles Python and all libraries,
a pip install instead only downloads the packages not already present):

```bash
pip install pdfkrams
pdfkrams
```

### Build from source

Requirement: Python 3.11--3.13 (developed/built with 3.12).

```bash
git clone <URL of this repository>
cd app
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pdfkrams.main
```

On Linux, the last command above, `python -m pdfkrams.main`, is enough
(with Python 3 installed) to run the app directly -- all dependencies have
ready-made Linux wheels on PyPI.

To build a standalone app/exe/binary -- on macOS run `./build_mac.sh`, on
Windows double-click `build_windows.bat`, on Linux run `./build_linux.sh`.
All three automatically install dependencies into their own virtual
environment and then build with [PyInstaller](https://pyinstaller.org/).
(The Linux variant isn't tested by the author -- see the script's comment
for details.)

## Documentation

A detailed, searchable user manual is built right into the app (Help menu
resp. Cmd+?/F1), in German and English. It is also available online:

- **Product page:** <https://www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug> (German)
- **Manual (online):** <https://www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug-anleitung> (German)
- **Download area with the manuals as PDF (German and English) and the
  ready-to-run versions** (login required):
  <https://www.telefonanleitungen.de/downloads/Verschiedenes/Mathias%20kleines%20PDF-Werkzeug>

All changes per version are listed in the [changelog](CHANGELOG.en.md)
([Deutsch](CHANGELOG.md)).

## Tech stack

- [PySide6](https://pypi.org/project/PySide6/) (Qt for Python) -- user interface
- [PyMuPDF](https://pypi.org/project/pymupdf/) -- reading/writing/rendering PDFs, redaction
- [Pillow](https://pypi.org/project/pillow/) -- image processing incl. TIFF
- [pikepdf](https://pypi.org/project/pikepdf/) -- PDF/A metadata, document properties, XMP
- [numpy](https://pypi.org/project/numpy/) -- image analysis (skew detection, image cleanup, border detection)
- [pyobjc](https://pypi.org/project/pyobjc/) (`pyobjc-framework-Vision` and others, macOS only) -- text recognition via Apple Vision
- [PyWinRT](https://pypi.org/project/winrt-runtime/) (`winrt-*` packages, Windows only) -- text recognition via Windows OCR

Deliberately built without any external command-line dependency (no
ImageMagick, no Ghostscript; the only exception is an optional, already
installed Tesseract on Linux) -- pure Python libraries only, so a fully
self-contained app/exe can be built.

## License

[GNU General Public License v3.0](LICENSE)

The bundled libraries are under their own licenses -- notably **PyMuPDF
(AGPL-3.0)** and **PySide6/Qt (LGPL-3.0)**, plus pikepdf/certifi (MPL-2.0),
Pillow (HPND) and NumPy (BSD). All are compatible with the GPLv3; details and
the required notices are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
