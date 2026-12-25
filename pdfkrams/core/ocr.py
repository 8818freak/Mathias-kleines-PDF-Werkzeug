"""
DE: Texterkennung (OCR) mit Bordmitteln des Betriebssystems -- ohne
    eigene Erkennungs-Engine im Programm:
      - macOS: Apple Vision (VNRecognizeTextRequest) ueber pyobjc,
      - Windows: Windows.Media.Ocr ueber die PyWinRT-Pakete (winrt-*),
      - Linux/sonst: Tesseract, aber NUR wenn das Programm `tesseract`
        bereits installiert ist (wird nie mitgeliefert).
    Bewusst Qt-frei; alle Rechtecke sind Anteile 0..1 des uebergebenen
    Bildes mit Ursprung OBEN LINKS (wie ueberall im Programm).

EN: Text recognition (OCR) using the operating system's built-in means --
    no recognition engine of our own inside the program:
      - macOS: Apple Vision (VNRecognizeTextRequest) via pyobjc,
      - Windows: Windows.Media.Ocr via the PyWinRT packages (winrt-*),
      - Linux/other: Tesseract, but ONLY if the `tesseract` program is
        already installed (never bundled).
    Deliberately Qt-free; all rectangles are fractions 0..1 of the given
    image with origin at the TOP LEFT (as everywhere in the program).
"""

from __future__ import annotations

import io
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field

from PIL import Image

Rechteck = tuple[float, float, float, float]

# DE: Vorgabe-Sprachen, wenn der Aufrufer keine angibt.
# EN: Default languages when the caller gives none.
STANDARD_SPRACHEN = ["de-DE", "en-US"]


@dataclass
class Erkannt:
    """
    DE: Eine erkannte Textzeile. `rechteck` = (x0, y0, x1, y1) als Anteile
        0..1 des Bildes, Ursprung oben links. `konfidenz` 0..1 oder None,
        wenn das Backend keine liefert (Windows). `woerter` = Liste von
        (Text, Rechteck); leer, wenn das Backend keine Wortrahmen kennt.
    EN: One recognized text line. `rechteck` = (x0, y0, x1, y1) as
        fractions 0..1 of the image, origin top left. `konfidenz` 0..1 or
        None if the backend provides none (Windows). `woerter` = list of
        (text, rectangle); empty if the backend knows no word boxes.
    """

    text: str
    rechteck: Rechteck
    konfidenz: float | None = None
    woerter: list[tuple[str, Rechteck]] = field(default_factory=list)


class OcrFehler(RuntimeError):
    """DE: Erkennung nicht moeglich/fehlgeschlagen (Text ist deutsch, fuer die Anzeige).
    EN: Recognition not possible/failed (message is German, for display)."""


def _nfc(text: str) -> str:
    """DE: Umlaute einheitlich zusammengesetzt (Vision liefert teils zerlegte Zeichen).
    EN: Umlauts uniformly composed (Vision sometimes returns decomposed characters)."""
    return unicodedata.normalize("NFC", text)


def _klemmen(r: Rechteck) -> Rechteck:
    """DE: Rechteck normalisieren und auf 0..1 begrenzen.
    EN: Normalize the rectangle and clamp it to 0..1."""
    x0, y0, x1, y1 = r
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    return (max(0.0, min(1.0, x0)), max(0.0, min(1.0, y0)),
            max(0.0, min(1.0, x1)), max(0.0, min(1.0, y1)))


def _woerter_mit_positionen(text: str) -> list[tuple[str, int, int]]:
    """DE: Woerter (durch Leerraum getrennt) mit Start/Laenge in UTF-16-
        Einheiten -- NSString/WinRT zaehlen so, nicht in Python-Zeichen.
    EN: Words (separated by whitespace) with start/length in UTF-16 units
        -- NSString/WinRT count that way, not in Python characters."""
    ergebnis: list[tuple[str, int, int]] = []
    pos16 = 0
    wort = ""
    start16 = 0
    for zeichen in text:
        breite = 2 if ord(zeichen) > 0xFFFF else 1
        if zeichen.isspace():
            if wort:
                ergebnis.append((wort, start16, pos16 - start16))
                wort = ""
        else:
            if not wort:
                start16 = pos16
            wort += zeichen
        pos16 += breite
    if wort:
        ergebnis.append((wort, start16, pos16 - start16))
    return ergebnis


