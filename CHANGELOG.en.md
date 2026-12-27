# Changelog

[Deutsch](CHANGELOG.md) | **English**

All notable changes to this project are documented here.

Mathias' kleines PDF-Werkzeug (Mathias' little PDF tool) · version 2.1.0 · as of 2026-12-27

## [2.1.0] – 2026-12-27

### Added

- **"Lossless shrink (JBIG2)" tool**: makes existing PDF files smaller
  without any loss of quality, for one file or a whole folder (optionally
  with subfolders). Black-and-white page images (CCITT G3/G4,
  Flate/LZW/uncompressed at 1 bit per pixel, image masks too) are repacked
  bit-exactly to JBIG2 with jbig2enc – exclusively with the lossless
  "generic region" procedure, never in symbol/text mode (character pattern
  matching). After repacking, every image is decoded and compared bit for
  bit and only replaced if it gets smaller and stays the same. In addition,
  losslessly: remove unused and duplicate objects, pack data streams more
  tightly, object streams. JPEG, JPEG2000, colour and greyscale images are
  not re-encoded. The result is only taken over if the file is smaller and
  page count and text stay the same; the file's modification date and
  permissions are preserved. Digitally signed and encrypted files are
  skipped. Without jbig2enc a notice appears and only the structure is
  compressed.
- **"Transfer text layer" tool**: puts the invisible text of an OCR
  version (e.g. ABBYY FineReader) onto the unchanged pages of the original
  scan – for one pair of files or two folders (paired by the same file
  name resp. the same subfolder). The page images stay byte for byte; only
  the text objects are taken over (invisible rendering mode), without
  embedded font programs. Pages with a different rotation or
  portrait/landscape orientation are skipped and reported; if the original
  already has text, the file is not filled twice (optionally only the pages
  without own text).
- **Batch processing for both tools**: output into a target folder
  (subfolders are recreated, optionally files that were not improved are
  copied too) or replace originals with a backup copy (one folder per run
  with date and time, by default outside the processed folders). The run
  happens in the background and the program stays usable; progress per run
  and per file, cancel button. Final report as a table (file, before,
  after, saving, status, reason), savable as TSV.
- Shortcuts: Lossless shrink ⌥⌘U (Ctrl+Alt+U), Transfer text layer ⌥⌘T
  (Ctrl+Alt+T).

### Fixed

- English UI and window icon had no effect in the built program (Windows exe
  and Mac app), only when started from source; 2.0 was affected too.
- Windows: file dialogs now appear in the program language.
- Windows (main window, viewer, manual) fit the visible screen area at high
  display scaling and when reopened.
- Viewer: the toolbar has two rows so “Mit Liste koppeln” (couple with list)
  and “In eigenem Fenster” (in own window) are no longer cut off.
- If jbig2enc fails while working, the program now says so clearly (status
  “with warning”, reason, warning banner) instead of silently compressing
  only the structure.
- Windows: jbig2enc is bundled (MSYS2; sources of the libraries ship with the
  release).

### Documentation

- Manual extended by both tools; the PDF manuals now show
  "Page X of Y · program version · as of" at the bottom of every page.

## [2.0.0] – 2026-12-25

### Added

- **Archive details** in the "Edit metadata" tool: a reference chain of
  device, parent product (e.g. PBX) and extension (e.g. add-on module),
  each level with its own version, all optional; plus document type,
  language(s), issue date of the original document, revision,
  manufacturer and brand. Previously stored "device/product" and "SW/FW
  version" count as the device and its version. Stored in
  the PDF's Info dictionary and XMP metadata, read again on opening.
  "Detect" determines the languages from the text layer, "Oldest from PDF"
  suggests the oldest stored creation date (also from inserted parts).
  The issue date may be written freely (1998-05, 05/98, May 1998).
- **Name builder** before "Save As" (can be switched off in the
  preferences): assembles the file name from the archive details, title,
  free text, previous name or running number – order by digit, prefix
  and separator per part, empty parts vanish together with their
  separator. Several named presets, built in "Telefonanleitungen-Archiv"
  following the pattern `<device> <doc type> [V x.y] [EN FR …] YYYY-MM`
  (purely German documents without tag).
- **Freely selectable date format** (preferences and per preset): presets
  such as YYYY-MM, YY-MM, DD.MM.YYYY, "May 1998", "Oct 98" or a custom
  pattern from the tokens YYYY/YY/MMMM/MMM/MM/DD.
- **Batch renaming** with the naming option "name builder" (each PDF by
  its own archive details), the date option "oldest creation date of the
  PDF" and a selectable date format.
- **PDF viewer:** drag to select an area, then right-click "Copy text" or
  "Take over into metadata as …". Without a text layer the area is read
  with the operating system's text recognition; the text can be
  corrected before it is taken over.
- New tool **"Page numbers and stamps"**: place a page number or stamp
  text by clicking into the preview, formats "12", "Page 12", "- 12 -",
  "12 / 40", "Page 12 of 40", Roman or custom text with placeholders;
  font, size, colour, start number, range, mirrored on even pages.
  Written as real, searchable vector text.
