"""
DE: Namensbaukasten -- setzt einen Dateinamen aus waehlbaren Namensteilen
    (Geraet, Dokumentart, Version, Sprachen, Ausgabedatum, ... aus den
    Archivangaben, siehe core/archivangaben.py) zusammen. Jeder Teil hat
    eine Position (Ziffer), einen optionalen Vorsatz (z. B. "V " vor der
    Version) und einen Trenner, der hinter ihm steht, wenn noch ein
    weiterer, nicht leerer Teil folgt. Mehrere benannte Voreinstellungen;
    eingebaut ist das Telefonanleitungen-Archivschema
    `<Geraet> <Dokumentart> [V x.y] [Sprachkennungen] JJJJ-MM`.
    Dazu die frei waehlbaren Datumsformate (auch fuer Teil-Daten wie
    "1998-05" ohne Tag). Keine Qt-Abhaengigkeit.

EN: Name builder -- assembles a file name from selectable name parts
    (device, document type, version, languages, issue date, ... from the
    archive details, see core/archivangaben.py). Every part has a position
    (digit), an optional prefix (e.g. "V " before the version) and a
    separator that follows it if another non-empty part comes after.
    Several named presets; built in is the Telefonanleitungen archive
    scheme `<device> <doc type> [V x.y] [language tags] YYYY-MM`.
    Plus the freely selectable date formats (also for partial dates like
    "1998-05" without a day). No Qt dependency.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from . import archivangaben

# DE: Verfuegbare Namensteile: Schluessel -> deutsche Bezeichnung (in der
#     Oberflaeche per tr() uebersetzt). Die Archivfelder kommen aus
#     core/archivangaben.py, dazu ein paar allgemeine Teile.
# EN: Available name parts: key -> German label (translated in the UI via
#     tr()). The archive fields come from core/archivangaben.py, plus a few
#     general parts.
TEILE: dict[str, str] = {
    **{k: archivangaben.BEZEICHNUNG[k] for k in archivangaben.SCHLUESSEL},
    "titel": "Titel",
    "freitext": "Freier Text",
    "originalname": "Bisheriger Dateiname",
    "nummer": "Laufende Nummer",
}

# DE: Datumsformate: Code -> (Anzeigename, Muster). Muster-Bausteine:
#     JJJJ, JJ, MMMM (Monat ausgeschrieben), MMM (Dreibuchstabenkuerzel),
#     MM, TT -- alles andere bleibt woertlich stehen.
# EN: Date formats: code -> (display name, pattern). Pattern tokens:
#     JJJJ, JJ, MMMM (month written out), MMM (three-letter abbreviation),
#     MM, TT -- everything else is kept literally.
DATUMSFORMATE: dict[str, tuple[str, str]] = {
    "jjjj-mm": ("JJJJ-MM (z. B. 1998-05)", "JJJJ-MM"),
    "jj-mm": ("JJ-MM (z. B. 98-05)", "JJ-MM"),
    "jjjj-mm-tt": ("JJJJ-MM-TT (z. B. 1998-05-17)", "JJJJ-MM-TT"),
    "tt.mm.jj": ("TT.MM.JJ (z. B. 17.05.98)", "TT.MM.JJ"),
    "tt.mm.jjjj": ("TT.MM.JJJJ (z. B. 17.05.1998)", "TT.MM.JJJJ"),
    "mm.jjjj": ("MM.JJJJ (z. B. 05.1998)", "MM.JJJJ"),
    "mm-jj": ("MM-JJ (z. B. 05-98)", "MM-JJ"),
    "monat jjjj": ("Monat ausgeschrieben (z. B. Mai 1998)", "MMMM JJJJ"),
    "mon jjjj": ("Dreibuchstabenkürzel (z. B. Mai 1998 / Okt 1998)", "MMM JJJJ"),
    "mon jj": ("Kürzel kurz (z. B. Okt 98)", "MMM JJ"),
    "jjjj": ("Nur Jahr (z. B. 1998)", "JJJJ"),
    "jjjjmmtt": ("JJJJMMTT (z. B. 19980517)", "JJJJMMTT"),
    "eigen": ("Eigenes Muster …", ""),
}
STANDARD_DATUMSFORMAT = "jjjj-mm"

_MONATE = {
    "de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
           "September", "Oktober", "November", "Dezember"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"),
}
_KUERZEL = {
    "de": ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
}
# DE: Englische Bausteine werden auf die deutschen abgebildet.
# EN: English tokens are mapped onto the German ones.
_TOKEN = re.compile(r"JJJJ|YYYY|JJ|YY|MMMM|MMM|MM|TT|DD")
_TOKEN_NORMAL = {"YYYY": "JJJJ", "YY": "JJ", "DD": "TT"}
_UNZULAESSIG = re.compile(r'[/\\:*?"<>|\x00-\x1f]')


def muster_fuer(code: str, eigenes_muster: str = "") -> str:
    """DE: Muster zu einem Formatcode ("eigen" -> eigenes Muster).
    EN: Pattern for a format code ("eigen" -> own pattern)."""
    if code == "eigen":
        return eigenes_muster or "JJJJ-MM"
    return DATUMSFORMATE.get(code, DATUMSFORMATE[STANDARD_DATUMSFORMAT])[1]


def datum_formatieren(iso: str, code: str = STANDARD_DATUMSFORMAT, eigenes_muster: str = "",
                      sprache: str = "de") -> str:
    """
    DE: Formatiert ein ISO-(Teil-)Datum ("JJJJ", "JJJJ-MM" oder
        "JJJJ-MM-TT") nach einem Formatcode. Fehlt der Tag bzw. Monat,
        verschwindet dieser Baustein samt dem angrenzenden Trennzeichen
        ("TT.MM.JJJJ" mit "1998-05" -> "05.1998"). Leere/ungueltige Eingabe
        -> leerer Text.
    EN: Formats an ISO (partial) date ("YYYY", "YYYY-MM" or "YYYY-MM-DD")
        according to a format code. If the day resp. month is missing, that
        token disappears together with the adjacent separator
        ("TT.MM.JJJJ" with "1998-05" -> "05.1998"). Empty/invalid input ->
        empty text.
    """
    m = re.fullmatch(r"\s*(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?\s*", iso or "")
    if not m:
        return ""
    jahr = int(m.group(1))
    monat = int(m.group(2)) if m.group(2) else None
    tag = int(m.group(3)) if m.group(3) else None
    if monat is not None and not 1 <= monat <= 12:
        return ""
    sprache = sprache if sprache in _MONATE else "de"
    muster = muster_fuer(code, eigenes_muster)

    # DE: In Bausteine und woertliche Stuecke zerlegen.
    # EN: Split into tokens and literal pieces.
    stuecke: list[tuple[str, str]] = []  # (art, text): art = "t" Baustein / token, "l" woertlich / literal
    pos = 0
    for treffer in _TOKEN.finditer(muster):
        if treffer.start() > pos:
            stuecke.append(("l", muster[pos:treffer.start()]))
        stuecke.append(("t", _TOKEN_NORMAL.get(treffer.group(0), treffer.group(0))))
        pos = treffer.end()
    if pos < len(muster):
        stuecke.append(("l", muster[pos:]))

    def fehlt(baustein: str) -> bool:
        return (baustein == "TT" and tag is None) or (baustein in ("MM", "MMM", "MMMM") and monat is None)

    # DE: Fehlende Bausteine samt angrenzendem Trenner entfernen.
    # EN: Remove missing tokens together with an adjacent separator.
    i = 0
    while i < len(stuecke):
        art, text = stuecke[i]
        if art == "t" and fehlt(text):
            del stuecke[i]
            # DE: Steht danach noch ein Baustein, den folgenden Trenner
            #     entfernen, sonst den vorangehenden.
            # EN: If another token follows, remove the following
            #     separator, otherwise the preceding one.
            if i < len(stuecke) - 1 and stuecke[i][0] == "l":
                del stuecke[i]
            elif i > 0 and stuecke[i - 1][0] == "l":
                del stuecke[i - 1]
                i -= 1
            continue
        i += 1

    teile = []
    for art, text in stuecke:
        if art == "l":
            teile.append(text)
        elif text == "JJJJ":
            teile.append(f"{jahr:04d}")
        elif text == "JJ":
            teile.append(f"{jahr % 100:02d}")
        elif text == "MMMM":
            teile.append(_MONATE[sprache][monat - 1])
        elif text == "MMM":
            teile.append(_KUERZEL[sprache][monat - 1])
        elif text == "MM":
            teile.append(f"{monat:02d}")
        elif text == "TT":
            teile.append(f"{tag:02d}")
    return "".join(teile).strip()


@dataclass
class Namensteil:
    """DE: Ein Baustein des Namens. `position` 0 = nicht verwendet.
    EN: One building block of the name. `position` 0 = not used."""

    feld: str
    position: int = 0
    vorsatz: str = ""
    trenner: str = " "


@dataclass
class Voreinstellung:
    """DE: Benannte Zusammenstellung von Namensteilen. `datumsformat` ""
        = das in den Einstellungen gewaehlte Format verwenden.
    EN: Named combination of name parts. `datumsformat` "" = use the
        format selected in the settings."""

    name: str
    teile: list[Namensteil] = field(default_factory=list)
    datumsformat: str = ""
    eigenes_muster: str = ""
    freitext: str = ""

    def als_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def aus_dict(daten: dict) -> "Voreinstellung":
        teile = [Namensteil(**{k: v for k, v in t.items() if k in ("feld", "position", "vorsatz", "trenner")})
                 for t in daten.get("teile", []) if t.get("feld") in TEILE]
        return Voreinstellung(name=str(daten.get("name", "")), teile=teile,
                              datumsformat=str(daten.get("datumsformat", "")),
                              eigenes_muster=str(daten.get("eigenes_muster", "")),
                              freitext=str(daten.get("freitext", "")))

    def vollstaendig(self) -> "Voreinstellung":
        """DE: Kopie, in der jeder bekannte Namensteil genau einmal vorkommt
            (fehlende unbenutzt angehaengt) -- fuer die Tabelle im Dialog.
        EN: Copy in which every known name part occurs exactly once
            (missing ones appended unused) -- for the table in the dialog."""
        vorhanden = {t.feld: t for t in self.teile}
        teile = [Namensteil(**asdict(vorhanden[f])) if f in vorhanden else Namensteil(f) for f in TEILE]
        teile.sort(key=lambda t: (t.position == 0, t.position, list(TEILE).index(t.feld)))
        return Voreinstellung(self.name, teile, self.datumsformat, self.eigenes_muster, self.freitext)


ARCHIV_NAME = "Telefonanleitungen-Archiv"


def archiv_voreinstellung() -> Voreinstellung:
    """DE: Das beschlossene Archivschema:
        `<Geraet> <Dokumentart> [V x.y] [Sprachkennungen] JJJJ-MM`.
    EN: The agreed archive scheme:
        `<device> <doc type> [V x.y] [language tags] YYYY-MM`."""
    return Voreinstellung(ARCHIV_NAME, [
        Namensteil("geraet", 1),
        Namensteil("dokumentart", 2),
        Namensteil("version", 3, vorsatz="V "),
        Namensteil("sprachen", 4),
        Namensteil("ausgabedatum", 5),
    ], datumsformat="jjjj-mm")


def standard_voreinstellungen() -> list[Voreinstellung]:
    """DE: Eingebaute Voreinstellungen (koennen ueberschrieben, aber die
        Archiv-Vorlage nicht endgueltig geloescht werden).
    EN: Built-in presets (can be overwritten, but the archive template
        can't be deleted for good)."""
    return [
        archiv_voreinstellung(),
        Voreinstellung("Hersteller – Gerät – Dokumentart – Datum", [
            Namensteil("hersteller", 1, trenner=" - "),
            Namensteil("geraet", 2, trenner=" - "),
            Namensteil("dokumentart", 3, trenner=" - "),
            Namensteil("ausgabedatum", 4),
        ], datumsformat=""),
    ]


def wert_fuer_teil(teil: Namensteil, werte: dict[str, str], datumsformat: str,
                   eigenes_muster: str = "", sprache: str = "de", freitext: str = "") -> str:
    """DE: Text eines Namensteils (ohne Vorsatz/Trenner) aus den Werten.
    EN: Text of a name part (without prefix/separator) from the values."""
    roh = (werte.get(teil.feld) or "").strip()
    if teil.feld == "freitext":
        roh = (freitext or roh).strip()
    if teil.feld == "sprachen":
        return archivangaben.sprachkennung_archiv(roh)
    if teil.feld == "ausgabedatum":
        iso = roh if re.fullmatch(r"\d{4}(-\d{1,2}){0,2}", roh) else archivangaben.datum_deuten(roh)
        return datum_formatieren(iso, datumsformat, eigenes_muster, sprache)
    return roh


def dateiname_saeubern(name: str) -> str:
    """DE: Im Dateisystem unzulaessige Zeichen ersetzen, Leerraum glaetten.
    EN: Replace characters not allowed in file systems, tidy whitespace."""
    name = _UNZULAESSIG.sub("-", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name


def name_bauen(voreinstellung: Voreinstellung, werte: dict[str, str], datumsformat_global: str = STANDARD_DATUMSFORMAT,
               eigenes_muster_global: str = "", sprache: str = "de") -> str:
    """
    DE: Baut den Namen (ohne Endung). Verwendet werden die Teile mit
        Position > 0 in Positionsreihenfolge; leere Teile fallen samt
        Vorsatz und Trenner weg, so dass keine doppelten Trenner entstehen.
    EN: Builds the name (without extension). Parts with position > 0 are
        used in position order; empty parts vanish together with prefix and
        separator, so no doubled separators appear.
    """
    code = voreinstellung.datumsformat or datumsformat_global
    muster = voreinstellung.eigenes_muster if voreinstellung.datumsformat else eigenes_muster_global
    benutzt = sorted((t for t in voreinstellung.teile if t.position > 0), key=lambda t: t.position)
    stuecke: list[tuple[str, str]] = []
    for teil in benutzt:
        text = wert_fuer_teil(teil, werte, code, muster, sprache, voreinstellung.freitext)
        if text:
            stuecke.append((teil.vorsatz + text, teil.trenner))
    ergebnis = ""
    for i, (text, trenner) in enumerate(stuecke):
        ergebnis += text
        if i < len(stuecke) - 1:
            ergebnis += trenner if trenner else ""
    return dateiname_saeubern(ergebnis)
