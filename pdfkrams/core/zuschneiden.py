"""
DE: Seiten von allen vier Raendern aus manuell zuschneiden -- anders als
    "Seitenmaß normieren" (das auf eine ZIELGROESSE skaliert und dabei
    hoechstens einen automatisch erkannten schwarzen Rand abschneidet)
    schneidet dieses Werkzeug genau die vom Nutzer angegebenen physischen
    Randmasse ab, ohne zu skalieren -- z. B. um Lochrandstreifen, einen
    Heftrand oder ungewollten Seiteninhalt praezise zu entfernen. Die
    Aufloesung (dpi) der Seite bleibt dabei unveraendert.

EN: Manually crop pages from all four edges -- unlike "Normalize page
    size" (which scales to a TARGET size and, at most, crops an
    automatically detected black border) this tool cuts away exactly the
    physical margins the user specifies, without scaling -- e.g. to
    precisely remove punch-hole strips, a binding margin, or unwanted
    page content. The page's resolution (dpi) stays unchanged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

from .document import WorkingPage
from .rotate import normalisiert, rotiertes_bild
from .schwaerzung import schwaerzungen_anwenden

_MM_PRO_ZOLL = 25.4


def seite_zuschneiden(
    wp: WorkingPage, links_mm: float, oben_mm: float, rechts_mm: float, unten_mm: float,
) -> tuple[Image.Image, float]:
    """
    DE: Seite rendern und die angegebenen Randmasse (in mm) von jeder
        Kante abschneiden, ohne zu skalieren. Liefert (Bild, dpi). Die
        Randmasse werden defensiv auf die tatsaechliche Seitengroesse
        begrenzt (mindestens 1 Pixel Ergebnis je Achse bleibt immer
        erhalten) -- so kann dieselbe feste Randangabe unbesorgt auf
        mehrere, nicht ganz gleich grosse Seiten angewendet werden.

    EN: Render the page and cut away the given margins (in mm) from each
        edge, without scaling. Returns (image, dpi). The margins are
        defensively clamped to the page's actual size (at least 1 pixel
        of result remains per axis) -- so the same fixed margins can
        safely be applied to several pages that aren't all exactly the
        same size.
    """
    # DE: Schwaerzung VOR dem Beschnitt anwenden -- die Rechtecke sind
    #     als Anteile der urspruenglichen (unbeschnittenen) Seite definiert.
    # EN: Apply redaction before cropping -- the rectangles are defined
    #     as fractions of the original (uncropped) page.
    bild, dpi = rotiertes_bild(wp.source, wp.rotation, wp.spiegel_h, wp.spiegel_v)
    bild = schwaerzungen_anwenden(bild, wp.schwaerzungen)
    breite_px, hoehe_px = bild.size
    px_pro_mm = dpi / _MM_PRO_ZOLL

    x0 = round(links_mm * px_pro_mm)
    y0 = round(oben_mm * px_pro_mm)
    x1 = breite_px - round(rechts_mm * px_pro_mm)
    y1 = hoehe_px - round(unten_mm * px_pro_mm)

    x0 = max(0, min(x0, breite_px - 1))
    y0 = max(0, min(y0, hoehe_px - 1))
    x1 = max(x0 + 1, min(x1, breite_px))
    y1 = max(y0 + 1, min(y1, hoehe_px))

    return bild.crop((x0, y0, x1, y1)), dpi


# ---------------------------------------------------------------------------
# DE: Automatische Randerkennung (seit 2.0). Gedacht fuer Scans kleiner
#     Vorlagen (Disketten-Etiketten, Zettel), bei denen die Formaterkennung
#     des Scanners nicht gegriffen hat: um das eigentliche Motiv liegt
#     Scannerhintergrund -- schwarz (Deckel offen), weiss (Deckel) oder an
#     verschiedenen Kanten beides, teils mit schmalen Schatten-/Kanten-
#     streifen, das Motiv evtl. leicht schief, das Papier koernig grau.
#
#     Vorgehen (nur numpy/Pillow):
#     1. Seite verkleinert analysieren (Pixel ~0,25 mm), leicht entrauschen
#        (Mittelung beim Verkleinern + 3x3-Median).
#     2. Hintergrundmodelle aus einem schmalen Ring an den Bildkanten
#        schaetzen: "dunkel" (Werte nahe Schwarz) und/oder "hell" (enger,
#        sehr heller Gipfel) -- jedes nur, wenn es an den Kanten wirklich
#        nennenswert vorkommt. Danach gegen die Papierhelligkeit des
#        Motivs pruefen (Hintergrund und Papier muessen sich deutlich
#        unterscheiden, sonst wird das Modell verworfen).
#     3. Motivmaske = alles, was keinem Hintergrundmodell entspricht;
#        Schliessen (Schrift fuellen), Oeffnen (schmale Streifen und Staub
#        entfernen).
#     4. Motiv per Zeilen-/Spaltenprojektion bestimmen (abgesetzte
#        schmale Streifen am Bildrand fallen heraus, mehrere Motive
#        bleiben alle erhalten), aussen anliegende schmale
#        Schatten-/Glanzstreifen abschaelen.
#     5. Plausibilitaet: zu kleines Motiv oder kein Hintergrundmodell ->
#        kein Rand (0, 0, 0, 0). Das Motiv wird nie weggeschnitten.
#     Die Schieflage wird aus den vier Motivkanten (robuste Geraden-
#     anpassung) geschaetzt.
#
# EN: Automatic border detection (since 2.0). Meant for scans of small
#     originals (floppy labels, slips) where the scanner's format detection
#     failed: scanner background surrounds the actual motif -- black (lid
#     open), white (lid) or both on different edges, sometimes with narrow
#     shadow/edge strips, the motif possibly slightly skewed, the paper
#     grainy grey.
#
#     Approach (numpy/Pillow only):
#     1. Analyse a downscaled page (pixel ~0.25 mm), lightly denoised
#        (averaging while downscaling + 3x3 median).
#     2. Estimate background models from a narrow ring at the image edges:
#        "dark" (values near black) and/or "bright" (narrow, very bright
#        peak) -- each only if it really occurs noticeably at the edges.
#        Then check against the motif's paper brightness (background and
#        paper must differ clearly, otherwise the model is dropped).
#     3. Motif mask = everything not matching a background model; closing
#        (fill text), opening (remove narrow strips and dust).
#     4. Determine the motif via row/column projection (detached narrow
#        strips at the image edge drop out, several motifs are all
#        kept), peel off narrow shadow/glare strips lying against it.
#     5. Plausibility: motif too small or no background model -> no border
#        (0, 0, 0, 0). The motif is never cut away.
#     The skew is estimated from the four motif edges (robust line fit).
# ---------------------------------------------------------------------------

# DE: Zielgroesse eines Analysepixels in mm und Hoechstzahl Pixel an der
#     laengeren Kante. EN: Target size of an analysis pixel in mm and the
#     maximum number of pixels on the longer edge.
_AR_PIXEL_MM = 0.25
_AR_MAX_PIXEL = 1200
# DE: Render-Aufloesung fuer PDF-Seiten bei der Analyse (Bilder kommen in
#     ihrer eigenen Aufloesung). EN: Render resolution for PDF pages during
#     analysis (images come at their own resolution).
_AR_RENDER_DPI = 150.0
# DE: Breite des Kantenrings fuer die Hintergrundschaetzung (Anteil).
# EN: Width of the edge ring for background estimation (fraction).
_AR_RING_ANTEIL = 0.012
# DE: Mindestanteil eines Hintergrundmodells im Kantenring.
# EN: Minimum share of a background model within the edge ring.
_AR_MODELL_MINDESTANTEIL = 0.03
# DE: Grenzen fuer "dunkel" / "hell" (0..255). EN: Limits for "dark"/"bright".
_AR_DUNKEL_KANDIDAT = 90
_AR_DUNKEL_MAX_SCHWELLE = 115
_AR_HELL_KANDIDAT = 200
_AR_HELL_MIN_GIPFEL = 215
_AR_HELL_MAX_STREUUNG = 10.0
# DE: Mindestabstand Hintergrund <-> Papierhelligkeit. EN: Minimum
#     distance background <-> paper brightness.
_AR_MIN_KONTRAST = 18.0
# DE: Morphologie in mm: Schliessen (Schrift fuellen), Oeffnen (Streifen
#     und Staub schmaler als das entfernen).
# EN: Morphology in mm: closing (fill text), opening (remove strips and
#     dust narrower than this).
_AR_SCHLIESSEN_MM = 0.75
_AR_OEFFNEN_MM = 1.5
# DE: Groesste Luecke innerhalb eines Motivlaufs, hoechste Breite eines
#     abzuschaelenden anliegenden Streifens (mm).
# EN: Largest gap within a motif run, maximum width of an attached strip
#     to peel off (mm).
_AR_LUECKE_MM = 0.75
_AR_STREIFEN_MAX_MM = 2.5
# DE: Abgesetzte Streifen direkt am Bildrand bis zu dieser Breite (mm)
#     werden ignoriert (Scannerkante, Deckelrand).
# EN: Detached strips right at the image edge up to this width (mm) are
#     ignored (scanner edge, lid edge).
_AR_RANDSTREIFEN_MAX_MM = 5.0
# DE: Mindestanteil Nicht-Hintergrund im Motivrechteck (siehe Dichteprobe).
# EN: Minimum share of non-background within the motif rectangle (see
#     density check).
_AR_MIN_DICHTE = 0.4
# DE: Plausibilitaet: Mindestgroesse des Motivs (mm und Flaechenanteil).
# EN: Plausibility: minimum motif size (mm and area share).
_AR_MIN_MOTIV_MM = 8.0
_AR_MIN_MOTIV_FLAECHE = 0.005
# DE: Schieflage: groesster beruecksichtigter Winkel, kleinster gemeldeter.
# EN: Skew: largest angle considered, smallest one reported.
_AR_SCHIEF_MAX_GRAD = 10.0
_AR_SCHIEF_MIN_GRAD = 0.1


@dataclass
class Randvorschlag:
    """
    DE: Ergebnis der automatischen Randerkennung einer Seite. Raender in
        mm (bezogen auf die Seite MIT der ggf. vorgeschlagenen Drehung).
        `schieflage` ist die Korrektur in Grad (positiv = im Uhrzeiger-
        sinn), die auf `WorkingPage.rotation` aufaddiert werden soll --
        None, wenn nicht gefragt oder nicht erkennbar. `erkannt` ist
        False, wenn gar kein Rand gefunden wurde (alle Raender 0).

    EN: Result of the automatic border detection for one page. Margins in
        mm (relative to the page WITH the suggested rotation, if any).
        `schieflage` is the correction in degrees (positive = clockwise) to
        be ADDED to `WorkingPage.rotation` -- None if not requested or not
        detectable. `erkannt` is False if no border was found at all (all
        margins 0).
    """

    links: float = 0.0
    oben: float = 0.0
    rechts: float = 0.0
    unten: float = 0.0
    schieflage: float | None = None
    erkannt: bool = False

    def raender(self) -> tuple[float, float, float, float]:
        return self.links, self.oben, self.rechts, self.unten


def _ar_fenstersumme(maske: np.ndarray, s: int) -> np.ndarray:
    """DE: Summe ueber ein s x s-Fenster (s ungerade, zentriert) je Pixel,
        Rand fortgesetzt -- ueber ein Summenbild, damit schnell.
    EN: Sum over an s x s window (s odd, centred) per pixel, edges
        extended -- via a summed-area table, hence fast."""
    r = s // 2
    p = np.pad(maske.astype(np.int32), r + 1, mode="edge")
    p[0, :] = 0
    p[:, 0] = 0
    ii = p.cumsum(0).cumsum(1)
    h, b = maske.shape
    # DE: Fenster [y-r, y+r] in Originalkoordinaten = [y+1, y+2r+1] im Summenbild.
    # EN: Window [y-r, y+r] in original coordinates = [y+1, y+2r+1] in the table.
    a = ii[s:s + h, s:s + b]
    bb = ii[0:h, s:s + b]
    c = ii[s:s + h, 0:b]
    d = ii[0:h, 0:b]
    return a - bb - c + d


def _ar_erodieren(maske: np.ndarray, s: int) -> np.ndarray:
    if s <= 1:
        return maske
    return _ar_fenstersumme(maske, s) >= s * s


def _ar_dilatieren(maske: np.ndarray, s: int) -> np.ndarray:
    if s <= 1:
        return maske
    return _ar_fenstersumme(maske, s) > 0


def _ar_ungerade(px: float, minimum: int = 1) -> int:
    n = max(minimum, int(round(px)))
    return n if n % 2 == 1 else n + 1


def _ar_hauptlauf(profil: np.ndarray, mindest: float, max_luecke: int, randstreifen: int,
                  ) -> tuple[int, int] | None:
    """DE: Laeufe (kleine Luecken erlaubt) finden und alle zusammenfassen
        -- ausser schmalen Streifen direkt am Bildrand (hoechstens
        `randstreifen` breit, z. B. Scannerkante). Abgesetzte Motive
        (mehrere Seiten/Etiketten auf einem Scan, auch textarme) bleiben
        damit immer erhalten. Liefert (anfang, ende_exklusiv) oder None.
    EN: Find runs (small gaps allowed) and merge all of them -- except
        narrow strips right at the image edge (at most `randstreifen`
        wide, e.g. a scanner edge). Detached motifs (several pages/labels
        on one scan, even ones with little text) are thus always kept.
        Returns (start, end_exclusive) or None."""
    aktiv = profil >= mindest
    laeufe: list[list[int]] = []
    i, n = 0, len(profil)
    while i < n:
        if aktiv[i]:
            j = i
            while j < n and aktiv[j]:
                j += 1
            if laeufe and i - laeufe[-1][1] <= max_luecke:
                laeufe[-1][1] = j
            else:
                laeufe.append([i, j])
            i = j
        else:
            i += 1
    if not laeufe:
        return None
    rand = max(1, randstreifen // 3)
    behalten = [
        l for l in laeufe
        if not ((l[0] <= rand or l[1] >= n - rand) and l[1] - l[0] <= randstreifen)
    ]
    if not behalten:
        return None
    return behalten[0][0], behalten[-1][1]


def _ar_analysebild(bild: Image.Image, dpi: float) -> tuple[np.ndarray, float]:
    """DE: Graustufen-Analysebild (float) und die Groesse eines seiner
        Pixel in mm. EN: Greyscale analysis image (float) and the size of
        one of its pixels in mm."""
    grau = bild.convert("L")
    b, h = grau.size
    mm_pro_px = _MM_PRO_ZOLL / dpi
    laengste_mm = max(b, h) * mm_pro_px
    ziel_mm = max(_AR_PIXEL_MM, laengste_mm / _AR_MAX_PIXEL)
    faktor = max(1.0, ziel_mm / mm_pro_px)
    if faktor > 1.0:
        nb, nh = max(1, round(b / faktor)), max(1, round(h / faktor))
        grau = grau.resize((nb, nh), Image.Resampling.BOX)
    grau = grau.filter(ImageFilter.MedianFilter(3))
    px_mm = (b * mm_pro_px) / grau.size[0]
    return np.asarray(grau, dtype=np.float32), px_mm


def _ar_streuung(werte: np.ndarray) -> float:
    if werte.size == 0:
        return 0.0
    return float(1.4826 * np.median(np.abs(werte - np.median(werte))))


def _ar_motiv_finden(g: np.ndarray, px_mm: float) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """
    DE: Kern der Randerkennung auf dem Analysebild. Liefert (bereinigte
        Motivmaske, (x0, y0, x1, y1) exklusiv in Analysepixeln) oder None,
        wenn kein Rand erkennbar ist.
    EN: Core of the border detection on the analysis image. Returns
        (cleaned motif mask, (x0, y0, x1, y1) exclusive in analysis
        pixels) or None if no border is detectable.
    """
    h, b = g.shape
    if h < 16 or b < 16:
        return None
    ring = max(2, int(round(min(h, b) * _AR_RING_ANTEIL)))
    ringwerte = np.concatenate([
        g[:ring, :].ravel(), g[-ring:, :].ravel(), g[ring:-ring, :ring].ravel(), g[ring:-ring, -ring:].ravel(),
    ])

    # DE: Hintergrundmodelle aus dem Kantenring. EN: Background models from the edge ring.
    schwelle_dunkel: float | None = None
    schwelle_hell: float | None = None
    dunkel = ringwerte[ringwerte <= _AR_DUNKEL_KANDIDAT]
    if dunkel.size >= _AR_MODELL_MINDESTANTEIL * ringwerte.size:
        mu = float(np.median(dunkel))
        schwelle_dunkel = min(mu + max(35.0, 4.0 * _ar_streuung(dunkel)), _AR_DUNKEL_MAX_SCHWELLE)
    hell = ringwerte[ringwerte >= _AR_HELL_KANDIDAT]
    mu_hell = 0.0
    if hell.size >= _AR_MODELL_MINDESTANTEIL * ringwerte.size:
        mu_hell = float(np.median(hell))
        streu = _ar_streuung(hell)
        if mu_hell >= _AR_HELL_MIN_GIPFEL and streu <= _AR_HELL_MAX_STREUUNG:
            schwelle_hell = mu_hell - max(15.0, 4.0 * streu)
    if schwelle_dunkel is None and schwelle_hell is None:
        return None

    def maske_bilden() -> np.ndarray:
        bg = np.zeros(g.shape, dtype=bool)
        if schwelle_dunkel is not None:
            bg |= g <= schwelle_dunkel
        if schwelle_hell is not None:
            bg |= g >= schwelle_hell
        return ~bg

    # DE: Zweiter Durchgang: Papierhelligkeit des Motivs gegen die Modelle
    #     pruefen (z. B. weisser Hintergrund und fast weisses Papier).
    # EN: Second pass: check the motif's paper brightness against the
    #     models (e.g. white background and almost-white paper).
    motiv = maske_bilden()
    if motiv.any():
        papier = float(np.median(g[motiv]))
        if schwelle_hell is not None and mu_hell - papier < _AR_MIN_KONTRAST:
            schwelle_hell = None
        elif schwelle_hell is not None and schwelle_hell <= papier + 8:
            schwelle_hell = (mu_hell + papier) / 2.0
        # DE: Fuer das dunkle Modell zaehlt alles Nicht-Dunkle als Papier
        #     (sonst verfaelscht Schrift auf weissem Papier die Schaetzung).
        # EN: For the dark model everything non-dark counts as paper
        #     (otherwise text on white paper skews the estimate).
        if schwelle_dunkel is not None:
            nicht_dunkel = g[g > schwelle_dunkel]
            papier_d = float(np.median(nicht_dunkel)) if nicht_dunkel.size else 0.0
            if schwelle_dunkel >= papier_d - 20:
                schwelle_dunkel = None if papier_d < 60 else min(schwelle_dunkel, papier_d / 2.0)
        if schwelle_dunkel is None and schwelle_hell is None:
            return None
        motiv = maske_bilden()

    # DE: Dichteprobe: Ist im gefundenen Rechteck nur wenig "Nicht-
    #     Hintergrund" (z. B. Schrift auf weissem Papier, das selbst als
    #     heller Hintergrund gilt), ist kein Scannerrand vom Papier zu
    #     unterscheiden -- dann das helle Modell verwerfen und nur mit dem
    #     dunklen weiterversuchen, sonst kein Rand.
    # EN: Density check: if the rectangle found contains little "non-
    #     background" (e.g. text on white paper that itself counts as
    #     bright background), no scanner border can be told apart from the
    #     paper -- then drop the bright model and retry with the dark one
    #     only, otherwise no border.
    for _versuch in range(2):
        ergebnis = _ar_motiv_ausschneiden(g, px_mm, motiv)
        if ergebnis is not None:
            x0, y0, x1, y1 = ergebnis[1]
            if float(motiv[y0:y1, x0:x1].mean()) >= _AR_MIN_DICHTE:
                return ergebnis
        if schwelle_hell is None or schwelle_dunkel is None:
            return None
        schwelle_hell = None
        motiv = maske_bilden()
    return None


def _ar_motiv_ausschneiden(g: np.ndarray, px_mm: float, motiv: np.ndarray,
                           ) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """DE: Motivmaske bereinigen (Schliessen/Oeffnen), Motivrechteck per
        Projektionen bestimmen, anliegende Streifen abschaelen, Plausi-
        bilitaet pruefen. EN: Clean the motif mask (closing/opening),
        determine the motif rectangle via projections, peel off attached
        strips, check plausibility."""
    h, b = g.shape
    s_zu = _ar_ungerade(_AR_SCHLIESSEN_MM / px_mm, 1)
    s_auf = _ar_ungerade(_AR_OEFFNEN_MM / px_mm, 3)
    motiv = _ar_erodieren(_ar_dilatieren(motiv, s_zu), s_zu)
    motiv = _ar_dilatieren(_ar_erodieren(motiv, s_auf), s_auf)
    if not motiv.any():
        return None

    # DE: Hauptmotiv per Projektionen (zweimal abwechselnd Zeilen/Spalten).
    # EN: Main motif via projections (twice alternating rows/columns).
    luecke = max(1, int(round(_AR_LUECKE_MM / px_mm)))
    randstreifen = max(2, int(round(_AR_RANDSTREIFEN_MAX_MM / px_mm)))
    x0, y0, x1, y1 = 0, 0, b, h
    for _ in range(2):
        lauf = _ar_hauptlauf(motiv[:, x0:x1].sum(axis=1), s_auf, luecke, randstreifen)
        if lauf is None:
            return None
        y0, y1 = lauf
        lauf = _ar_hauptlauf(motiv[y0:y1, :].sum(axis=0), s_auf, luecke, randstreifen)
        if lauf is None:
            return None
        x0, x1 = lauf

    # DE: Aussen anliegende schmale Streifen (Schatten, Glanzkante)
    #     abschaelen: Spalten/Zeilen am Motivrand, deren Motivpixel
    #     ueberwiegend deutlich von der Papierhelligkeit abweichen.
    # EN: Peel off narrow strips lying against the outside (shadow, glare
    #     edge): columns/rows at the motif edge whose motif pixels mostly
    #     deviate clearly from the paper brightness.
    innen = motiv[y0:y1, x0:x1]
    werte = g[y0:y1, x0:x1][innen]
    if werte.size:
        papier = float(np.median(werte))
        abweichung = max(35.0, 3.0 * _ar_streuung(werte))
        streifen = motiv & (np.abs(g - papier) > abweichung)
        max_streifen = max(1, int(round(_AR_STREIFEN_MAX_MM / px_mm)))

        def schaelen(anfang: int, schritt: int, ist_spalte: bool, quer: tuple[int, int]) -> int:
            q0, q1 = quer
            rand = (q1 - q0) // 10
            q0, q1 = q0 + rand, max(q0 + rand + 1, q1 - rand)
            # DE: Motivausdehnung in Schaelrichtung. EN: Motif extent in the peel direction.
            grenze = (x1 - x0) if ist_spalte else (y1 - y0)

            def ist_streifen(pos: int) -> bool:
                if ist_spalte:
                    m, st = motiv[q0:q1, pos], streifen[q0:q1, pos]
                else:
                    m, st = motiv[pos, q0:q1], streifen[pos, q0:q1]
                anz = int(m.sum())
                return anz > 0 and int(st.sum()) >= 0.5 * anz

            # DE: Die aeusserste Spalte darf ein Mischpixel (Uebergang
            #     Hintergrund/Streifen) sein, danach muss der Streifen folgen.
            # EN: The outermost column may be a mixed pixel (transition
            #     background/strip), the strip must follow right after.
            n = 0
            if not ist_streifen(anfang):
                if grenze < 3 or not ist_streifen(anfang + schritt):
                    return 0
                n = 1
            while n < max_streifen and n < grenze // 3 and ist_streifen(anfang + n * schritt):
                n += 1
            return n if n < max_streifen and n < grenze // 3 else 0

        dx0 = schaelen(x0, 1, True, (y0, y1))
        dx1 = schaelen(x1 - 1, -1, True, (y0, y1))
        dy0 = schaelen(y0, 1, False, (x0, x1))
        dy1 = schaelen(y1 - 1, -1, False, (x0, x1))
        if x1 - dx1 - (x0 + dx0) > 2 and y1 - dy1 - (y0 + dy0) > 2:
            x0, x1, y0, y1 = x0 + dx0, x1 - dx1, y0 + dy0, y1 - dy1

    # DE: Plausibilitaet. EN: Plausibility.
    breite_mm, hoehe_mm = (x1 - x0) * px_mm, (y1 - y0) * px_mm
    if breite_mm < _AR_MIN_MOTIV_MM or hoehe_mm < _AR_MIN_MOTIV_MM:
        return None
    if (x1 - x0) * (y1 - y0) < _AR_MIN_MOTIV_FLAECHE * b * h:
        return None
    return motiv, (x0, y0, x1, y1)


def raender_erkennen(bild: Image.Image, dpi: float, sicherheitsabstand_mm: float = 0.0,
                     ) -> tuple[float, float, float, float]:
    """
    DE: Erkennt in einem (bereits wie angezeigt gedrehten/gespiegelten)
        Seitenbild den Scannerhintergrund um das Motiv und liefert die
        abzuschneidenden Raender (links, oben, rechts, unten) in mm. Das
        Motiv wird als umschliessendes Rechteck behalten (bei schiefem
        Motiv also inkl. kleiner Hintergrundzwickel -- nichts vom Motiv
        geht verloren). `sicherheitsabstand_mm` (0..3) wird an jeder
        erkannten Kante um das Motiv herum stehen gelassen. Ist kein Rand
        erkennbar, kommt (0, 0, 0, 0).

    EN: Detects the scanner background around the motif in a page image
        (already rotated/mirrored as displayed) and returns the margins to
        cut away (left, top, right, bottom) in mm. The motif is kept as its
        bounding rectangle (for a skewed motif thus including small
        background wedges -- nothing of the motif is lost).
        `sicherheitsabstand_mm` (0..3) is left standing around the motif on
        every detected edge. If no border is detectable, (0, 0, 0, 0) is
        returned.
    """
    g, px_mm = _ar_analysebild(bild, dpi)
    ergebnis = _ar_motiv_finden(g, px_mm)
    if ergebnis is None:
        return 0.0, 0.0, 0.0, 0.0
    _motiv, (x0, y0, x1, y1) = ergebnis
    h, b = g.shape
    sicher = max(0.0, min(3.0, float(sicherheitsabstand_mm)))
    raender = (x0 * px_mm, y0 * px_mm, (b - x1) * px_mm, (h - y1) * px_mm)
    return tuple(max(0.0, round(r - sicher, 2)) if r > 0 else 0.0 for r in raender)  # type: ignore[return-value]


def _ar_kante_anpassen(t: np.ndarray, s: np.ndarray) -> tuple[float, int, float] | None:
    """DE: Robuste Gerade s = a*t + c; liefert (Steigung a, Punktzahl,
        Restfehler) oder None. EN: Robust line s = a*t + c; returns
        (slope a, point count, residual) or None."""
    if t.size < 15:
        return None
    a, c = np.polyfit(t, s, 1)
    for _ in range(2):
        rest = s - (a * t + c)
        grenze = max(1.5, 2.5 * _ar_streuung(rest))
        gut = np.abs(rest) <= grenze
        if gut.sum() < 15:
            return None
        t, s = t[gut], s[gut]
        a, c = np.polyfit(t, s, 1)
    rest = s - (a * t + c)
    return float(a), int(t.size), _ar_streuung(rest)


def schieflage_erkennen(bild: Image.Image, dpi: float) -> float | None:
    """
    DE: Schaetzt aus den Kanten des Motivs (gegen den Scannerhintergrund),
        um wie viel Grad das Bild zusaetzlich gedreht werden muesste, um
        gerade zu stehen -- in der Konvention der App (positiv = im
        Uhrzeigersinn), zum AUFADDIEREN auf die schon enthaltene Drehung
        (wie rotate.schraeglagen_korrektur_erkennen, aber unabhaengig von
        Textzeilen). None, wenn keine Kante verlaesslich messbar ist.

    EN: Estimates from the motif's edges (against the scanner background)
        how many degrees the image would additionally have to be rotated to
        stand straight -- in the app's convention (positive = clockwise),
        to be ADDED to the rotation already contained (like
        rotate.schraeglagen_korrektur_erkennen, but independent of text
        lines). None if no edge can be measured reliably.
    """
    g, px_mm = _ar_analysebild(bild, dpi)
    ergebnis = _ar_motiv_finden(g, px_mm)
    if ergebnis is None:
        return None
    motiv, (x0, y0, x1, y1) = ergebnis
    h, b = g.shape
    min_rand = max(2, int(round(1.0 / px_mm)))
    schaetzungen: list[tuple[float, int]] = []

    def kante(ist_vertikal: bool, von_vorn: bool) -> None:
        if ist_vertikal:
            a, e = y0 + (y1 - y0) * 15 // 100, y1 - (y1 - y0) * 15 // 100
            ausschnitt = motiv[a:e, x0:x1]
        else:
            a, e = x0 + (x1 - x0) * 15 // 100, x1 - (x1 - x0) * 15 // 100
            ausschnitt = motiv[y0:y1, a:e].T
        if ausschnitt.shape[0] < 15:
            return
        voll = ausschnitt if von_vorn else ausschnitt[:, ::-1]
        hat = voll.any(axis=1)
        pos = np.argmax(voll, axis=1).astype(np.float64)
        # DE: Absolute Lage, Bildkante: Punkte am Bildrand sind abgeschnitten.
        # EN: Absolute position, image edge: points at the image border are clipped.
        basis = x0 if ist_vertikal else y0
        laenge = b if ist_vertikal else h
        absolut = basis + pos if von_vorn else (basis + voll.shape[1] - 1 - pos)
        gueltig = hat & (absolut >= min_rand) & (absolut <= laenge - 1 - min_rand)
        if gueltig.sum() < 0.3 * len(gueltig):
            return
        t = np.arange(a, e, dtype=np.float64)[gueltig]
        ergebnis_kante = _ar_kante_anpassen(t, absolut[gueltig])
        if ergebnis_kante is None:
            return
        steigung, anzahl, restfehler = ergebnis_kante
        if restfehler > 2.5:
            return
        grad = math.degrees(math.atan(steigung))
        # DE: Linke/rechte Kante: x = -tan(theta)*y -> Korrektur = +atan;
        #     obere/untere Kante: y = tan(theta)*x -> Korrektur = -atan.
        # EN: Left/right edge: x = -tan(theta)*y -> correction = +atan;
        #     top/bottom edge: y = tan(theta)*x -> correction = -atan.
        korrektur = grad if ist_vertikal else -grad
        if abs(korrektur) <= _AR_SCHIEF_MAX_GRAD:
            schaetzungen.append((korrektur, anzahl))

    kante(True, True)
    kante(True, False)
    kante(False, True)
    kante(False, False)
    if not schaetzungen:
        return None
    werte = np.array([w for w, _ in schaetzungen])
    median = float(np.median(werte))
    nah = [(w, n) for w, n in schaetzungen if abs(w - median) <= 0.75]
    if len(schaetzungen) >= 2 and len(nah) < 2:
        return None
    gesamt = sum(n for _, n in nah)
    mittel = sum(w * n for w, n in nah) / gesamt
    if abs(mittel) < _AR_SCHIEF_MIN_GRAD:
        return 0.0
    return round(mittel, 2)


def seite_raender_erkennen(wp: WorkingPage, sicherheitsabstand_mm: float = 0.0,
                           schieflage: bool = False) -> Randvorschlag:
    """
    DE: Randvorschlag fuer eine Arbeitsseite, so gerendert wie angezeigt
        (Drehung/Spiegelung). Mit `schieflage=True` wird zuerst die
        Schieflage geschaetzt und der Rand auf der damit geraderueckten
        Seite gemessen; die Korrektur steht in `Randvorschlag.schieflage`
        und muss vom Aufrufer auf `wp.rotation` aufaddiert werden (die
        Funktion selbst aendert `wp` nicht).

    EN: Border suggestion for a working page, rendered as displayed
        (rotation/mirror). With `schieflage=True`, the skew is estimated
        first and the border is measured on the page straightened by it;
        the correction is in `Randvorschlag.schieflage` and must be added
        to `wp.rotation` by the caller (the function itself does not
        modify `wp`).
    """
    bild, dpi = rotiertes_bild(wp.source, wp.rotation, wp.spiegel_h, wp.spiegel_v, dpi=_AR_RENDER_DPI)
    korrektur: float | None = None
    if schieflage:
        korrektur = schieflage_erkennen(bild, dpi)
        if korrektur:
            bild, dpi = rotiertes_bild(
                wp.source, normalisiert(wp.rotation + korrektur), wp.spiegel_h, wp.spiegel_v, dpi=_AR_RENDER_DPI,
            )
    raender = raender_erkennen(bild, dpi, sicherheitsabstand_mm)
    erkannt = any(r > 0 for r in raender)
    return Randvorschlag(*raender, schieflage=korrektur, erkannt=erkannt)
