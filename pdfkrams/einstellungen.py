"""
DE: Persistente Anwendungseinstellungen (Sprache, Maßeinheit,
    Datumsformat, Standard-Anbieter, Schwärzungsfarbe) -- über
    QSettings gespeichert (landet automatisch am für macOS/Windows
    jeweils üblichen Ort), an genau dieser Stelle zentral gebündelt.

    Bewusst NICHT aus der Betriebssystem-Sprache/-Region abgeleitet: die
    zu bearbeitenden PDF-Dateien können aus jedem Land stammen, völlig
    unabhängig davon, wie der Rechner selbst eingestellt ist -- ein
    deutscher Nutzer bearbeitet z. B. ganz normal ein US-Letter-Dokument.
    Deshalb hier ausschließlich manuelle Umschaltung, nichts wird
    automatisch anhand der Systemsprache vorbelegt.

EN: Persistent application settings (language, measurement unit, date
    format, default provider, redaction color) --
    stored via QSettings (lands automatically wherever macOS/Windows
    conventionally keep such data), bundled centrally in exactly this
    place.

    Deliberately NOT derived from the OS language/region: the PDF files
    being processed can originate from any country, entirely independent
    of how the computer itself is configured -- e.g. a German user might
    perfectly normally be working on a US Letter document. Hence purely
    manual switching here, nothing is auto-selected from the system
    language.
"""

from __future__ import annotations

import json
import os
from datetime import date

from PySide6.QtCore import QObject, QSettings, Signal

from pdfkrams.core import namensbaukasten as _nb
from pdfkrams.core import schwaerzung as _schwaerzung
from pdfkrams.info import ANBIETER

_ORGANISATION = "Telefonanleitungen.de"
_ANWENDUNG = "MathiasKleinesPDFWerkzeug"

# DE: Sprachcode -> Anzeigename. Weitere Sprachen spaeter einfach
#     ergaenzen (siehe pdfkrams/i18n.py) -- an dieser Liste allein aendert
#     sich dafuer nichts weiter.
# EN: Language code -> display name. Add further languages later simply
#     by extending this (see pdfkrams/i18n.py) -- nothing else about this
#     list needs to change for that.
SPRACHEN: dict[str, str] = {
    "de": "Deutsch",
    "en": "English",
}
STANDARD_SPRACHE = "de"

MASSEINHEITEN: dict[str, str] = {
    "mm": "Millimeter (mm)",
    "in": "Zoll (in)",
}
STANDARD_MASSEINHEIT = "mm"

# DE: Datumsformate (seit 2.0 frei waehlbar, auch eigenes Muster) -- fuer
#     das Releasedatum im Werkzeug "Metadaten bearbeiten", den Namens-
#     baukasten beim Speichern und das Batch-Umbenennen. Code -> Anzeigename;
#     die eigentliche Formatierung steckt in core/namensbaukasten.py.
# EN: Date formats (freely selectable since 2.0, including an own pattern)
#     -- for the release date in the "Edit metadata" tool, the name builder
#     on saving and batch renaming. Code -> display name; the actual
#     formatting lives in core/namensbaukasten.py.
DATUMSFORMATE: dict[str, str] = {code: name for code, (name, _muster) in _nb.DATUMSFORMATE.items()}
STANDARD_DATUMSFORMAT = _nb.STANDARD_DATUMSFORMAT

# DE: Farbe fuers Schwaerzen-Werkzeug, als "#RRGGBB"-Hexcode -- Standard
#     Schwarz, wie in Akten/Verwaltungsschriftgut ueblich.
# EN: Color for the redaction tool, as a "#RRGGBB" hex code -- defaults
#     to black, as customary in case files/administrative records.
STANDARD_SCHWAERZUNGSFARBE = "#000000"


def _hex_zu_rgb(hex_code: str) -> tuple[int, int, int]:
    hex_code = hex_code.lstrip("#")
    return int(hex_code[0:2], 16), int(hex_code[2:4], 16), int(hex_code[4:6], 16)