def _passende_sprachen(gewuenscht: list[str] | None, verfuegbar: list[str]) -> list[str]:
    """DE: Gewuenschte Codes auf vom Backend unterstuetzte abbilden -- exakt,
        sonst ueber die Hauptsprache ("de" passt zu "de-DE"). Reihenfolge
        der Wunschliste bleibt erhalten, Unbekanntes faellt weg.
    EN: Map requested codes onto ones the backend supports -- exactly,
        otherwise via the primary language ("de" matches "de-DE"). The
        order of the request list is kept, unknown ones are dropped."""
    if not gewuenscht:
        gewuenscht = STANDARD_SPRACHEN
    ergebnis: list[str] = []
    klein = {v.lower(): v for v in verfuegbar}
    for code in gewuenscht:
        treffer = klein.get(code.lower())
        if treffer is None:
            haupt = code.split("-")[0].lower()
            treffer = next((v for v in verfuegbar if v.split("-")[0].lower() == haupt), None)
        if treffer is not None and treffer not in ergebnis:
            ergebnis.append(treffer)
    return ergebnis


# ---------------------------------------------------------------------------
# DE: macOS -- Apple Vision
# EN: macOS -- Apple Vision
# ---------------------------------------------------------------------------

class _VisionBackend:
    """DE: Texterkennung ueber Apple Vision (macOS 10.15+, Sprachauswahl ab 11).
    EN: Text recognition via Apple Vision (macOS 10.15+, language choice from 11)."""

    name = "Apple Vision"

    def __init__(self) -> None:
        import objc  # noqa: F401  (pyobjc-core)
        import Quartz  # noqa: F401
        import Vision

        self._Vision = Vision
        self._sprachen: list[str] | None = None

    def _anfrage(self):
        Vision = self._Vision
        anfrage = Vision.VNRecognizeTextRequest.alloc().init()
        anfrage.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        anfrage.setUsesLanguageCorrection_(True)
        return anfrage

    def sprachen(self) -> list[str]:
        if self._sprachen is None:
            anfrage = self._anfrage()
            try:
                liste, _fehler = anfrage.supportedRecognitionLanguagesAndReturnError_(None)
            except AttributeError:
                # DE: Aeltere macOS-Versionen (Klassenmethode je Revision).
                # EN: Older macOS versions (class method per revision).
                liste, _fehler = self._Vision.VNRecognizeTextRequest \
                    .supportedRecognitionLanguagesForTextRecognitionLevel_revision_error_(
                        self._Vision.VNRequestTextRecognitionLevelAccurate,
                        self._Vision.VNRecognizeTextRequestRevision1, None)
            self._sprachen = [str(s) for s in (liste or [])]
        return list(self._sprachen)

    @staticmethod
    def _cgimage(bild: Image.Image):
        """DE: PIL-Bild -> CGImage (unkomprimiert, RGB 8 Bit, ohne Alpha).
        EN: PIL image -> CGImage (uncompressed, RGB 8 bit, no alpha)."""
        import Quartz
        from Foundation import NSData

        rgb = bild.convert("RGB")
        breite, hoehe = rgb.size
        daten = rgb.tobytes()
        # DE: NSData kopiert die Bytes -- so lebt der Puffer so lange wie das CGImage.
        # EN: NSData copies the bytes -- so the buffer lives as long as the CGImage.
        anbieter = Quartz.CGDataProviderCreateWithCFData(NSData.dataWithBytes_length_(daten, len(daten)))
        farbraum = Quartz.CGColorSpaceCreateDeviceRGB()
        cg = Quartz.CGImageCreate(
            breite, hoehe, 8, 24, breite * 3, farbraum,
            Quartz.kCGImageAlphaNone | Quartz.kCGBitmapByteOrderDefault,
            anbieter, None, False, Quartz.kCGRenderingIntentDefault,
        )
        if cg is None:
            # DE: Rueckfall ueber PNG, falls CGImageCreate etwas nicht mag.
            # EN: Fallback via PNG in case CGImageCreate dislikes something.
            puffer = io.BytesIO()
            rgb.save(puffer, format="PNG")
            roh = puffer.getvalue()
            nsdata = NSData.dataWithBytes_length_(roh, len(roh))
            quelle = Quartz.CGImageSourceCreateWithData(nsdata, None)
            cg = Quartz.CGImageSourceCreateImageAtIndex(quelle, 0, None)
        return cg

    @staticmethod
    def _rechteck(box) -> Rechteck:
        """DE: Vision-Rahmen (normiert, Ursprung UNTEN links) -> oben links.
        EN: Vision box (normalized, origin BOTTOM left) -> top left."""
        x, y = box.origin.x, box.origin.y
        b, h = box.size.width, box.size.height
        return _klemmen((x, 1.0 - (y + h), x + b, 1.0 - y))

    def erkennen(self, bild: Image.Image, sprachen: list[str] | None) -> list[Erkannt]:
        import objc

        Vision = self._Vision
        with objc.autorelease_pool():
            anfrage = self._anfrage()
            codes = _passende_sprachen(sprachen, self.sprachen())
            if codes:
                anfrage.setRecognitionLanguages_(codes)
            cg = self._cgimage(bild)
            handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, {})
            ok, fehler = handler.performRequests_error_([anfrage], None)
            if not ok:
                raise OcrFehler(f"Apple Vision: {fehler}")
            ergebnis: list[Erkannt] = []
            for beobachtung in anfrage.results() or []:
                kandidaten = beobachtung.topCandidates_(1)
                if not kandidaten:
                    continue
                kandidat = kandidaten[0]
                roh = str(kandidat.string())
                if not roh.strip():
                    continue
                woerter: list[tuple[str, Rechteck]] = []
                for wort, start, laenge in _woerter_mit_positionen(roh):
                    try:
                        teil, _f = kandidat.boundingBoxForRange_error_((start, laenge), None)
                    except Exception:  # noqa: BLE001 -- DE: Wortrahmen optional / EN: word boxes optional
                        teil = None
                    if teil is not None:
                        woerter.append((_nfc(wort), self._rechteck(teil.boundingBox())))
                ergebnis.append(Erkannt(
                    text=_nfc(roh.strip()),
                    rechteck=self._rechteck(beobachtung.boundingBox()),
                    konfidenz=float(kandidat.confidence()),
                    woerter=woerter,
                ))
        return ergebnis


