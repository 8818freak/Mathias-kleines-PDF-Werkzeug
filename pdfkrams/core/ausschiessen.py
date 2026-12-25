"""
DE: Ausgeschossene Drucke (Imposition) wieder in Lesereihenfolge bringen.
    Auf einem gedruckten Blatt stehen mehrere logische Seiten in einem
    Raster (Zeilen x Spalten), oft in "falscher" Reihenfolge (Sattelheft,
    Schneiden und Stapeln, ...). Eine `Vorlage` beschreibt, welche
    Rasterzelle welche logische Seite wird -- fuer alle Blaetter gleich
    oder getrennt fuer Vorder- und Rueckseite (in der Liste abwechselnd).

    Jede Zelle traegt einen Startwert (Ausdruck) und eine Schrittweite je
    Blatt: nummer = start + k * schritt (k = 0-basierter Blattindex).
    Der Startwert darf von der Blattzahl abhaengen, damit Vorgaben wie das
    Sattelheft fuer jede Heftdicke passen:
        B = Blattzahl, N = Seitenzahl gesamt (= behaltene Zellen je Blatt * B)
        erlaubt: ganze Zahlen, B, N, + - * / und Klammern, linear in B,
        z. B. "1", "N", "N-1", "N/2+1", "B+1", "3*N/4+2".
    Leere Zelle (oder "0"/"-") = Teilstueck verwerfen (z. B. Schnittrand).
    Schrittweite None = automatisch (= behaltene Zellen je Blatt, d. h.
    die Blaetter folgen einfach aufeinander).

    Bewusst Qt-frei und ohne Bilder: hier wird nur gerechnet. Das
    eigentliche Zerschneiden uebernimmt die vorhandene Teilen-Logik
    (core/split.py, core/export_dateien.materialisiere_teilung).

EN: Put imposed prints back into reading order. A printed sheet carries
    several logical pages in a grid (rows x columns), often in the "wrong"
    order (saddle stitch, cut and stack, ...). A `Vorlage` (template)
    describes which grid cell becomes which logical page -- the same for
    all sheets, or separately for front and back (alternating in the list).

    Every cell holds a start value (expression) and a step per sheet:
    number = start + k * step (k = 0-based sheet index). The start value
    may depend on the sheet count, so presets such as saddle stitch fit any
    booklet thickness:
        B = sheet count, N = total page count (= kept cells per sheet * B)
        allowed: integers, B, N, + - * / and parentheses, linear in B,
        e.g. "1", "N", "N-1", "N/2+1", "B+1", "3*N/4+2".
    Empty cell (or "0"/"-") = discard the part (e.g. a trim margin).
    Step None = automatic (= kept cells per sheet, i.e. sheets simply
    follow each other).

    Deliberately Qt-free and image-free: this module only computes. The
    actual cutting is done by the existing split logic (core/split.py,
    core/export_dateien.materialisiere_teilung).
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

# DE: Seitenmodi. EN: Side modes.
ALLE_GLEICH = "alle_gleich"
VORDER_RUECK = "vorder_rueck"
SEITENMODI = (ALLE_GLEICH, VORDER_RUECK)

# DE: Version des JSON-Formats. EN: Version of the JSON format.
FORMAT_VERSION = 1


class AusschiessFehler(ValueError):
    """DE: Verstaendliche Fehlermeldung fuer ungueltige Vorlagen/Ausdruecke.
    EN: Understandable error message for invalid templates/expressions."""


# ---------------------------------------------------------------------------
# DE: Ausdruecke (linear in B)  EN: expressions (linear in B)
# ---------------------------------------------------------------------------

_TOKEN = re.compile(r"\s*(?:(\d+)|([BbNn])|([-+*/()]))")


def _tokenisieren(text: str) -> list[str]:
    """DE: Ausdruck in Zeichen zerlegen. EN: Split an expression into tokens."""
    tokens: list[str] = []
    pos = 0
    text = text.replace("−", "-").replace("×", "*").replace("·", "*").replace(":", "/")
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = _TOKEN.match(text, pos)
        if not m:
            raise AusschiessFehler(f"Unbekanntes Zeichen in „{text}“: „{text[pos:].strip()[:1]}“")
        tokens.append((m.group(1) or m.group(2) or m.group(3)).upper())
        pos = m.end()
    return tokens


class _Parser:
    """DE: Kleiner rekursiver Parser; Werte sind Paare (konstante, faktor_von_N_oder_B).
        Intern wird mit (k, b, n) gerechnet = k + b*B + n*N.
    EN: Small recursive parser; values are triples (k, b, n) = k + b*B + n*N."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.tokens = _tokenisieren(text)
        self.i = 0

    def _naechstes(self) -> str | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def parsen(self) -> tuple[Fraction, Fraction, Fraction]:
        if not self.tokens:
            raise AusschiessFehler("Leerer Ausdruck.")
        wert = self._summe()
        if self._naechstes() is not None:
            raise AusschiessFehler(f"Ausdruck „{self.text}“ ist unvollständig oder falsch geklammert.")
        return wert

    def _summe(self):
        wert = self._produkt()
        while self._naechstes() in ("+", "-"):
            op = self.tokens[self.i]
            self.i += 1
            rechts = self._produkt()
            s = 1 if op == "+" else -1
            wert = tuple(a + s * b for a, b in zip(wert, rechts))
        return wert

    def _produkt(self):
        wert = self._faktor()
        while self._naechstes() in ("*", "/"):
            op = self.tokens[self.i]
            self.i += 1
            rechts = self._faktor()
            if op == "*":
                if wert[1] == 0 and wert[2] == 0:
                    wert = tuple(wert[0] * r for r in rechts)
                elif rechts[1] == 0 and rechts[2] == 0:
                    wert = tuple(w * rechts[0] for w in wert)
                else:
                    raise AusschiessFehler(f"„{self.text}“: B bzw. N dürfen nicht miteinander malgenommen werden.")
            else:
                if rechts[1] != 0 or rechts[2] != 0:
                    raise AusschiessFehler(f"„{self.text}“: Durch B bzw. N kann nicht geteilt werden.")
                if rechts[0] == 0:
                    raise AusschiessFehler(f"„{self.text}“: Teilen durch 0.")
                wert = tuple(w / rechts[0] for w in wert)
        return wert

    def _faktor(self):
        t = self._naechstes()
        if t is None:
            raise AusschiessFehler(f"Ausdruck „{self.text}“ endet zu früh.")
        self.i += 1
        if t == "-":
            return tuple(-w for w in self._faktor())
        if t == "+":
            return self._faktor()
        if t == "(":
            wert = self._summe()
            if self._naechstes() != ")":
                raise AusschiessFehler(f"In „{self.text}“ fehlt eine schließende Klammer.")
            self.i += 1
            return wert
        if t == "B":
            return (Fraction(0), Fraction(1), Fraction(0))
        if t == "N":
            return (Fraction(0), Fraction(0), Fraction(1))
        if t.isdigit():
            return (Fraction(int(t)), Fraction(0), Fraction(0))
        raise AusschiessFehler(f"Ausdruck „{self.text}“: unerwartetes „{t}“.")