# DE: Weiterspringen nach dem Bearbeiten einer Seite (seit 2.0): Arten und
#     die Werkzeuge, fuer die es einstellbar ist (Schluessel -> Anzeigename,
#     Anzeigename = Werkzeugname in der Seitenleiste).
# EN: Advance after editing a page (since 2.0): modes and the tools for
#     which it can be configured (key -> display name, display name = tool
#     name in the sidebar).
WEITERSPRINGEN_ARTEN = {
    "aus": "nicht weiterspringen",
    "naechste": "zur nächsten Seite",
    "vorige": "zur vorigen Seite",
    "naechste_markierte": "zur nächsten markierten Seite",
}
STANDARD_WEITERSPRINGEN = "naechste"
# DE: Drehen: Vorgabe AUS -- zweimal 90° fuer 180° muss auf derselben Seite
#     wirken.
# EN: Rotate: default OFF -- clicking 90° twice for 180° must act on the
#     same page.
WEITERSPRINGEN_VORGABEN = {"drehen": "aus"}
WEITERSPRINGEN_WERKZEUGE = {
    "drehen": "Seiten drehen",
    "zerteilen": "Seiten zerteilen",
    "zuschneiden": "Seiten zuschneiden",
    "nummerieren": "Seitenreihenfolge ändern",
    "benennen": "Seiten benennen",
    "bildbereinigung": "Bildbereinigung",
    "seitenmass": "Seitenmaß normieren",
    "lesezeichen": "Lesezeichen setzen",
}