# ---------------------------------------------------------------------------
# DE: Windows -- Windows.Media.Ocr (PyWinRT)
# EN: Windows -- Windows.Media.Ocr (PyWinRT)
# ---------------------------------------------------------------------------

class _WindowsBackend:
    """DE: Texterkennung ueber Windows.Media.Ocr (Windows 10+). Die Sprachen
        sind die in Windows installierten OCR-Sprachpakete (Einstellungen >
        Zeit und Sprache > Sprache). Liefert keine Konfidenz.
    EN: Text recognition via Windows.Media.Ocr (Windows 10+). Languages are
        the OCR language packs installed in Windows (Settings > Time &
        language > Language). Provides no confidence."""

    name = "Windows OCR"

    def __init__(self) -> None:
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine

        self._Language = Language
        self._SoftwareBitmap = SoftwareBitmap
        self._BitmapPixelFormat = BitmapPixelFormat
        self._BitmapAlphaMode = BitmapAlphaMode
        self._OcrEngine = OcrEngine
        self._engines: dict[str, object] = {}
        if not self.sprachen():
            raise OcrFehler("Unter Windows ist kein OCR-Sprachpaket installiert "
                            "(Einstellungen > Zeit und Sprache > Sprache).")

    def sprachen(self) -> list[str]:
        return [str(s.language_tag) for s in self._OcrEngine.available_recognizer_languages]

    def _engine(self, code: str | None):
        schluessel = code or ""
        if schluessel not in self._engines:
            engine = None
            if code:
                engine = self._OcrEngine.try_create_from_language(self._Language(code))
            if engine is None:
                engine = self._OcrEngine.try_create_from_user_profile_languages()
            if engine is None:
                raise OcrFehler("Windows OCR konnte nicht gestartet werden.")
            self._engines[schluessel] = engine
        return self._engines[schluessel]

    def _im_thread(self, funktion):
        """DE: WinRT-Aufrufe in einem eigenen MTA-Thread ausfuehren --
            `.get()` auf einer IAsyncOperation darf nicht im (Qt-)STA-
            Hauptthread blockieren.
        EN: Run WinRT calls in a separate MTA thread -- `.get()` on an
            IAsyncOperation must not block in the (Qt) STA main thread."""
        import threading

        ergebnis: dict[str, object] = {}

        def lauf() -> None:
            try:
                try:
                    from winrt.runtime import ApartmentType, init_apartment
                    init_apartment(ApartmentType.MULTI_THREADED)
                except Exception:  # noqa: BLE001 -- DE: evtl. schon initialisiert / EN: maybe already initialized
                    pass
                ergebnis["wert"] = funktion()
            except BaseException as fehler:  # noqa: BLE001
                ergebnis["fehler"] = fehler

        faden = threading.Thread(target=lauf, daemon=True)
        faden.start()
        faden.join()
        if "fehler" in ergebnis:
            raise ergebnis["fehler"]  # type: ignore[misc]
        return ergebnis.get("wert")

    def erkennen(self, bild: Image.Image, sprachen: list[str] | None) -> list[Erkannt]:
        codes = _passende_sprachen(sprachen, self.sprachen())
        # DE: Windows erkennt je Engine nur EINE Sprache -- die erste
        #     gewaehlte nehmen (lateinische Sprachen erkennen sich
        #     gegenseitig ohnehin weitgehend mit).
        # EN: Windows recognizes only ONE language per engine -- take the
        #     first chosen one (Latin-script languages largely recognize
        #     each other anyway).
        code = codes[0] if codes else None

        rgb = bild.convert("RGB")
        maximal = int(self._OcrEngine.max_image_dimension or 0)
        faktor = 1.0
        if maximal and max(rgb.size) > maximal:
            faktor = maximal / max(rgb.size)
            rgb = rgb.resize((max(1, int(rgb.width * faktor)), max(1, int(rgb.height * faktor))),
                             Image.Resampling.LANCZOS)
        breite, hoehe = rgb.size
        r, g, b = rgb.split()
        bgra = Image.merge("RGBA", (b, g, r, Image.new("L", rgb.size, 255))).tobytes()

        def lauf():
            bitmap = self._SoftwareBitmap.create_copy_from_buffer(
                bgra, self._BitmapPixelFormat.BGRA8, breite, hoehe, self._BitmapAlphaMode.PREMULTIPLIED)
            return self._engine(code).recognize_async(bitmap).get()

        resultat = self._im_thread(lauf)
        ergebnis: list[Erkannt] = []
        for zeile in resultat.lines:
            woerter: list[tuple[str, Rechteck]] = []
            for wort in zeile.words:
                rr = wort.bounding_rect
                woerter.append((_nfc(str(wort.text)), _klemmen((
                    rr.x / breite, rr.y / hoehe, (rr.x + rr.width) / breite, (rr.y + rr.height) / hoehe))))
            if not woerter:
                continue
            x0 = min(w[1][0] for w in woerter)
            y0 = min(w[1][1] for w in woerter)
            x1 = max(w[1][2] for w in woerter)
            y1 = max(w[1][3] for w in woerter)
            ergebnis.append(Erkannt(text=_nfc(str(zeile.text)), rechteck=(x0, y0, x1, y1),
                                    konfidenz=None, woerter=woerter))
        return ergebnis