def ist_verwerfen(text: str | None) -> bool:
    """DE: True, wenn die Zelle verworfen wird (leer, "0" oder "-").
    EN: True if the cell is discarded (empty, "0" or "-")."""
    t = (text or "").strip()
    return t in ("", "0", "-", "–", "x", "X")


def ausdruck_pruefen(text: str) -> None:
    """DE: Wirft AusschiessFehler, wenn der Ausdruck ungueltig ist.
    EN: Raises AusschiessFehler if the expression is invalid."""
    if not ist_verwerfen(text):
        _Parser(text).parsen()


def ausdruck_auswerten(text: str, blattzahl: int, seiten_je_blatt: int) -> Fraction:
    """DE: Ausdruck fuer eine konkrete Blattzahl auswerten (N = seiten_je_blatt * B).
    EN: Evaluate an expression for a concrete sheet count (N = seiten_je_blatt * B)."""
    k, b, n = _Parser(text).parsen()
    return k + b * blattzahl + n * seiten_je_blatt * blattzahl


def schritt_aus_zwei_blaettern(text1: str, text2: str, seiten_je_blatt: int) -> int:
    """DE: Schrittweite aus den Eintraegen fuer Blatt 1 und Blatt 2 ableiten.
        Beide duerfen B/N enthalten, muessen sich aber um eine feste Zahl
        unterscheiden (sonst gaebe es keine gleichbleibende Schrittweite).
    EN: Derive the step from the entries for sheet 1 and sheet 2. Both may
        contain B/N but must differ by a fixed number (otherwise there is
        no constant step)."""
    k1, b1, n1 = _Parser(text1).parsen()
    k2, b2, n2 = _Parser(text2).parsen()
    db = (b2 - b1) + (n2 - n1) * seiten_je_blatt
    if db != 0:
        raise AusschiessFehler(
            f"Blatt 2 („{text2}“) muss sich von Blatt 1 („{text1}“) um eine feste Zahl "
            "unterscheiden (B bzw. N gleich oft verwenden).")
    d = k2 - k1
    if d.denominator != 1:
        raise AusschiessFehler(f"Schrittweite zwischen „{text1}“ und „{text2}“ ist keine ganze Zahl.")
    return int(d)