class _Einstellungen(QObject):
    """
    DE: Singleton fuer die laufzeitweiten Einstellungen. Aenderungen
        werden sofort in QSettings gespeichert und ueber Signale an alle
        interessierten Werkzeuge gemeldet (z. B. damit das Seitenmass-
        Werkzeug live auf eine neue Masseinheit umschaltet, ohne dass ein
        Neustart noetig ist).
    EN: Singleton for the runtime-wide settings. Changes are saved to
        QSettings immediately and broadcast via signals to any
        interested tool (e.g. so the page-size tool switches to a new
        measurement unit live, without needing a restart).
    """

    spracheGeaendert = Signal(str)
    masseinheitGeaendert = Signal(str)
    datumsformatGeaendert = Signal(str)
    anbieterStandardGeaendert = Signal(str)
    schwaerzungsfarbeGeaendert = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        # DE: Fuer Tests: eigene INI-Datei per Umgebungsvariable, damit die
        #     echten Einstellungen unberuehrt bleiben.
        # EN: For tests: own INI file via environment variable, so the real
        #     settings stay untouched.
        test_datei = os.environ.get("PDFKRAMS_EINSTELLUNGEN_DATEI")
        if test_datei:
            self._settings = QSettings(test_datei, QSettings.Format.IniFormat)
        else:
            self._settings = QSettings(_ORGANISATION, _ANWENDUNG)
        # DE: core/schwaerzung.py bei Start auf die zuletzt gespeicherte
        #     Farbe bringen (das core-Modul selbst kennt QSettings nicht).
        # EN: Bring core/schwaerzung.py up to the last saved color on
        #     startup (the core module itself doesn't know about QSettings).
        _schwaerzung.farbe_setzen(_hex_zu_rgb(self.schwaerzungsfarbe()))

    def sprache(self) -> str:
        wert = self._settings.value("sprache", STANDARD_SPRACHE)
        return wert if wert in SPRACHEN else STANDARD_SPRACHE

    def sprache_setzen(self, code: str) -> None:
        if code not in SPRACHEN or code == self.sprache():
            return
        self._settings.setValue("sprache", code)
        self.spracheGeaendert.emit(code)

    def masseinheit(self) -> str:
        wert = self._settings.value("masseinheit", STANDARD_MASSEINHEIT)
        return wert if wert in MASSEINHEITEN else STANDARD_MASSEINHEIT

    def masseinheit_setzen(self, code: str) -> None:
        if code not in MASSEINHEITEN or code == self.masseinheit():
            return
        self._settings.setValue("masseinheit", code)
        self.masseinheitGeaendert.emit(code)

    # -- Weiterspringen nach dem Bearbeiten / advance after editing ------

    def weiterspringen(self, werkzeug: str) -> str:
        """DE: Verhalten nach "Anwenden" im Werkzeug `werkzeug` (Schluessel
            aus WEITERSPRINGEN_WERKZEUGE): "aus", "naechste", "vorige" oder
            "naechste_markierte". Vorgabe "naechste".
        EN: Behaviour after "Apply" in tool `werkzeug` (key from
            WEITERSPRINGEN_WERKZEUGE): "aus", "naechste", "vorige" or
            "naechste_markierte". Default "naechste"."""
        vorgabe = WEITERSPRINGEN_VORGABEN.get(werkzeug, STANDARD_WEITERSPRINGEN)
        wert = self._settings.value(f"weiterspringen/{werkzeug}", vorgabe)
        return wert if wert in WEITERSPRINGEN_ARTEN else vorgabe

    def weiterspringen_setzen(self, werkzeug: str, art: str) -> None:
        if art in WEITERSPRINGEN_ARTEN:
            self._settings.setValue(f"weiterspringen/{werkzeug}", art)

    def datumsformat(self) -> str:
        wert = self._settings.value("datumsformat", STANDARD_DATUMSFORMAT)
        return wert if wert in DATUMSFORMATE else STANDARD_DATUMSFORMAT

    def datumsformat_setzen(self, code: str) -> None:
        if code not in DATUMSFORMATE or code == self.datumsformat():
            return
        self._settings.setValue("datumsformat", code)
        self.datumsformatGeaendert.emit(code)

    def datum_formatieren(self, datum: date | str) -> str:
        """DE: Formatiert ein Datum (date oder ISO-(Teil-)Datum "JJJJ-MM")
            nach dem eingestellten Datumsformat (siehe DATUMSFORMATE).
        EN: Formats a date (date or ISO (partial) date "YYYY-MM") according
            to the configured date format (see DATUMSFORMATE)."""
        iso = datum.isoformat() if isinstance(datum, date) else str(datum)
        return _nb.datum_formatieren(iso, self.datumsformat(), self.datumsmuster(), self.sprache())

    def datumsmuster(self) -> str:
        """DE: Eigenes Datumsmuster (fuer Format "eigen"), z. B. "TT.MM.JJJJ".
        EN: Own date pattern (for format "eigen"), e.g. "TT.MM.JJJJ"."""
        return str(self._settings.value("datumsmuster", "JJJJ-MM"))

    def datumsmuster_setzen(self, muster: str) -> None:
        self._settings.setValue("datumsmuster", muster)
        self.datumsformatGeaendert.emit(self.datumsformat())

    # -- Namensbaukasten / name builder (2.0) --------------------------------

    def namens_voreinstellungen(self) -> list:
        """DE: Gespeicherte Namens-Voreinstellungen (core.namensbaukasten.
            Voreinstellung); beim ersten Start die eingebauten. Die Archiv-
            Vorlage ist immer dabei.
        EN: Saved name presets (core.namensbaukasten.Voreinstellung); the
            built-in ones on first start. The archive template is always
            included."""
        roh = self._settings.value("namensVoreinstellungen", "")
        liste = []
        if roh:
            try:
                liste = [_nb.Voreinstellung.aus_dict(d) for d in json.loads(str(roh))]
            except (ValueError, TypeError, AttributeError):
                liste = []
        if not liste:
            liste = _nb.standard_voreinstellungen()
        if not any(v.name == _nb.ARCHIV_NAME for v in liste):
            liste.insert(0, _nb.archiv_voreinstellung())
        return liste

    def namens_voreinstellungen_setzen(self, liste: list) -> None:
        self._settings.setValue("namensVoreinstellungen",
                                json.dumps([v.als_dict() for v in liste], ensure_ascii=False))

    def namens_voreinstellung_aktiv(self) -> str:
        """DE: Name der zuletzt benutzten Voreinstellung.
        EN: Name of the most recently used preset."""
        return str(self._settings.value("namensVoreinstellungAktiv", _nb.ARCHIV_NAME))

    def namens_voreinstellung_aktiv_setzen(self, name: str) -> None:
        self._settings.setValue("namensVoreinstellungAktiv", name)

    def namensbaukasten_beim_speichern(self) -> bool:
        """DE: Ob "Speichern unter" zuerst den Namensbaukasten zeigt.
        EN: Whether "Save As" shows the name builder first."""
        return str(self._settings.value("namensbaukastenBeimSpeichern", "true")).lower() in ("true", "1")

    def namensbaukasten_beim_speichern_setzen(self, aktiv: bool) -> None:
        self._settings.setValue("namensbaukastenBeimSpeichern", "true" if aktiv else "false")

    def anbieter_standard(self) -> str:
        """DE: In den Einstellungen fest hinterlegter Standard-Anbieter
            (z. B. "Telefonanleitungen.de") -- wird beim Metadaten-
            Werkzeug vorbelegt, solange fuer das aktuelle Dokument noch
            kein eigener Anbieter eingetragen wurde. Voreingestellt auf
            ANBIETER aus info.py, aber jederzeit anpassbar/loeschbar.
        EN: A default provider fixed in Preferences (e.g.
            "Telefonanleitungen.de") -- prefills the metadata tool as
            long as the current document hasn't had its own provider
            entered yet. Defaults to ANBIETER from info.py, but can be
            changed/cleared at any time."""
        wert = self._settings.value("anbieterStandard", None)
        return ANBIETER if wert is None else wert

    def anbieter_standard_setzen(self, text: str) -> None:
        if text == self.anbieter_standard():
            return
        self._settings.setValue("anbieterStandard", text)
        self.anbieterStandardGeaendert.emit(text)

    def anbieter_letzter(self) -> str:
        """DE: Zuletzt im Metadaten-Werkzeug eingetragener Anbieter --
            Rueckfallebene, falls kein Standard-Anbieter in den
            Einstellungen hinterlegt ist (siehe anbieter_standard).
        EN: The provider most recently entered in the metadata tool --
            fallback if no default provider is set in Preferences (see
            anbieter_standard)."""
        return self._settings.value("anbieterLetzter", "")

    def anbieter_letzter_setzen(self, text: str) -> None:
        self._settings.setValue("anbieterLetzter", text)

    def schwaerzungsfarbe(self) -> str:
        """DE: Aktuelle Schwaerzungsfarbe als "#RRGGBB"-Hexcode.
        EN: Current redaction color as a "#RRGGBB" hex code."""
        return self._settings.value("schwaerzungsfarbe", STANDARD_SCHWAERZUNGSFARBE)

    def schwaerzungsfarbe_setzen(self, hex_code: str) -> None:
        if hex_code == self.schwaerzungsfarbe():
            return
        self._settings.setValue("schwaerzungsfarbe", hex_code)
        _schwaerzung.farbe_setzen(_hex_zu_rgb(hex_code))
        self.schwaerzungsfarbeGeaendert.emit(hex_code)

    def letzter_ordner(self) -> str:
        """DE: Ordner, in dem der Nutzer zuletzt eine Datei geoeffnet oder
            gespeichert hat -- als Startordner fuer den naechsten Datei-
            dialog, ganz gleich in welchem Werkzeug (siehe
            gui/widgets/datei_dialoge.py). Leerer String, falls noch nie
            etwas gespeichert wurde (QFileDialog faellt dann auf seinen
            eigenen Standardordner zurueck).
        EN: Folder the user most recently opened or saved a file in -- used
            as the starting folder for the next file dialog, in ANY tool
            (see gui/widgets/datei_dialoge.py). Empty string if nothing has
            been saved yet (QFileDialog then falls back to its own default
            folder)."""
        return self._settings.value("letzterOrdner", "")

    def letzter_ordner_setzen(self, pfad: str) -> None:
        self._settings.setValue("letzterOrdner", pfad)

    def splitter_groessen(self) -> list[int] | None:
        """DE: Zuletzt gemerkte Spaltenbreiten des Hauptfenster-Splitters
            (Werkzeugliste/Dateiliste/Werkzeug-Bereich), oder None, falls
            noch nie gespeichert.
        EN: Last remembered column widths of the main window's splitter
            (tool list/file list/tool area), or None if never saved."""
        wert = self._settings.value("splitterGroessen", None)
        return [int(w) for w in wert] if wert else None

    def splitter_groessen_setzen(self, groessen: list[int]) -> None:
        self._settings.setValue("splitterGroessen", groessen)

    def betrachter_geometrie(self):
        """DE: Gemerkte Fenstergeometrie des eigenen Betrachterfensters
            (QByteArray aus saveGeometry) oder None -- damit es auf dem
            zweiten Monitor wieder an derselben Stelle aufgeht.
        EN: Remembered window geometry of the separate viewer window
            (QByteArray from saveGeometry) or None -- so it reopens at
            the same spot on the second monitor."""
        return self._settings.value("betrachterGeometrie", None)

    def betrachter_geometrie_setzen(self, geometrie) -> None:
        self._settings.setValue("betrachterGeometrie", geometrie)

    def ausschiess_vorlagen(self) -> str:
        """DE: Eigene Ausschiess-Vorlagen als JSON-Text (core/ausschiessen.py).
        EN: Own imposition templates as JSON text (core/ausschiessen.py)."""
        wert = self._settings.value("ausschiessVorlagen", "[]")
        return wert if isinstance(wert, str) else "[]"

    def ausschiess_vorlagen_setzen(self, json_text: str) -> None:
        self._settings.setValue("ausschiessVorlagen", json_text)

    def werkzeugliste_sichtbar(self) -> bool:
        """DE: Ob die linke Werkzeugliste eingeblendet ist (F4 bzw.
            Ansicht-Menue) -- ueber Programmstarts hinweg gemerkt.
        EN: Whether the left tool list is shown (F4 resp. the View menu)
            -- remembered across program launches."""
        wert = self._settings.value("werkzeuglisteSichtbar", True)
        return wert in (True, "true", "1", 1)

    def werkzeugliste_sichtbar_setzen(self, sichtbar: bool) -> None:
        self._settings.setValue("werkzeuglisteSichtbar", sichtbar)

    def rotationslinien_farbe(self) -> str:
        """DE: Farbe der Referenzlinien im Dreh-Werkzeug, als Hex-String
            (z. B. "#ff4646") -- ueber Programmstarts hinweg gemerkt, damit
            eine einmal gewaehlte, zur eigenen Seitenfarbe passende Farbe
            nicht bei jedem Start neu gesetzt werden muss.
        EN: Color of the reference lines in the rotate tool, as a hex
            string (e.g. "#ff4646") -- remembered across program launches,
            so a color once chosen to match one's own page color doesn't
            need to be reset on every start."""
        return str(self._settings.value("rotationslinienFarbe", "#ff4646"))

    def rotationslinien_farbe_setzen(self, farbe_hex: str) -> None:
        self._settings.setValue("rotationslinienFarbe", farbe_hex)

    def updates_pruefen(self) -> bool:
        """DE: Ob beim Programmstart im Hintergrund einmal geprueft wird,
            ob eine neuere Version auf GitHub verfuegbar ist (siehe
            core/update_check.py) -- STANDARDMAESSIG AUS. Ist diese
            Einstellung aus, stellt die App ueberhaupt keine
            Internetverbindung her, wie im README beworben.
        EN: Whether the app checks once in the background on startup for
            a newer version on GitHub (see core/update_check.py) --
            OFF BY DEFAULT. With this setting off, the app makes no
            internet connection whatsoever, as advertised in the
            README."""
        wert = self._settings.value("updatesPruefen", False)
        return wert in (True, "true", "1", 1)

    def updates_pruefen_setzen(self, aktiv: bool) -> None:
        self._settings.setValue("updatesPruefen", aktiv)

    def passwort_log(self) -> list[dict]:
        """DE: Liste vergebener PDF-Passwoerter (siehe core/passwort_log.py) --
            als Klartext in QSettings abgelegt, bewusst nicht verschluesselt
            (siehe passwortschutz.py's Docstring).
        EN: List of PDF passwords that have been set (see
            core/passwort_log.py) -- stored as plaintext in QSettings,
            deliberately unencrypted (see passwortschutz.py's docstring)."""
        wert = self._settings.value("passwortLog", [])
        return wert if isinstance(wert, list) else []

    def passwort_log_setzen(self, eintraege: list[dict]) -> None:
        self._settings.setValue("passwortLog", eintraege)

    def ocr_sprachen(self) -> list[str]:
        """DE: Gewaehlte Sprachen der Texterkennung (BCP-47, z. B. "de-DE"),
            Vorgabe Deutsch + Englisch.
        EN: Chosen languages of text recognition (BCP-47, e.g. "de-DE"),
            default German + English."""
        wert = self._settings.value("ocrSprachen", ["de-DE", "en-US"])
        if isinstance(wert, str):
            wert = [wert]  # DE: QSettings liefert Einzelwerte als str / EN: QSettings returns single values as str
        return [str(w) for w in wert] if isinstance(wert, list) and wert else ["de-DE", "en-US"]

    def ocr_sprachen_setzen(self, sprachen: list[str]) -> None:
        self._settings.setValue("ocrSprachen", list(sprachen))

    def autorand(self) -> dict:
        """DE: Gemerkte Einstellungen der automatischen Randerkennung im
            Zuschneiden: Sicherheitsabstand (mm, 0..3), Schieflage
            geraderuecken, Raender je Seite. Fehlende Werte -> Vorgabe.
        EN: Remembered settings of the automatic border detection in the
            crop tool: safety margin (mm, 0..3), straighten skew, borders
            per page. Missing values -> default."""
        def _bool(schluessel: str) -> bool:
            return str(self._settings.value(schluessel, "false")).lower() in ("true", "1")
        try:
            abstand = float(self._settings.value("autorand/sicherheitMm", 0.0))
        except (TypeError, ValueError):
            abstand = 0.0
        return {"sicherheit_mm": max(0.0, min(3.0, abstand)),
                "schieflage": _bool("autorand/schieflage"),
                "je_seite": _bool("autorand/jeSeite")}

    def autorand_setzen(self, sicherheit_mm: float, schieflage: bool, je_seite: bool) -> None:
        self._settings.setValue("autorand/sicherheitMm", float(sicherheit_mm))
        self._settings.setValue("autorand/schieflage", bool(schieflage))
        self._settings.setValue("autorand/jeSeite", bool(je_seite))

    def stempel_vorgaben(self) -> dict:
        """DE: Zuletzt benutzte Einstellungen des Werkzeugs "Seitenzahlen
            und Stempel" (Vorlage, Schrift, Groesse, Farbe, Lage, ...) --
            als JSON-Text abgelegt; Fehler/leer -> leeres dict.
        EN: Last used settings of the "Page numbers and stamps" tool
            (template, font, size, colour, position, ...) -- stored as
            JSON text; errors/empty -> empty dict."""
        import json
        try:
            wert = json.loads(str(self._settings.value("stempelVorgaben", "") or "{}"))
        except (TypeError, ValueError):
            return {}
        return wert if isinstance(wert, dict) else {}

    def stempel_vorgaben_setzen(self, vorgaben: dict) -> None:
        import json
        self._settings.setValue("stempelVorgaben", json.dumps(vorgaben, ensure_ascii=False))


# DE: Eine einzige, geteilte Instanz fuer die ganze App -- wie bei
#     pdfkrams/info.py bewusst als Modul-Singleton statt Dependency
#     Injection, da es sich um globale, seltene Einstellungen handelt.
# EN: One single shared instance for the whole app -- like
#     pdfkrams/info.py, deliberately a module-level singleton instead of
#     dependency injection, since these are global, infrequently-changed
#     settings.
einstellungen = _Einstellungen()