# ---------------------------------------------------------------------------
# DE: Linux/sonst -- Tesseract (nur wenn installiert)
# EN: Linux/other -- Tesseract (only if installed)
# ---------------------------------------------------------------------------

# DE: BCP-47 <-> Tesseract-Sprachcodes (die gaengigen; Rest unveraendert).
# EN: BCP-47 <-> Tesseract language codes (the common ones; rest unchanged).
_TESSERACT_CODES = {
    "deu": "de-DE", "eng": "en-US", "fra": "fr-FR", "ita": "it-IT", "spa": "es-ES",
    "por": "pt-BR", "nld": "nl-NL", "dan": "da-DK", "swe": "sv-SE", "nor": "nb-NO",
    "fin": "fi-FI", "pol": "pl-PL", "ces": "cs-CZ", "slk": "sk-SK", "hun": "hu-HU",
    "ron": "ro-RO", "tur": "tr-TR", "rus": "ru-RU", "ukr": "uk-UA", "ell": "el-GR",
    "chi_sim": "zh-Hans", "chi_tra": "zh-Hant", "jpn": "ja-JP", "kor": "ko-KR",
    "deu_frak": "de-DE-frak",
}


class _TesseractBackend:
    """DE: Texterkennung ueber ein bereits installiertes Tesseract (TSV-Ausgabe).
    EN: Text recognition via an already installed Tesseract (TSV output)."""

    name = "Tesseract"

    def __init__(self) -> None:
        self._programm = shutil.which("tesseract")
        if not self._programm:
            raise OcrFehler("Für die Texterkennung unter Linux bitte Tesseract installieren "
                            "(z. B. „sudo apt install tesseract-ocr tesseract-ocr-deu“).")
        self._codes: dict[str, str] | None = None

    def _sprachcodes(self) -> dict[str, str]:
        """DE: BCP-47 -> Tesseract-Code der installierten Sprachdaten.
        EN: BCP-47 -> Tesseract code of the installed language data."""
        if self._codes is None:
            self._codes = {}
            try:
                ausgabe = subprocess.run([self._programm, "--list-langs"], capture_output=True,
                                         text=True, timeout=30).stdout
            except (OSError, subprocess.SubprocessError):
                ausgabe = ""
            for zeile in ausgabe.splitlines()[1:]:
                code = zeile.strip()
                if not code or code in ("osd", "equ"):
                    continue
                self._codes[_TESSERACT_CODES.get(code, code)] = code
        return self._codes

    def sprachen(self) -> list[str]:
        return list(self._sprachcodes())

    def erkennen(self, bild: Image.Image, sprachen: list[str] | None) -> list[Erkannt]:
        codes = self._sprachcodes()
        gewaehlt = [codes[c] for c in _passende_sprachen(sprachen, list(codes))]
        puffer = io.BytesIO()
        bild.convert("RGB").save(puffer, format="PNG")
        befehl = [self._programm, "stdin", "stdout"]
        if gewaehlt:
            befehl += ["-l", "+".join(gewaehlt)]
        befehl.append("tsv")
        try:
            lauf = subprocess.run(befehl, input=puffer.getvalue(), capture_output=True, timeout=600)
        except (OSError, subprocess.SubprocessError) as fehler:
            raise OcrFehler(f"Tesseract: {fehler}") from fehler
        if lauf.returncode != 0:
            raise OcrFehler("Tesseract: " + lauf.stderr.decode("utf-8", "replace").strip()[-300:])
        breite, hoehe = bild.size
        zeilen: dict[tuple[str, str, str, str], list[tuple[str, Rechteck, float]]] = {}
        for zeile in lauf.stdout.decode("utf-8", "replace").splitlines()[1:]:
            teile = zeile.split("\t")
            if len(teile) < 12 or teile[0] != "5":
                continue
            text = teile[11].strip()
            if not text:
                continue
            links, oben, b, h = (int(teile[6]), int(teile[7]), int(teile[8]), int(teile[9]))
            try:
                konf = max(0.0, float(teile[10])) / 100.0
            except ValueError:
                konf = 0.0
            schluessel = (teile[1], teile[2], teile[3], teile[4])
            zeilen.setdefault(schluessel, []).append((_nfc(text), _klemmen((
                links / breite, oben / hoehe, (links + b) / breite, (oben + h) / hoehe)), konf))
        ergebnis: list[Erkannt] = []
        for woerter in zeilen.values():
            ergebnis.append(Erkannt(
                text=" ".join(w[0] for w in woerter),
                rechteck=(min(w[1][0] for w in woerter), min(w[1][1] for w in woerter),
                          max(w[1][2] for w in woerter), max(w[1][3] for w in woerter)),
                konfidenz=sum(w[2] for w in woerter) / len(woerter),
                woerter=[(w[0], w[1]) for w in woerter],
            ))
        return ergebnis