# ---------------------------------------------------------------------------
# DE: Datenmodell  EN: data model
# ---------------------------------------------------------------------------

@dataclass
class Zelle:
    """DE: Zuordnung einer Rasterzelle: Startausdruck fuer Blatt 1 und
        Schrittweite je Blatt (None = automatisch = Seiten je Blatt).
        Leerer Start = Teilstueck verwerfen.
    EN: Assignment of one grid cell: start expression for sheet 1 and step
        per sheet (None = automatic = pages per sheet). Empty start =
        discard the part."""

    start: str = ""
    schritt: int | None = None

    @property
    def verworfen(self) -> bool:
        return ist_verwerfen(self.start)


@dataclass
class Vorlage:
    """
    DE: Ausschiess-Vorlage. `zuordnung[seitentyp][zeile][spalte]` -- ein
        Seitentyp bei ALLE_GLEICH, zwei (Vorder-, Rueckseite) bei
        VORDER_RUECK. Zellen in Leserichtung (zeilenweise) wie in
        core/split.teile_bild.
    EN: Imposition template. `zuordnung[side_type][row][column]` -- one
        side type for ALLE_GLEICH, two (front, back) for VORDER_RUECK.
        Cells in reading order (row by row) as in core/split.teile_bild.
    """

    name: str
    zeilen: int
    spalten: int
    seitenmodus: str = ALLE_GLEICH
    zuordnung: list[list[list[Zelle]]] = field(default_factory=list)
    eingebaut: bool = False

    @property
    def seitentypen(self) -> int:
        return 2 if self.seitenmodus == VORDER_RUECK else 1

    def zellen(self, seitentyp: int) -> list[Zelle]:
        """DE: Zellen eines Seitentyps in Leserichtung. EN: Cells of a side type in reading order."""
        return [z for zeile in self.zuordnung[seitentyp] for z in zeile]

    @property
    def seiten_je_blatt(self) -> int:
        """DE: Behaltene Zellen je Blatt (ueber alle Seitentypen).
        EN: Kept cells per sheet (across all side types)."""
        return sum(1 for t in range(self.seitentypen) for z in self.zellen(t) if not z.verworfen)

    def pruefen(self) -> None:
        """DE: Struktur und Ausdruecke pruefen; wirft AusschiessFehler.
        EN: Check structure and expressions; raises AusschiessFehler."""
        if self.seitenmodus not in SEITENMODI:
            raise AusschiessFehler(f"Unbekannter Seitenmodus „{self.seitenmodus}“.")
        if not (1 <= self.zeilen <= 20 and 1 <= self.spalten <= 20):
            raise AusschiessFehler("Zeilen und Spalten müssen zwischen 1 und 20 liegen.")
        if len(self.zuordnung) != self.seitentypen:
            raise AusschiessFehler("Die Zuordnung passt nicht zum Seitenmodus.")
        for matrix in self.zuordnung:
            if len(matrix) != self.zeilen or any(len(z) != self.spalten for z in matrix):
                raise AusschiessFehler("Die Zuordnung passt nicht zum Raster (Zeilen × Spalten).")
            for zeile in matrix:
                for zelle in zeile:
                    ausdruck_pruefen(zelle.start)
        if self.seiten_je_blatt == 0:
            raise AusschiessFehler("Alle Teilstücke sind verworfen -- mindestens eines muss eine Seitenzahl haben.")

    def mit_raster(self, zeilen: int, spalten: int) -> "Vorlage":
        """DE: Kopie mit anderem Raster; vorhandene Zellen bleiben, neue sind leer.
        EN: Copy with another grid; existing cells stay, new ones are empty."""
        neu = []
        for t in range(self.seitentypen):
            alt = self.zuordnung[t] if t < len(self.zuordnung) else []
            neu.append([[Zelle(alt[r][c].start, alt[r][c].schritt)
                         if r < len(alt) and c < len(alt[r]) else Zelle()
                         for c in range(spalten)] for r in range(zeilen)])
        return Vorlage(self.name, zeilen, spalten, self.seitenmodus, neu)

    def mit_seitenmodus(self, seitenmodus: str) -> "Vorlage":
        """DE: Kopie mit anderem Seitenmodus (Rueckseite wird leer angelegt bzw. entfaellt).
        EN: Copy with another side mode (back is created empty resp. dropped)."""
        typen = 2 if seitenmodus == VORDER_RUECK else 1
        neu = [[[Zelle(z.start, z.schritt) for z in zeile] for zeile in m] for m in self.zuordnung[:typen]]
        while len(neu) < typen:
            neu.append([[Zelle() for _ in range(self.spalten)] for _ in range(self.zeilen)])
        return Vorlage(self.name, self.zeilen, self.spalten, seitenmodus, neu)