- New tool **"Text recognition (OCR)"**: invisible text layer using the
  operating system's built-in means – Apple Vision on macOS, Windows OCR,
  Tesseract on Linux if installed. Pages with visible text are skipped,
  for existing recognition the tool asks.
- New tool **"Table of contents editor"**: detects printed tables of contents
  (also via text recognition), maps the printed page numbers to the
  pages (page labels or offset) and creates bookmarks and/or clickable
  links from them; entries editable in a table.
- **Imposition** in the "Split pages" tool: button "Assign parts
  (imposition) …" – give every part of a sheet its page number, save as a
  template, check the reading order, split and sort all sheets in one go.
- **Crop: "Detect margins automatically"** – separates the content from
  a black, white or mixed scanner background, with a safety margin of
  0–3 mm; result as a suggestion in the margin fields, optionally also
  detect and straighten skew, optionally borders per page on Apply. When
  in doubt some border is left; safety margin, straightening and "per
  page" are remembered.
- **Document properties, "Security" tab editable:** encrypt on saving
  (method, open and permissions password, individual permissions) or
  remove the encryption; passwords go into the password log. For a file
  with an unknown permissions password, saving asks; the default is
  "Save without protection".
- **Pinch-to-zoom** on the trackpad in all zoomable views, centred on
  the fingers; Cmd/Ctrl+scroll still works.
- **Advance after editing** selectable per tool in the preferences:
  don't advance, to the next, to the previous or to the next marked page.
  Default "to the next page", for rotating "don't advance".
- **Keyboard shortcuts modelled on Acrobat**, all visible in the menus:
  new "Document" menu with Insert pages (Cmd-Shift-I, after the current
  page), Delete pages (Cmd-Shift-D), Rotate pages (Cmd-Shift-R), Crop pages
  (Cmd-Shift-T) and Set bookmarks (Cmd-B); in the "View" menu zoom in/out
  (Cmd-+/-), Fit page (Cmd-0), Fit width, Find (Cmd-F), Find next/previous
  (Cmd-G, Cmd-Shift-G), Go to page (Cmd-Shift-N), next/previous page
  (Cmd-PgDn/PgUp), first/last page (Cmd-Shift-arrow), full screen.
  Overview with the origin of every shortcut in the user manual
  ("Keyboard shortcuts"). Windows: Ctrl instead of Cmd.
- **Detect orientation** (Rotate pages and imposition): suggests via text
  recognition which pages are upside down or sideways; pages without text
  are judged by up to four pages before and after. List with reasons and
  confidence, pages are only rotated after asking. The imposition dialog
  also gets rotate buttons for the shown sheet and the option "Back sides
  are upside down" (default off).
- **Repair PDF honest and more thorough:** several methods in turn (qpdf
  reconstruction, MuPDF recovery, page-by-page rebuild, unreadable pages as
  images as a last resort), every result is checked strictly. Fixed: for
  truncated files the trailer lacked /Size -- macOS Preview refused the
  "repaired" file although success was reported. Success is now only
  reported when the check passes, otherwise a warning with a detailed list.
- **Windows: file properties > Details** now show description, product
  name, version, company and copyright (generated automatically from the
  program version during the build).
- **Program icon at 16 and 24 px** specially simplified (larger, stronger
  handset, thin frame) -- easier to recognise in lists and taskbars.
- **Contact address** no longer appears as plain text in the source code,
  the website texts or the text of the PDF manuals (protection against
  address harvesters); it is still visible and clickable in the About
  window and the help.
- **Initial view** (document properties): page layouts named more clearly
  (two-up side by side/continuous, without or with a separate cover page);
  when opening several files (combining), the view and print presets of
  the first file apply.