# ---------------------------------------------------------------------------
# DE: Oeffentliche Schnittstelle
# EN: Public interface
# ---------------------------------------------------------------------------

_backend: object | None = None
_backend_fehler: str | None = None


def _backend_holen():
    """DE: Backend einmalig fuer die Plattform anlegen (Fehlertext merken).
    EN: Create the platform's backend once (remember the error text)."""
    global _backend, _backend_fehler
    if _backend is None and _backend_fehler is None:
        try:
            if sys.platform == "darwin":
                try:
                    _backend = _VisionBackend()
                except ImportError:
                    raise OcrFehler("Apple Vision ist nicht verfügbar (pyobjc-framework-Vision fehlt).")
            elif sys.platform == "win32":
                try:
                    _backend = _WindowsBackend()
                except ImportError:
                    raise OcrFehler("Windows OCR ist nicht verfügbar (Python-Pakete „winrt“ fehlen).")
            else:
                _backend = _TesseractBackend()
        except OcrFehler as fehler:
            _backend_fehler = str(fehler)
        except Exception as fehler:  # noqa: BLE001 -- DE: nie das Programm abschiessen / EN: never crash the program
            _backend_fehler = f"Texterkennung nicht verfügbar: {fehler}"
    return _backend


def verfuegbar() -> tuple[bool, str]:
    """
    DE: Ob die Texterkennung auf diesem Rechner nutzbar ist. Liefert
        (True, Name des Backends) bzw. (False, deutscher Hinweis, warum
        nicht -- z. B. „Für die Texterkennung unter Linux bitte Tesseract
        installieren …“).
    EN: Whether text recognition is usable on this computer. Returns
        (True, backend name) or (False, German hint why not -- e.g.
        "please install Tesseract on Linux …").
    """
    backend = _backend_holen()
    if backend is None:
        return False, _backend_fehler or "Texterkennung nicht verfügbar."
    return True, backend.name


