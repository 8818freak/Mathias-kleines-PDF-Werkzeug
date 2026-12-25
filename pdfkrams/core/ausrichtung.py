"""
DE: Ausrichtungsvorschlaege zusammenfuehren (seit 2.0). Die Erkennung je
    Seite (textebene.ausrichtung_vorschlag) braucht lesbaren Text; Seiten
    ohne Text (leer, Foto) bekommen hier einen Vorschlag aus den
    umliegenden Seiten: gewichtete Mehrheit in einem Fenster von +-N
    Seiten (naeher = staerker; Seiten gleicher Paritaet -- bei
    Duplex-Scans dieselbe Blattseite -- zaehlen doppelt). Jeder Vorschlag
    traegt eine Begruendung und eine Sicherheit; gedreht wird nie von
    selbst. Qt-frei.
EN: Combine orientation suggestions (since 2.0). Per-page detection
    (textebene.ausrichtung_vorschlag) needs readable text; pages without
    text (blank, photo) get a suggestion here from the surrounding pages:
    weighted majority within a window of +-N pages (closer = stronger;
    pages of the same parity -- the same sheet side in duplex scans --
    count double). Every suggestion carries a reason and a confidence;
    nothing is ever rotated automatically. Qt-free.
"""

from __future__ import annotations

from dataclasses import dataclass

# DE: Fenstergroesse (Seiten je Richtung). EN: window size (pages per direction).
FENSTER = 4
# DE: Mindestsicherheit fuer einen Nachbarschafts-Vorschlag. EN: minimum confidence for a neighbour suggestion.
MIN_SICHERHEIT = 0.6
# DE: Mindestens so viele beurteilte Nachbarn. EN: at least this many judged neighbours.
MIN_NACHBARN = 2


@dataclass
class Vorschlag:
    """DE: Drehvorschlag einer Seite: Grad im Uhrzeigersinn (0 = passt),
        Quelle "text"/"nachbarn"/None, Sicherheit 0..1 und bei "nachbarn"
        die Stimmen (gleich, beurteilt).
    EN: Rotation suggestion for one page: clockwise degrees (0 = fine),
        source "text"/"nachbarn"/None, confidence 0..1 and for "nachbarn"
        the votes (agreeing, judged)."""

    grad: int = 0
    quelle: str | None = None
    sicherheit: float = 0.0
    gleich: int = 0
    beurteilt: int = 0


def zusammenfuehren(einzeln: list[int | None], fenster: int = FENSTER) -> list[Vorschlag]:
    """
    DE: `einzeln[i]` = Ergebnis der Texterkennung je Seite (Grad oder None
        = nicht beurteilbar). Liefert je Seite einen Vorschlag: mit Text
        dessen Ergebnis (Sicherheit 1), ohne Text die gewichtete Mehrheit
        der beurteilten Nachbarn im Fenster, sofern sicher genug.
    EN: `einzeln[i]` = text recognition result per page (degrees or None =
        not judgeable). Returns one suggestion per page: with text its
        result (confidence 1), without text the weighted majority of the
        judged neighbours in the window, if confident enough.
    """
    ergebnis: list[Vorschlag] = []
    for i, eigen in enumerate(einzeln):
        if eigen is not None:
            ergebnis.append(Vorschlag(int(eigen) % 360, "text", 1.0))
            continue
        stimmen: dict[int, float] = {}
        anzahl: dict[int, int] = {}
        for d in range(1, fenster + 1):
            for j in (i - d, i + d):
                if 0 <= j < len(einzeln) and einzeln[j] is not None:
                    gewicht = (1.0 / d) * (2.0 if d % 2 == 0 else 1.0)
                    g = int(einzeln[j]) % 360
                    stimmen[g] = stimmen.get(g, 0.0) + gewicht
                    anzahl[g] = anzahl.get(g, 0) + 1
        beurteilt = sum(anzahl.values())
        if beurteilt < MIN_NACHBARN:
            ergebnis.append(Vorschlag())
            continue
        beste = max(stimmen, key=lambda g: stimmen[g])
        sicherheit = stimmen[beste] / sum(stimmen.values())
        if sicherheit < MIN_SICHERHEIT:
            ergebnis.append(Vorschlag(0, None, sicherheit, anzahl[beste], beurteilt))
            continue
        ergebnis.append(Vorschlag(beste, "nachbarn", sicherheit, anzahl[beste], beurteilt))
    return ergebnis