- **Viewer: two-up** side by side, with or without a separate cover page
  (drop-down next to the zoom, default from the document's page layout);
  paging moves by one pair.
- **Every tool has a keyboard shortcut**, visible in the Tools menu: the
  Acrobat shortcut where there ever was one (document properties ⌘D, rotate
  pages ⇧⌘R, crop pages ⇧⌘T, bookmarks ⌘B), otherwise own ones with ⌥⌘ +
  initial letter (e.g. OCR ⌥⌘O, redact ⌥⌘S, password protection ⌥⌘P);
  Cmd-1 … 9 remain in addition. Next/previous tool now ⌥⌘↓/⌥⌘↑ (Windows
  Ctrl+Tab / Ctrl+Shift+Tab) instead of the hard-to-read ⌘Ä/⌘Ö.
- **Shortcuts also shown in context menus** (e.g. copy text in the viewer);
  the tool list shows Cmd-1 … 9 in the tooltip.
- **Own program icon** (rounded frame with a telephone handset, the
  Telefonanleitungen.de dot row and a red PDF sheet) for the Dock, the Cmd-Tab
  switcher, windows and the Windows exe; every size drawn separately,
  recognisable even at 16 pixels. The manual PDFs show icon and lettering on
  the first page.
- **About dialog:** names the author and links Telefonanleitungen.de
  clickably.

### Changed

- **Short notifications instead of message boxes to click away:** success
  and info messages appear at the bottom of the window (success green ✓,
  note blue i, warning orange !), disappear on their own and are also
  shown in the status bar. Dialogs only remain for questions, unsaved
  changes, overwriting/deleting and real errors.
- **Page list:** the current page has an orange frame, a corner triangle
  and bold text; the marking stays visible without focus. Long file names
  are shortened in the middle with "…", the full name is in the tooltip.
- **Tagged PDFs** keep their structure (accessibility) on saving for
  pages taken over unchanged, also when reordering, deleting and rotating
  in 90° steps. For rasterized, mirrored, split or redacted pages it is
  removed, and the "Saved" notification says so. Imprints are marked as
  artifacts.
- Tool list: "Page numbers and stamps" comes after "Name pages", "Text
  recognition (OCR)" and "Table of contents editor" after "Set bookmarks". The
  shortcuts Cmd/Ctrl+1…9 are unchanged.
- The Mac app is signed with a fixed identifier; macOS therefore no
  longer asks for access to external drives on every start.
- New dependencies: pyobjc-framework-Vision and others (macOS) and PyWinRT
  (`winrt-*`, Windows) for text recognition.

### Fixed

- After "Apply" (e.g. when cropping) and after undo, the marking in the
  page list was gone and the list jumped to the previous instead of the
  next page. The marking is now kept in all tools.

## [1.15.0] – 2026-12-24

### Added

- Built-in **PDF viewer** as the first tool in the list. It shows the pages
  of the shared file list exactly as they would be saved -- with rotation,
  mirroring, redactions and, for pages marked for splitting, the planned
  cuts as red lines. Page through with the buttons, Page Up/Down, arrow
  keys, space bar, Home/End or by scrolling past the page edge; jump to a
  page number; zoom "Whole page", "Page width" or a percentage (also via
  Cmd +/-, Cmd+scroll or pinch-to-zoom); a bookmarks pane that can be
  shown and hidden; text search with matches highlighted in yellow (in PDF
  pages with a text layer). "Follow list" keeps the viewer and the file
  list on the same page.
- The viewer is also available as a **separate window** (View > "PDF
  viewer in separate window", Cmd-Option-B resp. Ctrl-Alt-B, or the
  "Separate window" button), e.g. for a second monitor. It stays open,
  remembers its size and position, and redraws every edit live while you
  keep working with other tools in the main window.
- New **"Document properties"** tool, like Acrobat's Cmd-D, also
  reachable via File > "Document properties …" resp. Cmd-D (Ctrl-D).
  Tabs Description (title, author, subject, keywords, creation/
  modification date, application, plus read-only PDF version, page size,
  number of pages, file size, tagged, fast web view), Security
  (encryption and permissions of the opened file), Fonts (name, type,
  encoding, embedded), Initial View (navigation tab, page layout,
  magnification, start page, window options), Custom (your own Info
  fields) and Advanced (language, base URL, reading direction, fast web
  view/linearized, print presets page scaling/duplex/paper source/
  copies). XMP metadata is kept in sync on saving; opening a single PDF
  takes over its existing properties.
- When renaming files on disk ("Change page order" tool > "Rename files
  on disk by date …"), each file's date can be appended to its name as
  " YY-MM", e.g. "SEL_0001 26-10" -- either the creation/capture date
  (capture time from the image, otherwise the creation date inside the
  PDF, otherwise the file's creation date) or the modification date. The
  files' own timestamps stay unchanged.
- The preview in the rename dialog now updates immediately on every
  change (live preview).

### Changed

- Redaction is now **true PDF redaction**, like "Apply redactions" in
  Acrobat: text under the rectangles is deleted from the file, image
  pixels underneath are overwritten, fully covered graphics are removed.
  The rest of the page stays text/vector and therefore searchable
  (previously every redacted page was rasterized completely, losing e.g.
  an OCR text layer). Every page is checked after redacting; if text
  remains in an area, a partly covered line reaches into it, or the page
  is freely rotated/mirrored, it is rasterized for safety as before.
  Leftovers of the unredacted original image are removed from the file,
  so they can't be recovered with PDF analysis tools either; redacted
  scan images are stored compressed again.
- With the viewer in first place, the tool shortcuts Cmd-1 through Cmd-9
  have moved down by one (Cmd-1 = PDF viewer, Cmd-2 = Create PDF, etc.).
- "Edit metadata" and "Document properties" share title, author, subject
  and keywords; whatever was entered last wins.
- English translation extended with all new texts; user manual (in-app
  help, PDF and online) extended with the new tools.

### Fixed

- Saving an opened PDF lost its bookmarks, page labels, title and author.
  They are now preserved, including several bookmarks on the same page.
- Rotating, redacting, splitting and setting bookmarks weren't recognized
  as "unsaved changes" -- so closing didn't ask for confirmation, and the
  changes could be lost.
- Thumbnails didn't show redactions at all on unrotated pages -- the
  normal case -- making it look as if redaction didn't work.
- A redaction rectangle dragged past the page edge got coordinates
  outside the page; a tiny rectangle discarded while drawing still stayed
  stored on the page.
- Lossless compression ("Shrink PDF & PDF/A" tool) and "Repair PDF"
  deleted the file's title and author.
- The individual tools' "Export as PDF …" buttons didn't carry over the
  metadata.
- "Copy instead of move" in the rename dialog could overwrite a source
  file in the same folder that hadn't been copied yet (data loss); when
  copying, any existing target now always counts as a name collision.
- `build_mac.sh` no longer ran after the project folder was moved (the
  virtual environment's launcher scripts contain the old absolute path);
  all tools are now invoked via `python -m …`.
- The "Remove pages" (blank pages) tool crashed when a change was undone
  after searching and "Remove" was then pressed; "Merge pages" could
  replace the wrong pages after undo.
- Password protection: the RC4 40-bit and RC4 128-bit methods always
  failed.
- Password protection: permission restrictions (e.g. "no printing") had no
  effect when no separate permissions password was entered. Without input,
  a random permissions password is now generated and kept in the password
  log.
- "Mark as PDF/A-2b" deleted the file's title, author, subject, keywords
  and dates.
- PDFs protected by an open password, or damaged PDFs, caused an error
  without a message when opened; they are now skipped with a hint to
  "Repair & unlock PDF".
- Bookmarks and page labels were lost on every "Apply" (crop, page size,
  image cleanup, split, booklet pages, merge).
- Internal jump links (e.g. table of contents → chapter) were lost when
  saving and when compressing.
- Pages with real vector text were rasterized when compressing -- text was
  lost and the file got bigger instead of smaller. They are now taken over
  unchanged. The compressed file also no longer becomes the save target
  (Cmd-S would otherwise overwrite it again).
- PDFs exported individually (pages as single files) got no metadata.
- "Edit metadata" still showed the old values after closing a file.
- Images: EXIF orientation of phone photos is respected, transparent PNG
  areas become white instead of black, 16-bit TIFFs display correctly;
  unmodified JPEGs are embedded without re-encoding.
- English interface: thumbnails showed "Seite N" instead of "Page N".

## [1.14.2] – 2026-09-22

### Fixed

- Shift-click range selection in the file list additionally marked the
  very first page, without showing this visibly -- e.g. clicking page 2,
  then Shift-clicking page 20 wrongly also marked page 1. Cause: Qt's own
  `setSpacing()` combined with the ListMode+Flow(LeftToRight)+Wrapping
  needed for the drag&drop fix (1.12) corrupts the anchor calculation for
  range selection -- another quirk of this exact combination on this
  platform (confirmed via an isolated minimal test). Tile spacing now
  comes from the custom display delegate's margin instead of
  `setSpacing()`.
- Undo/Redo (Cmd-Z / Shift-Cmd-Z) didn't respond while a numeric field
  (e.g. columns/rows in "Split pages") still had keyboard focus -- the
  field intercepted the shortcut for its own, there meaningless, internal
  text undo before it reached the app-wide Undo. Affected practically
  every numeric field in the app. Genuine text fields (title, prefix,
  bookmark, …) are deliberately left unchanged -- a field-local undo can
  make sense there.

## [1.14.1] – 2026-09-21

### Fixed

- Crash (SIGABRT) on startup as soon as the (optional) silent update
  check actually found a newer version -- the callback to the main
  window went through a plain Python closure instead of a real QObject,
  so Qt couldn't determine thread affinity and wrongly invoked the
  callback on the background thread instead of the main thread. When
  that callback then tried to open a native window (the "update
  available" message), macOS crashed because a window was created off
  the main thread. Only affected users who had enabled the update check
  in Preferences, but took effect on the very next launch once a newer
  version was actually available -- i.e. especially right after every
  release. Both affected background-execution paths (silent and with a
  progress dialog) hardened.
- Cmd+W (Ctrl+W) didn't close the Help window -- was never wired up.

## [1.14] – 2026-09-14

### Added

- Tool list reordered and several tools renamed to group similar tasks
  together (e.g. all page-reordering tools next to each other): "Split
  pages" → "Split pages" (unchanged in EN), "Split booklet pages" →
  "Split booklet pages and reorder", "Number pages" → "Change page
  order", "Remove blank pages" → "Remove pages" (now additionally with a
  direct manual removal action, no search needed), "Redact" → "Redact
  text and images", "Split PDF into images" → "Split PDF into images and
  PDFs".
- "Take out pages" in "Create PDF" and "Split PDF into images and PDFs"
  -- export just the marked pages as their own new (for the latter, still
  multi-page) PDF file, as a copy or moved (removed from the current
  list).
- Batch processing for all three functions in "Shrink PDF & PDF/A" --
  process several, completely independent files individually at once
  (instead of the shared page list as one file), with a free choice
  between the same folder (with/without name suffix) or a single target
  folder for all. A failure on one file doesn't abort the rest.
- The Edit menu now additionally shows the currently visible tool's
  quick actions (so far for "Rotate pages": Cmd-L/-R now always rotate
  ALL marked pages, independent of the "apply to" field). Also new:
  Cmd-1 through -9 plus Cmd-]/[ to jump directly between tools, and
  Backspace/Delete remove marked pages regardless of which tool is open.

### Fixed

- After rotating and saving, the app incorrectly showed "unsaved
  changes" even though saving had succeeded -- the list rebuild needed
  after saving itself triggered a "changed" signal that immediately
  reset the status again.

## [1.13.2] – 2026-09-13

### Fixed

- Update check never found an update, even when one existed -- the
  HTTPS request to GitHub silently failed due to a missing/incomplete
  certificate bundle on some Mac installations (`CERTIFICATE_VERIFY_
  FAILED`), which the deliberately lenient error handling ("must never
  disrupt the app") treated indistinguishably from "no update found".
  Now explicitly uses certifi's own certificate bundle instead of
  relying on the system installation's.

## [1.13.1] – 2026-09-13

### Fixed

- After saving, the list showed rotated/mirrored pages as they looked
  before rotating again (the file itself was saved correctly, only the
  thumbnail display was stale) -- caused by a cached preview reusing the
  same file-path+page key as before editing when reloading after save.
  The cache is now explicitly cleared at that point.
- A page with a right-angle rotation (90°/180°/270°) lost any native PDF
  rotation the source page already had (e.g. set by scanning software)
  when saving -- the preview always correctly shows native rotation +
  the page's own rotation combined, but lossless saving overwrote the
  native rotation instead of adding to it. The page appeared (partially)
  rotated back after saving. Affected both normal saving and lossless
  compression.
- "Split booklet pages" didn't detect when an individually rotated page
  became narrower than a normal double-page spread as a result (e.g.
  because it was corrected via "Rotate pages" before splitting) -- such a
  page was silently cut in half in the middle like a normal double page,
  producing a wrong result. Now warns beforehand and allows cancelling.
- Page list: caption text appeared beside instead of below the thumbnail
  since the drag&drop fix (1.12), a side effect of that switch from
  IconMode to ListMode -- a custom display delegate now draws the text
  below it again.

## [1.13] – 2026-09-13

### Added

- New "Name pages" tool -- assigns PDF-native page labels (like in
  Acrobat's page navigator), independent of the actual sheet order.
  Useful e.g. for cover pages in roman numerals before and after a book
  block numbered in arabic numerals -- a group template can be extended
  with the matching continuation number onto further, even later-lying
  pages. A marker is attached to the page itself, not its list position
  -- survives reordering/insertion.
- Optional update check (Preferences → "Check for new versions on
  startup", **off** by default) -- with it off, the app makes no
  internet connection at all. Additionally triggerable manually at any
  time via "Check for Updates …" in the application menu, independent
  of this setting.
- Distribution additionally prepared via PyPI (`pyproject.toml`,
  `pip install pdfkrams`) -- for users with an existing Python
  installation who prefer a smaller download. The pre-built app/exe
  remains the recommended path for everyone else.
- `build_linux.sh` and README additions for Linux support (added
  retroactively from an earlier round, see the changelog entry there).

### Fixed

- README: hero screenshot showed truncated filenames and no tool
  sidebar (column width too narrow when captured) -- regenerated with
  sensible column proportions.
- README: the phrase "no Python needed" could be misread as factually
  wrong (the app does need Python internally, but ships it built in) --
  clarified, plus the actually used libraries now named explicitly
  instead of claiming "no dependencies".
- Crash (SIGABRT, "QThread: Destroyed while thread is still running")
  possible in the new silent background execution when Python's garbage
  collector collected thread/worker before completion, since the Qt
  parent relationship alone isn't reliably enough -- fixed by explicitly
  holding a Python reference until completion.

## [1.12] – 2026-09-12

### Added

- Shrink PDF: new "Analyze file" button -- shows in advance how many
  pages are already efficiently compressed (JBIG2/JPEG2000) and will be
  carried over unchanged when shrinking, instead of being re-encoded as
  JPEG.
- Edit menu: new "Reverse order" action -- reverses the entire page
  list, or, with two or more pages selected, just their order among
  each other (unselected pages stay in place).
- Normalize page size: new "Automatically detect format per page"
  mode -- instead of a single, globally chosen target format, each
  page is measured individually and normalized to its own nearest
  known format (A3, A4, US Letter, …). Useful for documents with e.g.
  an A3 cover before A4 inner pages -- one pass instead of several
  with different selections.
- `build_linux.sh` -- script to self-build a standalone Linux binary,
  following the same approach as `build_mac.sh`/`build_windows.bat`.
  Untested (no Linux machine available in the development
  environment), but the app is plain Python + PySide6 with exclusively
  cross-platform dependencies.
- Rotate pages: color of the reference lines (spirit level) freely
  selectable via six small color buttons above the preview -- handy
  for colored originals where the default red is hard to make out
  (e.g. brownish pages). The choice is remembered.

### Fixed

- Shrink PDF: pages already stored as JPEG2000 (JPX) (e.g. many
  professional scans) were blindly re-encoded as regular JPEG -- for a
  912-page test file, the "shrunk" output grew from 139 MB to 349 MB
  because JPEG2000 encodes more compactly than JPEG at matched quality.
  Such pages are now carried over unchanged, just like already JBIG2/
  CCITT-encoded line-art pages.
- Pages could not be reordered by dragging them in the page overview
  -- the thumbnail followed the mouse while dragging, but snapped back
  to its original position on release. Cause: the combination of tile
  view (`IconMode`) and `Movement.Static` was demonstrably broken for
  internal drag&drop reordering on this Qt/PySide6/macOS combination
  (confirmed via an isolated minimal test, outside any of our own
  code) -- the drop was never delivered anywhere in the program. Fixed
  by switching to `ListMode` with line wrapping, which looks visually
  identical but uses Qt's normal (working) list logic. Now works
  throughout the list, including for several selected, non-contiguous
  pages at once.
- After "Save" back into the very file the pages came from (e.g. a
  freshly opened single file), switching tools (e.g. to "Crop pages")
  showed the page skewed again, and cropping had no effect. Cause:
  rotation/mirroring/redaction had already been baked into the new
  pixels by the save, but the corresponding in-memory fields stayed at
  their old value -- re-rendering applied them a second time. The page
  list is now automatically rebuilt from the freshly written file
  after such a save (like closing and reopening it), as one undo
  step.

### Changed

- Normalize page size: noticeably faster for many-page documents (in
  testing, roughly twice as fast, with zero quality loss) -- two
  causes fixed: internal intermediate images were saved with an
  unnecessarily expensive (but still lossless) PNG compression level,
  and the size overview (already hidden behind the progress dialog
  anyway) refreshed itself redundantly several times during batch
  processing.

## [1.11.1] – 2026-09-12

### Fixed

- Cmd+V/C/X/A still didn't work correctly in the filename field of
  Save/Open dialogs -- the native macOS panel lives outside Qt's
  control, and the Edit menu added in 1.10 intercepted the shortcut
  ("something happens") without being able to forward it to the native
  field. All file dialogs now use Qt's own (non-native) dialog, which
  makes the shortcuts work reliably.
- Cmd+A ("Select All") had no effect at all in the shared page list
  (e.g. in the "Split booklet pages" tool) -- the same menu entry
  previously only worked on text fields. Now also acts on the page
  list itself.

### Changed

- Buttons and group frames are more compact app-wide (less inner
  padding) -- more room for preview/work areas, especially noticeable
  in "Rotate pages" and "Split pages". Also shortened two overly long
  button labels there (explanation now in the tooltip instead of the
  button itself), since each had been dictating the whole tool's
  minimum width.
- Manual/help: "Normalize page size" now explicitly explains that
  portrait/landscape orientation is detected automatically per page
  and accounted for when applying (a file with a mix of portrait and
  landscape scans can be normalized in a single pass).

## [1.11] – 2026-09-11

### Added

- New "Tools" menu -- lists all 17 tools for clicking, in addition to
  the sidebar (with a checkmark on whichever is active).
- New "View" menu with "Show tool list" (shortcut F4) -- hides/shows
  the left sidebar to make more room for the file list and tool area;
  the state is remembered across program launches.

### Fixed

- The middle column (file list) could barely be resized via the
  splitter: `QStackedWidget` sizes its minimum width from the WIDEST of
  all contained tools by default, even invisible ones -- the widest
  tool therefore blocked the splitter for every other tool. Now
  reports only the currently visible tool's size.
- The three "Add files …"/"Remove selection"/"Clear list" buttons at
  the top of the file list sat in a non-wrapping row and thereby
  forced a minimum width on the middle column themselves -- now a
  two-row grid.

## [1.10] – 2026-09-11

### Added

- New "Repair & unlock PDF" tool, with three separate, independently
  usable functions:
  - Repair: reconstructs a broken cross-reference table or a faulty
    file ending in a PDF file that can no longer be opened (tries both
    pikepdf/qpdf and PyMuPDF, depending on which library can handle the
    specific damage).
  - Remove password: removes a file's password protection when the
    password is already known.
  - Recover password: for a genuinely forgotten password -- dictionary
    attack (own password log and/or a wordlist) or brute force by
    character type and length, with an upfront estimate of the
    combination count and duration, plus a cancel button that always
    works.
- New "Password protection" tool, with four separate functions that
  share one set of encryption settings (RC4/AES method, permissions
  password, print/copy/edit permissions):
  - Protect a single file: add a password to a single PDF.
  - Encrypt folder: encrypt all PDF files in a folder, including
    subfolders, with the same password, directly.
  - Encrypt from list: encrypt files based on a CSV list (file
    path;password), each with its own password.
  - Password log: automatically remembers which file was given which
    password -- plaintext, for your own records only, exportable/
    importable as CSV.
- Password fields throughout the program now have a "show" toggle
  between masked and plaintext display.
- "Rotate pages" warms the preview of neighboring pages in the
  background while clicking through -- noticeably smoother paging.
- File dialogs (open/save/choose folder) now remember the last-used
  folder, across the whole program.
- The main window's column widths (tool list/file list/tool area) are
  now remembered between launches; the divider is wider (easier to grab)
  and can no longer be accidentally collapsed to 0.

### Fixed

- Cmd+V (paste) didn't work in dialog text fields (e.g. a password
  prompt) -- only right-click paste worked. Cause: without an Edit menu
  registering the standard Cut/Copy/Paste/Select All shortcuts, macOS
  never registers them at all.
- After exporting via a tool's own "Export as PDF" button (Create PDF,
  Rotate pages, Split pages, Number pages), the main window kept
  thinking there were unsaved changes, and Cmd+S didn't write into the
  just-exported file but asked for a save location again. This also
  made "Close file" (Cmd+W) prompt about unsaved changes unnecessarily
  often.
- Cmd+W didn't close Preferences and other dialog windows.
- Preview sluggishness when switching between pages: all eight tools
  with their own large preview (Rotate, Crop, Redact, Page size, Split,
  Number, Bookmarks, Image cleanup) re-rendered on every page change,
  regardless of which one was actually visible -- noticeably slow with
  many pages.

## [1.9.1] – 2026-09-11

### Fixed

- Important bug: tools with their own preview (Crop pages, Image
  cleanup, Redact, Split pages, Normalize page size, Set bookmarks,
  Number pages, Rotate pages) only refreshed their preview when the page
  selection changed, not on a plain switch between tools. E.g. after
  straightening a page in "Rotate pages" and switching to "Crop pages",
  the old, skewed page kept showing there until a different page was
  selected.

### Added

- Page previews (thumbnails and every tool's preview) are now cached --
  noticeably faster when switching between tools and pages, especially
  for many-page documents.
- "Rotate pages": zoom/pan like the other tools (Ctrl/Cmd+scroll, pinch
  gesture), a tighter reference grid, now also with vertical lines
  (previously only horizontal).
- "Rotate pages": the 90° quick rotation can now also be triggered via
  Cmd+L (counterclockwise) and Cmd+R (clockwise).
- macOS now remembers that the program can open PDF and image files
  (shows up in Finder's "Open With" and stays remembered there) --
  correspondingly via the registry on Windows (current user only,
  untested on real Windows).
- New "Help → User Manual" menu item (Cmd+? resp. F1): opens the manual
  in its own searchable window (Cmd/Ctrl+F) -- no external PDF viewer or
  browser needed, works identically on macOS and Windows.
- Telefonanleitungen.de logo in the About dialog, the help window, and
  the PDF manuals (not on the website version, unambiguous there
  anyway).

## [1.9] – 2026-09-11

### Added

- New "Remove blank pages" tool: searches the selected scope for likely
  blank pages (via ink share) -- typical with automated ADF scanning
  (unprinted back sides, blank separator sheets). Only finds suggestions
  with checkboxes to deselect, doesn't delete anything automatically.
- New "Redact" tool: permanently obscure any number of areas on a page
  -- fully filled rectangles, freely drawn, moved, and resized with the
  mouse, which are actually burned into the image pixels on save (not
  just visually covered). Affected pages are automatically rasterized
  for this, even if they'd otherwise export losslessly as a vector page.
  A "Transfer" button copies one page's rectangles onto further pages --
  handy for recurring information (e.g. a case number at the top of
  every page). The color is selectable in Preferences (default: black).

## [1.8] – 2026-09-11

### Added

- "File → Close file" (Cmd+W resp. Ctrl+W): clears the file list
  without quitting the program -- asks for confirmation if there are
  unsaved changes. The same confirmation now also appears when quitting
  the program if there are unsaved changes (didn't exist before at
  all).
- Files added via drag & drop can now be inserted at a specific spot in
  the already-open file list, instead of always being appended at the
  end -- a blue marker line shows exactly where the insertion will land
  while dragging.

## [1.7] – 2026-09-10

### Added

- New "Set bookmarks" tool: for booklets/books, optionally give each
  page a chapter or sub-chapter title -- automatically becomes a
  bookmark/table of contents (outline) in the PDF file when saving.
  Overview of all bookmarks set so far in page order, click to jump to
  that page.

## [1.6] – 2026-09-10

### Added

- New "Edit metadata" tool: document-wide PDF metadata (title, author,
  provider, product, version, release date, keywords) -- unlike every
  other tool, this applies to the whole document, not per page. Applied
  automatically when saving (title/author+provider/product/version+date
  +keywords flow into the four standard PDF fields title/author/subject/
  keywords), including a text preview. "Save As" automatically suggests
  a filename built from these (e.g. "Gigaset E290 - Bedienungsanleitung
  v1.2 (26-09).pdf"). New preferences: default provider (falls back to
  the most recently used one otherwise) and date format for the release
  date.

### Fixed

- "PDF/A on export" (in the "Shrink PDF & PDF/A" tool) always failed,
  since PDF/A marking tried to overwrite the very file it had just
  written -- pikepdf requires explicit permission for that.

## [1.5] – 2026-09-10

### Added

- New "Image cleanup" tool: for scanned black-and-white/text originals
  -- binarizing (threshold, optionally auto-suggested via Otsu's method)
  and despeckling (removing small dark specks/dust), both steps
  independently toggleable, with a live preview. Binarized pages can
  often be compressed significantly smaller afterwards in "Shrink PDF &
  PDF/A". Despeckle is deliberately implemented without the scipy
  dependency (pure numpy), to keep the app lean.

## [1.4] – 2026-09-09

### Added

- "Rotate pages": new "Detect skew automatically" button -- suggests a
  straightening angle per page in the selected scope via projection-
  profile analysis (condensing text lines into horizontal bands) and sets
  it directly, still adjustable by hand afterward. Pages without a
  reliably detectable line pattern (photos, graphics-heavy pages) are
  left unchanged, with a report at the end. New dependency: numpy (for
  the image analysis).

## [1.3] – 2026-09-09

### Added

- New "Crop pages" tool: crop pages on all four edges by a freely
  chosen amount (e.g. to remove a punch-hole strip or binding margin) --
  unlike "Normalize page size", without scaling, with draggable lines in
  the preview (the cropped-away area is shown darkened) and a live
  display of the resulting size including a format suggestion.
- Every progress dialog now additionally shows "(N of M)" as text, not
  just the bar.
- Note about Windows in the About dialog, README, and all manuals: the
  Windows version is not tested by the author, please report bugs to
  the author (address in the PDF manual).

### Fixed

- Added progress dialogs where they were previously missing:
  "Normalize page size", "Combine pages", and the actual splitting resp.
  auto-alignment in "Split pages".
- Loading progress now counts pages instead of files -- for a single
  many-page file (e.g. a 900-page PDF) the bar previously didn't move at
  all during the whole load.
- A German-only comment (missing its EN translation) in `page_list.py`
  completed.

## [1.2.2] – 2026-09-09

### Fixed

- "Open With …" in Finder did open the app but never loaded the intended
  file -- macOS hands it over as an Apple Event, not a command-line
  argument, which wasn't being caught at all. Now also covers the case
  where the app is already running. On Windows, a file opened via
  double-click/file association is now handled as well.
- "Save" (Cmd+S) always asked for a location, even when exactly one
  existing PDF had been opened -- the app only remembered targets from
  "Save As". Now also adopted as the save target when a single PDF is
  opened; once another file is added, "Save" asks again so nothing gets
  overwritten by accident.

## [1.2.1] – 2026-09-09

### Fixed

- Translation gap in the page list: hints like "→ target 3" or "flipped
  horizontally" stayed German even in the English UI, because
  `pyside6-lupdate` couldn't automatically detect the text inside the
  lambda helper function used there. Missing entries added by hand.
- Windows build made more robust: `pip`'s self-update reliably failed on
  Windows (`pip.exe` can't overwrite itself while running); now invoked via
  `python -m pip`.

## [1.2] – 2026-09-09

### Added

- Multilingual interface: German (default) and English, switchable in the
  new Preferences dialog (`Edit → Preferences …`). A language change takes
  effect after restarting the program.
- Freely selectable measurement unit (millimeters/inches) for "Normalize
  page size", takes effect immediately. Deliberately not tied to the
  system language/region, since the PDFs being edited can come from any
  country.
- "Normalize page size" additionally offers US paper formats (Letter,
  Legal, Executive, Tabloid/Ledger) alongside the DIN A formats — both
  format groups are always available at the same time, independent of the
  measurement unit.

## [1.1] – 2026-09-09

### Added

- New "Combine pages" tool: merge several parts (e.g. A4 scans of an A1
  drawing) into one page via a grid layout, freely draggable, with a fine
  rotation and edge crop per part.
- New "Normalize page size" tool: bring pages to an exact DIN A format or
  a free size in mm, including automatic detection and cropping of black
  scan borders as well as a per-page size suggestion.

### Changed

- `build_windows.bat` switched to `--onefile` (a single exe instead of an
  exe plus a separate `_internal` folder, which otherwise easily looks like
  unimportant clutter and gets accidentally deleted).

### Fixed

- "Split booklet pages": the overwide-page dialog used to run while the
  progress dialog was still open — its window modality blocked input to
  the simultaneously open dialog. All interactive prompts now run
  completely before the progress dialog.
- About dialog: added a copyright line and the GPL warranty disclaimer
  (recommended by GPL-3.0 for interactive programs).

## [1.0] – 2026-09-08

### Added

- First release: a graphical tool for post-processing scanned documents
  (macOS/Windows) with the tools Create PDF, Rotate pages, Split pages,
  automatically reorder booklet pages, Number pages, Split PDF into
  images, Shrink PDF & PDF/A.