def sprachen() -> list[str]:
    """DE: Vom Backend unterstuetzte Sprachen als BCP-47-Codes (z. B.
        "de-DE", "en-US"); leer, wenn keine Texterkennung verfuegbar ist.
    EN: Languages supported by the backend as BCP-47 codes (e.g. "de-DE",
        "en-US"); empty if no text recognition is available."""
    backend = _backend_holen()
    if backend is None:
        return []
    try:
        return backend.sprachen()
    except Exception:  # noqa: BLE001
        return []


def erkennen(bild: Image.Image, sprachen: list[str] | None = None) -> list[Erkannt]:
    """
    DE: Text in `bild` erkennen, zeilenweise (mit Wortrahmen, soweit das
        Backend sie liefert). `sprachen` = BCP-47-Codes in Wunsch-
        reihenfolge (None = Deutsch + Englisch); nicht unterstuetzte
        werden ignoriert. Wirft OcrFehler, wenn keine Texterkennung
        verfuegbar ist oder sie scheitert.
    EN: Recognize text in `bild`, line by line (with word boxes as far as
        the backend provides them). `sprachen` = BCP-47 codes in order of
        preference (None = German + English); unsupported ones are
        ignored. Raises OcrFehler if no text recognition is available or
        it fails.
    """
    backend = _backend_holen()
    if backend is None:
        raise OcrFehler(_backend_fehler or "Texterkennung nicht verfügbar.")
    if bild.width < 2 or bild.height < 2:
        return []
    return backend.erkennen(bild, sprachen)