def leere_vorlage(zeilen: int, spalten: int, seitenmodus: str = ALLE_GLEICH, name: str = "") -> Vorlage:
    """DE: Vorlage mit fortlaufender Nummerierung (1, 2, 3 ... in Leserichtung).
    EN: Template with consecutive numbering (1, 2, 3 ... in reading order)."""
    typen = 2 if seitenmodus == VORDER_RUECK else 1
    zuordnung = []
    n = 1
    for _t in range(typen):
        matrix = []
        for _r in range(zeilen):
            zeile = []
            for _c in range(spalten):
                zeile.append(Zelle(str(n), None))
                n += 1
            matrix.append(zeile)
        zuordnung.append(matrix)
    return Vorlage(name, zeilen, spalten, seitenmodus, zuordnung)


# ---------------------------------------------------------------------------
# DE: Lesereihenfolge  EN: reading order
# ---------------------------------------------------------------------------

def blattzahl(vorlage: Vorlage, anzahl_eintraege: int) -> int:
    """DE: Anzahl Blaetter fuer eine Anzahl Listeneintraege (Seiten-Scans).
    EN: Number of sheets for a number of list entries (side scans)."""
    return math.ceil(anzahl_eintraege / vorlage.seitentypen) if anzahl_eintraege > 0 else 0


def eintrag_zu_blatt(vorlage: Vorlage, eintrag: int) -> tuple[int, int]:
    """DE: Listeneintrag (0-basiert) -> (Blattindex k, Seitentyp).
    EN: List entry (0-based) -> (sheet index k, side type)."""
    t = vorlage.seitentypen
    return eintrag // t, eintrag % t


@dataclass
class Teilstueck:
    """DE: Ein behaltenes Teilstueck: Listeneintrag, Zelle (Leserichtung) und logische Nummer.
    EN: One kept part: list entry, cell (reading order) and logical number."""

    eintrag: int
    zelle: int
    nummer: int


