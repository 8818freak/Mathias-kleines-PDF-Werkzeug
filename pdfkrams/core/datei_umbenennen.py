"""
DE: Dateien in einem Ordner einheitlich benennen und durchlaufend
    nummerieren -- Portierung der Kernlogik aus dem urspruenglichen
    benennen.py-Skript (ohne dessen CSV-Protokoll- und Gruppierungs-
    Sonderfaelle, auf das im Alltag Wesentliche reduziert): Dateien
    sammeln, nach Datum oder Name sortieren, durchnummerieren, dabei
    optional an eine bereits im Zielordner vorhandene Nummerierung
    anschliessen, und sicher umbenennen bzw. kopieren.

EN: Rename files in a folder consistently and number them sequentially --
    a port of the core logic from the original benennen.py script (without
    its CSV-log and grouping special cases, reduced to what matters day to
    day): collect files, sort by date or name, number them sequentially,
    optionally continuing an existing numbering already present in the
    target folder, and safely rename resp. copy them.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import archivangaben, namensbaukasten
from .datumssortierung import natuerlich, seiten_zeitstempel
from .document import UNTERSTUETZTE_ENDUNGEN, PageSource

# DE: Sortierarten. EN: Sort kinds.
NACH_DATUM = "datum"
NACH_NAME = "name"

# DE: Datumsquelle fuer den optionalen Datumsanhang " JJ-MM" am Dateinamen.
#     Reine Namenslogik -- die Zeitstempel der Dateien selbst werden NIE
#     veraendert.
# EN: Date source for the optional " YY-MM" date suffix on the filename.
#     Pure naming logic -- the files' own timestamps are NEVER changed.
DATUM_KEINS = ""
DATUM_ERSTELLT = "erstellt"   # DE: Aufnahme-/PDF-/Erstellungsdatum / EN: capture/PDF/creation date
DATUM_GEAENDERT = "geaendert"  # DE: Aenderungsdatum (mtime) / EN: modification date (mtime)
# DE: Seit 2.0: aeltestes in der PDF gespeichertes Erstellungsdatum (auch
#     aus zusammengesetzten Teilen, siehe core/archivangaben.aeltestes_datum);
#     Bilder wie DATUM_ERSTELLT.
# EN: Since 2.0: oldest creation date stored in the PDF (also from combined
#     parts, see core/archivangaben.aeltestes_datum); images as DATUM_ERSTELLT.
DATUM_AELTESTES = "aeltestes"
DATUMSFORMAT = "%y-%m"
# DE: Vorgabe-Formatcode (core/namensbaukasten.DATUMSFORMATE) -- wie bis 1.15.
# EN: Default format code (core/namensbaukasten.DATUMSFORMATE) -- as up to 1.15.
DATUMSFORMAT_CODE = "jj-mm"

# DE: Nummer, optional gefolgt von einem Datum in beliebigem Format.
# EN: Number, optionally followed by a date in any format.
_NUMMER_MIT_DATUM = re.compile(r"^(\d+)(?: [\w.\- ]+)?$")


def datum_zeitstempel(pfad: Path, quelle: str) -> float | None:
    """DE: Zeitstempel fuer den Datumsanhang -- DATUM_ERSTELLT nimmt die
        verlaesslichste Quelle (Aufnahmezeit, PDF-Erstelldatum, Datei-
        Erstellungszeit, siehe seiten_zeitstempel), DATUM_GEAENDERT die
        Datei-Aenderungszeit. None bei DATUM_KEINS.
    EN: Timestamp for the date suffix -- DATUM_ERSTELLT takes the most
        reliable source (capture time, PDF creation date, file creation
        time, see seiten_zeitstempel), DATUM_GEAENDERT the file's
        modification time. None for DATUM_KEINS."""
    if quelle == DATUM_ERSTELLT:
        return seiten_zeitstempel(_quelle_fuer(pfad))[0]
    if quelle == DATUM_GEAENDERT:
        return pfad.stat().st_mtime
    if quelle == DATUM_AELTESTES:
        if pfad.suffix.lower() == ".pdf":
            dt = archivangaben.aeltestes_datum(pfad)
            if dt is not None:
                return dt.timestamp()
        return seiten_zeitstempel(_quelle_fuer(pfad))[0]
    return None


def datum_text(zeitstempel: float | None, format_code: str = DATUMSFORMAT_CODE, muster: str = "",
               sprache: str = "de") -> str:
    """DE: Zeitstempel als Text im Format `format_code` (Vorgabe "JJ-MM",
        z. B. "26-10"; seit 2.0 alle Formate aus core/namensbaukasten.py),
        leer bei None.
    EN: Timestamp as text in format `format_code` (default "YY-MM", e.g.
        "26-10"; since 2.0 every format from core/namensbaukasten.py),
        empty for None."""
    if zeitstempel is None:
        return ""
    iso = datetime.fromtimestamp(zeitstempel).strftime("%Y-%m-%d")
    return namensbaukasten.datum_formatieren(iso, format_code, muster, sprache)


@dataclass
class UmbenennungsEintrag:
    alt: Path
    neu: Path


def dateien_sammeln(ordner: Path, rekursiv: bool = False) -> list[Path]:
    """DE: Alle unterstuetzten Dateien in einem Ordner sammeln.
    EN: Collect all supported files in a folder."""
    quelle = ordner.rglob("*") if rekursiv else ordner.glob("*")
    return [f for f in quelle if f.is_file() and f.suffix.lower() in UNTERSTUETZTE_ENDUNGEN]


def _quelle_fuer(pfad: Path) -> PageSource:
    kind = "pdf" if pfad.suffix.lower() == ".pdf" else "image"
    return PageSource(path=pfad, index=0, kind=kind)


def sortieren(dateien: list[Path], art: str) -> list[tuple[Path, str]]:
    """
    DE: Dateien sortieren, liefert Paare (Datei, verwendete Zeitquelle) --
        bei `art=NACH_NAME` ist die Quelle immer "Name".

    EN: Sort files, returns pairs (file, time source used) -- for
        `art=NACH_NAME` the source is always "Name".
    """
    if art == NACH_NAME:
        return [(f, "Name") for f in sorted(dateien, key=lambda f: natuerlich(f.name))]

    bewertet = []
    for f in dateien:
        zeit, quelle = seiten_zeitstempel(_quelle_fuer(f))
        bewertet.append((f, zeit, quelle))
    bewertet.sort(key=lambda t: (t[1], natuerlich(t[0].name)))
    return [(f, quelle) for f, _zeit, quelle in bewertet]


def dateiname(basis: str, nummer: int, stellen: int, datum: str = "") -> str:
    """DE: Dateinamen-Kern (ohne Endung) aus Basisname, laufender Nummer
        und optionalem Datum ("JJ-MM", mit Leerzeichen angehaengt) bauen.
    EN: Build the filename stem (without extension) from a base name,
        running number and optional date ("YY-MM", appended after a space)."""
    kern = f"{nummer:0{stellen}d}"
    name = f"{basis}_{kern}" if basis else kern
    return f"{name} {datum}" if datum else name


def hoechste_nummer(ordner: Path, basis: str, stellen: int) -> int:
    """DE: Groesste bereits im Ordner vergebene Nummer im erwarteten Namensschema finden.
    EN: Find the highest number already used in the folder matching the expected naming scheme."""
    if not ordner.is_dir():
        return 0
    praefix = f"{basis}_" if basis else ""
    hoechste = 0
    for f in ordner.iterdir():
        if not f.is_file() or not f.stem.startswith(praefix):
            continue
        # DE: Auch Namen mit Datumsanhang (" 26-10") mitzaehlen.
        # EN: Also count names carrying a date suffix (" 26-10").
        treffer = _NUMMER_MIT_DATUM.match(f.stem[len(praefix):])
        if treffer:
            hoechste = max(hoechste, int(treffer.group(1)))
    return hoechste


def umbenennungsplan(dateien: list[Path], basis: str, start: int, stellen: int,
                     zielordner: Path | None, datum_quelle: str = DATUM_KEINS,
                     zeitstempel_cache: dict | None = None, datumsformat: str = DATUMSFORMAT_CODE,
                     datumsmuster: str = "", sprache: str = "de") -> list[UmbenennungsEintrag]:
    """
    DE: Fuer eine bereits sortierte Dateiliste den Umbenennungsplan
        aufstellen (alte -> neue Pfade), ohne etwas auf der Platte zu
        veraendern. `zielordner=None` bedeutet: an Ort und Stelle umbenennen.

    EN: Build the rename plan (old -> new paths) for an already-sorted
        file list, without touching anything on disk. `zielordner=None`
        means: rename in place.
        DE: `datum_quelle` (DATUM_ERSTELLT/DATUM_GEAENDERT) haengt je Datei
        ihr eigenes Datum " JJ-MM" an; `zeitstempel_cache` (optional)
        merkt sich die Zeitstempel fuer schnelle Live-Vorschau.
        EN: `datum_quelle` (DATUM_ERSTELLT/DATUM_GEAENDERT) appends each
        file's own date " YY-MM"; `zeitstempel_cache` (optional) remembers
        the timestamps for a fast live preview.
    """
    plan = []
    nummer = start
    for datei in dateien:
        ziel = zielordner if zielordner is not None else datei.parent
        datum = ""
        if datum_quelle:
            schluessel = (datei, datum_quelle)
            if zeitstempel_cache is not None and schluessel in zeitstempel_cache:
                zeit = zeitstempel_cache[schluessel]
            else:
                zeit = datum_zeitstempel(datei, datum_quelle)
                if zeitstempel_cache is not None:
                    zeitstempel_cache[schluessel] = zeit
            datum = datum_text(zeit, datumsformat, datumsmuster, sprache)
        neu = ziel / (dateiname(basis, nummer, stellen, datum) + datei.suffix.lower())
        plan.append(UmbenennungsEintrag(alt=datei, neu=neu))
        nummer += 1
    return plan


def _zeit(datei: Path, quelle: str, cache: dict | None) -> float | None:
    schluessel = (datei, quelle)
    if cache is not None and schluessel in cache:
        return cache[schluessel]
    zeit = datum_zeitstempel(datei, quelle)
    if cache is not None:
        cache[schluessel] = zeit
    return zeit


def baukasten_plan(dateien: list[Path], voreinstellung, start: int, stellen: int,
                   zielordner: Path | None, datum_quelle: str = DATUM_AELTESTES,
                   datumsformat: str = "jjjj-mm", datumsmuster: str = "", sprache: str = "de",
                   cache: dict | None = None) -> list[UmbenennungsEintrag]:
    """
    DE: Umbenennungsplan nach dem Namensbaukasten (seit 2.0): je Datei
        werden ihre Archivangaben gelesen (PDF, siehe core/archivangaben.py)
        und nach `voreinstellung` (core/namensbaukasten.Voreinstellung)
        zusammengesetzt. Fehlt das Ausgabedatum, kommt es aus
        `datum_quelle` (Vorgabe: aeltestes Erstellungsdatum der PDF). Teil
        "Laufende Nummer" = Startnummer + Position mit `stellen` Stellen,
        "Bisheriger Dateiname" = alter Name. Leerer Name -> alter Name;
        gleiche Namen im Plan bekommen " (2)", " (3)" ... angehaengt.
    EN: Rename plan following the name builder (since 2.0): every file's
        archive details are read (PDF, see core/archivangaben.py) and
        assembled per `voreinstellung` (core/namensbaukasten.Voreinstellung).
        If the issue date is missing it comes from `datum_quelle` (default:
        the PDF's oldest creation date). Part "running number" = start
        number + position with `stellen` digits, "previous file name" = old
        name. Empty name -> old name; identical names in the plan get
        " (2)", " (3)" ... appended.
    """
    plan: list[UmbenennungsEintrag] = []
    vergeben: set[tuple[str, str]] = set()
    for i, datei in enumerate(dateien):
        ziel = zielordner if zielordner is not None else datei.parent
        schluessel = (datei, "archiv")
        if cache is not None and schluessel in cache:
            werte = dict(cache[schluessel])
        else:
            werte = archivangaben.lesen(datei) if datei.suffix.lower() == ".pdf" else archivangaben.leere_angaben()
            if cache is not None:
                cache[schluessel] = dict(werte)
        # DE: Datei ganz ohne Archivangaben: Namen nicht nur aus dem Datum
        #     bauen, sondern den bisherigen behalten.
        # EN: File without any archive details: don't build a name from the
        #     date alone, keep the previous one.
        ohne_angaben = not any(werte.get(k) for k in archivangaben.SCHLUESSEL if k != "ausgabedatum")
        werte["originalname"] = datei.stem
        werte["nummer"] = f"{start + i:0{stellen}d}"
        if not werte.get("ausgabedatum") and datum_quelle:
            zeit = _zeit(datei, datum_quelle, cache)
            if zeit is not None:
                werte["ausgabedatum"] = datetime.fromtimestamp(zeit).strftime("%Y-%m-%d")
        name = namensbaukasten.name_bauen(voreinstellung, werte, datumsformat, datumsmuster, sprache) or datei.stem
        benutzt = {t.feld for t in voreinstellung.teile if t.position > 0}
        if ohne_angaben and not benutzt & {"originalname", "nummer", "freitext"}:
            name = datei.stem
        kandidat, n = name, 2
        while (str(ziel), kandidat.lower()) in vergeben:
            kandidat = f"{name} ({n})"
            n += 1
        vergeben.add((str(ziel), kandidat.lower()))
        plan.append(UmbenennungsEintrag(alt=datei, neu=ziel / (kandidat + datei.suffix.lower())))
    return plan


def plan_ausfuehren(plan: list[UmbenennungsEintrag], kopieren: bool) -> None:
    """
    DE: Den Umbenennungsplan tatsaechlich ausfuehren. Beim Verschieben an
        Ort und Stelle laeuft das zweistufig ueber Zwischennamen, damit
        sich Quell- und Zielnamen nicht ins Gehege kommen (z. B. ein
        Tausch von 0001 nach 0002 und umgekehrt).

    EN: Actually carry out the rename plan. When moving in place, this
        happens in two stages via temporary names, so source and target
        names don't collide (e.g. swapping 0001 with 0002 and vice versa).
    """
    for eintrag in plan:
        eintrag.neu.parent.mkdir(parents=True, exist_ok=True)

    if kopieren:
        for eintrag in plan:
            shutil.copy2(eintrag.alt, eintrag.neu)
        return

    zwischenstufe = []
    for i, eintrag in enumerate(plan):
        temp = eintrag.alt.with_name(f".umbenennen_tmp_{i}{eintrag.alt.suffix}")
        eintrag.alt.rename(temp)
        zwischenstufe.append((temp, eintrag.neu))
    for temp, neu in zwischenstufe:
        shutil.move(str(temp), str(neu))


def kollisionen(plan: list[UmbenennungsEintrag], kopieren: bool = False) -> list[Path]:
    """DE: Zielpfade liefern, die bereits existieren und nicht selbst Teil
    des Plans sind -- diese wuerden ueberschrieben und werden deshalb vorher geprueft.
    EN: Return target paths that already exist and aren't themselves part
    of the plan -- these would be overwritten and are therefore checked beforehand."""
    # DE: Beim KOPIEREN bleibt jede Quelle liegen -- dann ist JEDES schon
    #     vorhandene Ziel eine Kollision, auch wenn es selbst eine Quelle
    #     ist (sonst wuerde copy2 eine noch nicht kopierte Quelldatei
    #     ueberschreiben = Datenverlust; frueher so moeglich).
    # EN: When COPYING every source stays in place -- then EVERY already
    #     existing target is a collision, even if it is itself a source
    #     (otherwise copy2 would overwrite a not-yet-copied source file =
    #     data loss; this used to be possible).
    if kopieren:
        return [e.neu for e in plan if e.neu.exists()]
    quellen = {e.alt.resolve() for e in plan}
    return [e.neu for e in plan if e.neu.exists() and e.neu.resolve() not in quellen]
