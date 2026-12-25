"""
DE: Seitenzahl-/Stempel-Aufdruck. Ein `Stempel` beschreibt einen sichtbaren
    Text (z. B. "12", "Seite 12", "- 12 -", "Archiv 12/40"), der an einer
    angeklickten Stelle der Seite aufgedruckt wird. Er haengt an der
    WorkingPage (Feld `stempel`) und wird erst beim Export als echter
    Vektortext (durchsuchbar, kein Bild) auf die Ausgabeseite geschrieben --
    siehe core/combine.py. Keine Qt-Abhaengigkeit.

EN: Page-number/stamp imprint. A `Stempel` describes a visible text (e.g.
    "12", "Page 12", "- 12 -", "Archive 12/40") printed at a clicked spot
    of the page. It is attached to the WorkingPage (field `stempel`) and is
    only written onto the output page on export, as real vector text
    (searchable, not an image) -- see core/combine.py. No Qt dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import pymupdf as fitz

# DE: Platzhalter in der Textvorlage.
# EN: Placeholders in the text template.
PLATZHALTER = {
    "{n}": "Nummer (12)",
    "{roem}": "römisch klein (xii)",
    "{ROEM}": "römisch groß (XII)",
    "{gesamt}": "Gesamtzahl der Seiten im Dokument",
}

# DE: Vorgefertigte Formate (Anzeigename -> Vorlage).
# EN: Predefined formats (display name -> template).
FORMATE = {
    "12": "{n}",
    "Seite 12": "Seite {n}",
    "- 12 -": "- {n} -",
    "12 / 40": "{n} / {gesamt}",
    "Seite 12 von 40": "Seite {n} von {gesamt}",
    "xii": "{roem}",
    "XII": "{ROEM}",
}

# DE: PDF-Standardschriften (Base-14, ohne Einbetten ueberall vorhanden):
#     interner PyMuPDF-Name -> Anzeigename.
# EN: PDF standard fonts (Base-14, available everywhere without
#     embedding): internal PyMuPDF name -> display name.
SCHRIFTEN = {
    "helv": "Helvetica",
    "hebo": "Helvetica fett",
    "tiro": "Times",
    "tibo": "Times fett",
    "cour": "Courier",
    "cobo": "Courier fett",
}

AUSRICHTUNGEN = ("links", "mitte", "rechts")


@dataclass(frozen=True)
class Stempel:
    """DE: Ein Aufdruck. `x`, `y` = Ankerpunkt als Anteil 0..1 der
        ANGEZEIGTEN Seite (nach Drehung), `y` ist die Textmitte;
        `ausrichtung` legt fest, ob der Text links/mittig/rechts am
        Ankerpunkt steht. `groesse` in Punkt, `farbe` als "#RRGGBB".
    EN: One imprint. `x`, `y` = anchor point as a fraction 0..1 of the
        DISPLAYED page (after rotation), `y` is the vertical text centre;
        `ausrichtung` decides whether the text sits left of/centred on/
        right of the anchor. `groesse` in points, `farbe` as "#RRGGBB"."""

    vorlage: str = "{n}"
    nummer: int = 1
    x: float = 0.5
    y: float = 0.95
    ausrichtung: str = "mitte"
    schrift: str = "helv"
    groesse: float = 10.0
    farbe: str = "#000000"

    def mit(self, **aenderungen) -> "Stempel":
        """DE: Kopie mit geaenderten Feldern.
        EN: Copy with changed fields."""
        return replace(self, **aenderungen)


def roemisch(zahl: int) -> str:
    """DE: Roemische Zahl (Grossbuchstaben); 0/negativ -> leerer Text.
    EN: Roman numeral (upper case); 0/negative -> empty text."""
    if zahl <= 0:
        return ""
    werte = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
             (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
    ergebnis = []
    for wert, zeichen in werte:
        while zahl >= wert:
            ergebnis.append(zeichen)
            zahl -= wert
    return "".join(ergebnis)


def stempel_text(vorlage: str, nummer: int, gesamt: int = 0) -> str:
    """DE: Setzt Nummer/Gesamtzahl in die Vorlage ein. Unbekannte
        geschweifte Klammern bleiben unveraendert stehen (kein Absturz bei
        Tippfehlern).
    EN: Fills number/total into the template. Unknown curly braces stay
        unchanged (no crash on typos)."""
    text = vorlage
    text = text.replace("{n}", str(nummer))
    text = text.replace("{roem}", roemisch(nummer).lower())
    text = text.replace("{ROEM}", roemisch(nummer))
    text = text.replace("{gesamt}", str(gesamt) if gesamt else "")
    return text


def farbe_rgb(hex_code: str) -> tuple[float, float, float]:
    """DE: "#RRGGBB" -> (r, g, b) im Bereich 0..1; Fehler -> Schwarz.
    EN: "#RRGGBB" -> (r, g, b) in range 0..1; errors -> black."""
    try:
        h = hex_code.lstrip("#")
        return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255
    except (ValueError, IndexError):
        return 0.0, 0.0, 0.0


def textbreite(text: str, schrift: str, groesse: float) -> float:
    """DE: Breite des Textes in Punkt (fuer die Ausrichtung).
    EN: Width of the text in points (for alignment)."""
    return fitz.get_text_length(text, fontname=schrift if schrift in SCHRIFTEN else "helv",
                                fontsize=groesse)


def stempel_zeichnen(seite: fitz.Page, stempel: Stempel, gesamt: int = 0) -> None:
    """
    DE: Schreibt den Stempel als Vektortext auf `seite`. Die Position wird
        in der angezeigten (gedrehten) Seite berechnet und dann in das
        ungedrehte PDF-Koordinatensystem zurueckgerechnet; der Text wird
        mitgedreht, damit er beim Betrachten immer aufrecht steht.
    EN: Writes the stamp onto `seite` as vector text. The position is
        computed in the displayed (rotated) page and then mapped back into
        the unrotated PDF coordinate system; the text is rotated along so
        it always appears upright when viewed.
    """
    text = stempel_text(stempel.vorlage, stempel.nummer, gesamt)
    if not text.strip():
        return
    schrift = stempel.schrift if stempel.schrift in SCHRIFTEN else "helv"
    sichtbar = seite.rect  # DE: angezeigte Groesse / EN: displayed size
    breite = textbreite(text, schrift, stempel.groesse)
    x = stempel.x * sichtbar.width
    if stempel.ausrichtung == "mitte":
        x -= breite / 2
    elif stempel.ausrichtung == "rechts":
        x -= breite
    # DE: Grundlinie etwas unterhalb der Mitte (Versalhoehe ~0,7 em).
    # EN: Baseline a little below the centre (cap height ~0.7 em).
    y = stempel.y * sichtbar.height + stempel.groesse * 0.35
    punkt = fitz.Point(x, y) * seite.derotation_matrix
    seite.insert_text(punkt, text, fontname=schrift, fontsize=stempel.groesse,
                      color=farbe_rgb(stempel.farbe), rotate=seite.rotation)


def gespiegelt(stempel: Stempel) -> Stempel:
    """DE: Spiegelbild fuer die gegenueberliegende Buchseite: x -> 1 - x,
        Ausrichtung links <-> rechts (mittig bleibt mittig). Die Hoehe y
        bleibt gleich.
    EN: Mirror image for the facing book page: x -> 1 - x, alignment
        left <-> right (centre stays centre). The height y stays the same."""
    tausch = {"links": "rechts", "rechts": "links"}
    return stempel.mit(x=1.0 - stempel.x, ausrichtung=tausch.get(stempel.ausrichtung, stempel.ausrichtung))


def stempel_fuer_bereich(vorlage: Stempel, anzahl: int, start_nummer: int, schritt: int = 1,
                         spiegeln_gerade: bool = False) -> list[Stempel]:
    """
    DE: Je einen Stempel fuer `anzahl` aufeinanderfolgende Seiten erzeugen,
        die Nummer zaehlt ab `start_nummer` in Schritten von `schritt`.
        `vorlage` beschreibt die Lage auf Seiten mit UNGERADER Nummer
        (rechte Buchseite). Mit `spiegeln_gerade` wird der Stempel auf
        Seiten mit GERADER aufgedruckter Nummer gespiegelt (x -> 1 - x,
        Ausrichtung links <-> rechts) -- entschieden nach der aufgedruckten
        Nummer, NICHT nach der Listenposition: so steht "außen" auch dann
        richtig, wenn der Bereich mitten im Dokument oder mit einer
        geraden Startnummer beginnt (Buchlogik: gerade Seitenzahl = linke
        Seite).
    EN: Create one stamp for each of `anzahl` consecutive pages; the number
        counts from `start_nummer` in steps of `schritt`. `vorlage`
        describes the position on pages with an ODD number (right-hand
        book page). With `spiegeln_gerade` the stamp is mirrored on pages
        with an EVEN printed number (x -> 1 - x, alignment left <-> right)
        -- decided by the printed number, NOT by the list position: this
        way "outside" stays correct even if the range starts mid-document
        or with an even start number (book logic: even page number = left
        page).
    """
    ergebnis = []
    for i in range(max(0, anzahl)):
        nummer = start_nummer + i * schritt
        stempel = vorlage.mit(nummer=nummer)
        if spiegeln_gerade and nummer % 2 == 0:
            stempel = gespiegelt(stempel)
        ergebnis.append(stempel)
    return ergebnis


def link_setzen(seite: fitz.Page, anteil: tuple[float, float, float, float], zielseite: int) -> None:
    """DE: Setzt einen internen Sprunglink; `anteil` = Rechteck als Anteile
        0..1 der angezeigten Seite, `zielseite` 0-basiert.
    EN: Inserts an internal jump link; `anteil` = rectangle as fractions
        0..1 of the displayed page, `zielseite` 0-based."""
    r = seite.rect
    x0, y0, x1, y1 = anteil
    sichtbar = fitz.Rect(x0 * r.width, y0 * r.height, x1 * r.width, y1 * r.height)
    rechteck = sichtbar * seite.derotation_matrix
    rechteck.normalize()
    seite.insert_link({"kind": fitz.LINK_GOTO, "from": rechteck, "page": zielseite,
                       "to": fitz.Point(0, 0), "zoom": 0})