@dataclass
class Reihenfolge:
    """
    DE: Ergebnis von reihenfolge(): `teile` nach logischer Nummer sortiert,
        `fehler` (verhindern das Anwenden: doppelte/ungueltige Nummern),
        `luecken` (fehlende Nummern) und `warnungen` (Klartext, deutsch).
    EN: Result of reihenfolge(): `teile` sorted by logical number, `fehler`
        (prevent applying: duplicate/invalid numbers), `luecken` (missing
        numbers) and `warnungen` (plain text, German).
    """

    teile: list[Teilstueck] = field(default_factory=list)
    fehler: list[str] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)
    luecken: list[int] = field(default_factory=list)
    doppelte: list[int] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fehler


def nummer_fuer(vorlage: Vorlage, zelle: Zelle, k: int, b: int) -> Fraction:
    """DE: Logische Nummer einer Zelle auf Blatt k (0-basiert) bei Blattzahl b.
    EN: Logical number of a cell on sheet k (0-based) for sheet count b."""
    spb = vorlage.seiten_je_blatt
    start = ausdruck_auswerten(zelle.start, b, spb)
    schritt = zelle.schritt if zelle.schritt is not None else spb
    return start + k * schritt


def _bereiche(zahlen: list[int]) -> str:
    """DE: [1,2,3,7] -> "1–3, 7". EN: [1,2,3,7] -> "1–3, 7"."""
    teile: list[str] = []
    zahlen = sorted(zahlen)
    i = 0
    while i < len(zahlen):
        j = i
        while j + 1 < len(zahlen) and zahlen[j + 1] == zahlen[j] + 1:
            j += 1
        teile.append(str(zahlen[i]) if i == j else f"{zahlen[i]}–{zahlen[j]}")
        i = j + 1
    if len(teile) > 12:
        teile = teile[:12] + ["…"]
    return ", ".join(teile)


def reihenfolge(vorlage: Vorlage, anzahl_eintraege: int) -> Reihenfolge:
    """
    DE: Fuer `anzahl_eintraege` Listeneintraege (gescannte Blattseiten in
        Listenreihenfolge; bei VORDER_RUECK abwechselnd Vorder-/Rueckseite)
        alle behaltenen Teilstuecke mit ihrer logischen Nummer berechnen
        und danach sortieren. Prueft auf doppelte, ungueltige (<1, keine
        ganze Zahl) und fehlende Nummern.
    EN: For `anzahl_eintraege` list entries (scanned sheet sides in list
        order; with VORDER_RUECK alternating front/back) compute all kept
        parts with their logical number and sort by it. Checks for
        duplicate, invalid (<1, non-integer) and missing numbers.
    """
    ergebnis = Reihenfolge()
    try:
        vorlage.pruefen()
    except AusschiessFehler as exc:
        ergebnis.fehler.append(str(exc))
        return ergebnis
    if anzahl_eintraege <= 0:
        ergebnis.fehler.append("Keine Seiten ausgewählt.")
        return ergebnis

    b = blattzahl(vorlage, anzahl_eintraege)
    if vorlage.seitenmodus == VORDER_RUECK and anzahl_eintraege % 2:
        ergebnis.warnungen.append(
            "Ungerade Anzahl Seiten bei „Vorder-/Rückseite abwechselnd“: zur letzten "
            "Vorderseite fehlt die Rückseite.")

    ungueltig: list[str] = []
    nach_nummer: dict[int, list[Teilstueck]] = {}
    for eintrag in range(anzahl_eintraege):
        k, typ = eintrag_zu_blatt(vorlage, eintrag)
        for zi, zelle in enumerate(vorlage.zellen(typ)):
            if zelle.verworfen:
                continue
            wert = nummer_fuer(vorlage, zelle, k, b)
            if wert.denominator != 1 or wert < 1:
                if len(ungueltig) < 5:
                    ungueltig.append(f"Blatt {k + 1}, Zelle {zi + 1}: {float(wert):g}")
                continue
            nach_nummer.setdefault(int(wert), []).append(Teilstueck(eintrag, zi, int(wert)))

    if ungueltig:
        ergebnis.fehler.append(
            "Ungültige Seitenzahlen (kleiner als 1 oder keine ganze Zahl) -- passt die Vorlage "
            "zur Blattzahl? " + "; ".join(ungueltig))
    doppelte = sorted(n for n, l in nach_nummer.items() if len(l) > 1)
    if doppelte:
        ergebnis.doppelte = doppelte
        ergebnis.fehler.append(f"Seitenzahlen mehrfach vergeben: {_bereiche(doppelte)}")
    if nach_nummer:
        hoechste = max(nach_nummer)
        luecken = [n for n in range(1, hoechste + 1) if n not in nach_nummer]
        if luecken:
            ergebnis.luecken = luecken
            ergebnis.warnungen.append(f"Fehlende Seitenzahlen (Lücken): {_bereiche(luecken)}")
    ergebnis.teile = [t for n in sorted(nach_nummer) for t in nach_nummer[n]]
    return ergebnis


# ---------------------------------------------------------------------------
# DE: Eingebaute Vorgaben  EN: built-in presets
# ---------------------------------------------------------------------------

# DE: Namen (deutsch; die GUI uebersetzt sie per self.tr(name) -- handgepflegt).
# EN: Names (German; the GUI translates them via self.tr(name) -- hand-maintained).
NAME_SATTELHEFT = "2 nebeneinander, Sattelheft (Rückenstich)"
NAME_STAPELN_2 = "2 nebeneinander, Schneiden und stapeln"
NAME_STAPELN_2_DUPLEX = "2 nebeneinander, Schneiden und stapeln, beidseitig"
NAME_STAPELN_4 = "4 (2×2) Schneiden und stapeln"
NAME_STAPELN_4_DUPLEX = "4 (2×2) Schneiden und stapeln, beidseitig"


def _z(start: str, schritt: int | None) -> Zelle:
    return Zelle(start, schritt)


def eingebaute_vorlagen() -> list[Vorlage]:
    """
    DE: Mitgelieferte Vorgaben. Rueckseiten gelten als aufrecht gescannt:
        dann liegt hinter der linken Spalte der Vorderseite die RECHTE
        Spalte der Rueckseite (Spalten gespiegelt, Zeilen gleich).
        - Sattelheft: Vorderseite Blatt k: links N-2k, rechts 2k+1;
          Rueckseite: links 2k+2, rechts N-1-2k (wie core/heftseiten).
        - Schneiden und stapeln (einseitig): Stapel i enthaelt die Seiten
          i*B+1 ... (i+1)*B, Blatt k liefert i*B+k+1.
        - beidseitig: Stapel i enthaelt i*2B+1 ... (i+1)*2B, Vorderseite
          ungerade, Rueckseite gerade Nummer.
    EN: Supplied presets. Backs are assumed to be scanned upright: then the
        RIGHT column of the back lies behind the front's left column
        (columns mirrored, rows unchanged).
        - Saddle stitch: front of sheet k: left N-2k, right 2k+1; back:
          left 2k+2, right N-1-2k (as in core/heftseiten).
        - Cut and stack (single-sided): stack i holds pages i*B+1 ...
          (i+1)*B, sheet k yields i*B+k+1.
        - double-sided: stack i holds i*2B+1 ... (i+1)*2B, front odd, back
          even number.
    """
    def stapel_ausdruck(i: int, plus: int, beidseitig: bool) -> str:
        if i == 0:
            return str(plus)
        faktor = 2 * i if beidseitig else i
        return f"{faktor}*B+{plus}" if faktor != 1 else f"B+{plus}"

    vorlagen = [
        Vorlage(NAME_SATTELHEFT, 1, 2, VORDER_RUECK, [
            [[_z("N", -2), _z("1", 2)]],
            [[_z("2", 2), _z("N-1", -2)]],
        ], eingebaut=True),
        Vorlage(NAME_STAPELN_2, 1, 2, ALLE_GLEICH, [
            [[_z("1", 1), _z("B+1", 1)]],
        ], eingebaut=True),
        Vorlage(NAME_STAPELN_2_DUPLEX, 1, 2, VORDER_RUECK, [
            [[_z(stapel_ausdruck(0, 1, True), 2), _z(stapel_ausdruck(1, 1, True), 2)]],
            [[_z(stapel_ausdruck(1, 2, True), 2), _z(stapel_ausdruck(0, 2, True), 2)]],
        ], eingebaut=True),
        Vorlage(NAME_STAPELN_4, 2, 2, ALLE_GLEICH, [
            [[_z(stapel_ausdruck(0, 1, False), 1), _z(stapel_ausdruck(1, 1, False), 1)],
             [_z(stapel_ausdruck(2, 1, False), 1), _z(stapel_ausdruck(3, 1, False), 1)]],
        ], eingebaut=True),
        Vorlage(NAME_STAPELN_4_DUPLEX, 2, 2, VORDER_RUECK, [
            [[_z(stapel_ausdruck(0, 1, True), 2), _z(stapel_ausdruck(1, 1, True), 2)],
             [_z(stapel_ausdruck(2, 1, True), 2), _z(stapel_ausdruck(3, 1, True), 2)]],
            [[_z(stapel_ausdruck(1, 2, True), 2), _z(stapel_ausdruck(0, 2, True), 2)],
             [_z(stapel_ausdruck(3, 2, True), 2), _z(stapel_ausdruck(2, 2, True), 2)]],
        ], eingebaut=True),
    ]
    return vorlagen


# ---------------------------------------------------------------------------
# DE: Speichern als dict/JSON  EN: saving as dict/JSON
# ---------------------------------------------------------------------------

def vorlage_zu_dict(vorlage: Vorlage) -> dict:
    """DE: Vorlage als JSON-faehiges dict. EN: Template as a JSON-able dict."""
    return {
        "version": FORMAT_VERSION,
        "name": vorlage.name,
        "zeilen": vorlage.zeilen,
        "spalten": vorlage.spalten,
        "seitenmodus": vorlage.seitenmodus,
        "zuordnung": [[[{"start": z.start, "schritt": z.schritt} for z in zeile] for zeile in m]
                      for m in vorlage.zuordnung],
    }


def vorlage_aus_dict(daten: dict) -> Vorlage:
    """DE: Vorlage aus dict lesen und pruefen; wirft AusschiessFehler.
    EN: Read a template from a dict and check it; raises AusschiessFehler."""
    try:
        if int(daten.get("version", 1)) > FORMAT_VERSION:
            raise AusschiessFehler("Die Vorlage stammt aus einer neueren Programmversion.")
        zuordnung = []
        for m in daten["zuordnung"]:
            zuordnung.append([[Zelle(str(z.get("start", "") or ""),
                                     None if z.get("schritt") is None else int(z["schritt"]))
                               for z in zeile] for zeile in m])
        vorlage = Vorlage(str(daten.get("name", "")), int(daten["zeilen"]), int(daten["spalten"]),
                          str(daten.get("seitenmodus", ALLE_GLEICH)), zuordnung)
    except AusschiessFehler:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise AusschiessFehler(f"Vorlage ist beschädigt ({exc}).") from exc
    vorlage.pruefen()
    return vorlage


def vorlagen_zu_json(vorlagen: list[Vorlage]) -> str:
    """DE: Liste von Vorlagen als JSON-Text. EN: List of templates as JSON text."""
    return json.dumps([vorlage_zu_dict(v) for v in vorlagen], ensure_ascii=False)


def vorlagen_aus_json(text: str) -> list[Vorlage]:
    """DE: JSON-Text -> Vorlagen; beschaedigte Eintraege werden uebersprungen.
    EN: JSON text -> templates; damaged entries are skipped."""
    try:
        daten = json.loads(text or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(daten, list):
        return []
    ergebnis = []
    for d in daten:
        try:
            ergebnis.append(vorlage_aus_dict(d))
        except AusschiessFehler:
            continue
    return ergebnis
