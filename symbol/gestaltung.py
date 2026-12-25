"""
DE: Gemeinsame Gestaltung (Telefonanleitungen.de-Linie) fuer Programmsymbole
    und Handbuch-Koepfe: Farben, Hoerer als Vektor (nachgezeichnet nach dem
    Favicon), Hilfsfunktionen zum Zeichnen mit Pillow und SVG-Ausgabe.
    Genutzt von PDF-Werkzeug (symbol/symbol_erzeugen.py) und Diskettenretter.
    Regeln: siehe GESTALTUNG.md im selben Ordner.
    Diese Datei ist eine KOPIE aus ~/Softwareentwicklung/Gemeinsame-Grafik/
    (dort aendern, dann hierher kopieren), damit der Bau eigenstaendig bleibt.
EN: Shared design (Telefonanleitungen.de line) for program icons and manual
    headers: colours, handset as a vector (traced from the favicon), helpers
    for drawing with Pillow and SVG output. Used by the PDF tool
    (symbol/symbol_erzeugen.py) and the floppy rescuer.
    Rules: see GESTALTUNG.md in the same folder.
    This file is a COPY from ~/Softwareentwicklung/Gemeinsame-Grafik/
    (change it there, then copy it here) so the build stays self-contained.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# DE: Farben (aus dem Schriftzug, leicht kraeftiger, da die Vorlage grau
#     ueberzogen ist). EN: Colours (from the lettering, slightly stronger,
#     since the template is washed grey).
BLAUGRAU = (0x4A, 0x6A, 0x80)     # #4A6A80 Schrift / Hoerer / Rahmen
BLAUGRAU_DUNKEL = (0x34, 0x4D, 0x5E)  # #344D5E Umriss bei Bedarf
ROT = (0xC0, 0x45, 0x2C)          # #C0452C Punkte / PDF-Band
PAPIER = (0xFB, 0xFA, 0xF6)       # #FBFAF6 Blatt
FALZ = (0xDD, 0xE3, 0xE8)         # #DDE3E8 Eselsohr-Rueckseite
WEISS = (0xFF, 0xFF, 0xFF)


def _bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


# DE: Hoerer im Raster 0..100 (y nach unten), nachgezeichnet nach dem Favicon.
#     Mittellinie = kubische Bezierkurve; Koerper = Mittellinie mit Breite,
#     die zu den Enden hin (Hoer-/Sprechmuschel) anschwillt; vor jedem Ende
#     liegt durch eine Fuge getrennt eine schmale Leiste (Muschelrand).
# EN: Handset in a 0..100 grid (y down), traced from the favicon. Centre
#     line = cubic Bezier; body = centre line with a width that swells
#     towards the ends (ear/mouth piece); in front of each end, separated by
#     a gap, lies a narrow bar (piece rim).
HOERER_KURVE = ((42.0, 13.0), (8.0, 14.0), (44.0, 106.0), (82.0, 72.0))
BREITE_MITTE = 11.0
BREITE_ENDE = 21.0
ENDE_ANTEIL = 0.16      # DE: Kurvenanteil des Anschwellens / EN: swell share
LEISTE_DICKE = 4.6
LUECKE = 3.4            # DE: Trennfuge / EN: separating gap


def hoerer_teile(schritte: int = 96, klein: bool = False, faktor: float | None = None):
    """DE: Liefert die Teile des Hoerers als Polygone (Punktlisten im Raster
    0..100): Koerper, Leiste oben, Leiste unten.
    EN: Returns the handset parts as polygons (point lists in the 0..100
    grid): body, top bar, bottom bar.
    DE: klein=True (Symbole bis 32 px): Koerper kraeftiger, Leisten ohne
        Fuge angesetzt, damit nichts verschwimmt.
    EN: klein=True (icons up to 32 px): stronger body, bars attached without
        a gap so nothing blurs."""
    # DE: faktor (optional) ueberschreibt die Staerke, z. B. 1.9 fuer die
    #     Kleinstfassung (16/24 px). EN: optional override, e.g. 1.9 for 16/24 px.
    if faktor is None:
        faktor = 1.45 if klein else 1.0
    p = HOERER_KURVE

    def punkt(t):
        return _bezier(*p, t)

    def richtung(t):
        a, b = punkt(max(0, t - 1e-3)), punkt(min(1, t + 1e-3))
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy) or 1
        return (-dy / l, dx / l), (dx / l, dy / l)

    def breite(t):
        r = min(t, 1 - t) / ENDE_ANTEIL
        if r >= 1:
            return BREITE_MITTE * faktor
        weich = (1 - r) ** 2
        return (BREITE_MITTE + (BREITE_ENDE - BREITE_MITTE) * weich) * faktor

    links, rechts = [], []
    for i in range(schritte + 1):
        t = i / schritte
        (nx, ny), _ = richtung(t)
        x, y = punkt(t)
        h = breite(t) / 2
        links.append((x + nx * h, y + ny * h))
        rechts.append((x - nx * h, y - ny * h))
    koerper = links + rechts[::-1]

    def leiste(t, vor):
        (nx, ny), (tx, ty) = richtung(t)
        x, y = punkt(t)
        x += tx * vor * LUECKE
        y += ty * vor * LUECKE
        h = BREITE_ENDE / 2
        d = LEISTE_DICKE * vor
        a = (x + nx * h, y + ny * h)
        b = (x - nx * h, y - ny * h)
        return [a, b, (b[0] + tx * d, b[1] + ty * d), (a[0] + tx * d, a[1] + ty * d)]

    if klein:
        return (koerper,)
    return koerper, leiste(0.0, -1), leiste(1.0, 1)


def hoerer_zeichnen(zeichnen: ImageDraw.ImageDraw, kasten, farbe, klein: bool = False,
                    faktor: float | None = None) -> None:
    """DE: Hoerer in den Kasten (x0, y0, x1, y1) zeichnen (klein/faktor: s. hoerer_teile).
    EN: Draw the handset into the box (x0, y0, x1, y1) (klein/faktor: see hoerer_teile)."""
    x0, y0, x1, y1 = kasten
    sx, sy = (x1 - x0) / 100, (y1 - y0) / 100
    for teil in hoerer_teile(klein=klein, faktor=faktor):
        zeichnen.polygon([(x0 + x * sx, y0 + y * sy) for x, y in teil], fill=farbe)


def hoerer_svg(datei: Path, farbe=BLAUGRAU) -> None:
    """DE: Hoerer als SVG (viewBox 0 0 100 100) schreiben.
    EN: Write the handset as SVG (viewBox 0 0 100 100)."""
    hexf = "#%02X%02X%02X" % farbe
    pfade = []
    for teil in hoerer_teile():
        d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in teil) + " Z"
        pfade.append(f'  <path d="{d}" fill="{hexf}"/>')
    datei.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">\n'
                     + "\n".join(pfade) + "\n</svg>\n", encoding="utf-8")


def schrift(punkte: int, fett: bool = True) -> ImageFont.FreeTypeFont:
    """DE: Systemschrift suchen (Mac/Windows/Linux). EN: Find a system font."""
    kandidaten = (
        ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        if fett else
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    for k in kandidaten:
        if Path(k).exists():
            return ImageFont.truetype(k, punkte)
    return ImageFont.load_default()


def punktreihe(zeichnen, x, y, d, abstand, linie):
    """DE: Punktreihe des Schriftzugs: 2 hohle Kreise + 3 rote Punkte.
    EN: Dot row of the lettering: 2 hollow circles + 3 red dots."""
    for i in range(5):
        k = (x + i * abstand, y, x + i * abstand + d, y + d)
        if i < 2:
            zeichnen.ellipse(k, outline=BLAUGRAU, width=linie)
        else:
            zeichnen.ellipse(k, fill=ROT)


def blatt_zeichnen(zeichnen, kasten, linie: int, eselsohr: float = 0.24) -> None:
    """DE: Dokumentblatt mit Eselsohr oben rechts (Papier, blaugrauer Rand).
    EN: Document sheet with dog-ear top right (paper, blue-grey outline)."""
    x0, y0, x1, y1 = kasten
    e = (x1 - x0) * eselsohr
    umriss = [(x0, y0), (x1 - e, y0), (x1, y0 + e), (x1, y1), (x0, y1)]
    zeichnen.polygon(umriss, fill=PAPIER)
    zeichnen.line(umriss + [umriss[0]], fill=BLAUGRAU, width=linie, joint="curve")
    zeichnen.polygon([(x1 - e, y0), (x1 - e, y0 + e), (x1, y0 + e)], fill=FALZ,
                     outline=BLAUGRAU, width=linie)


def dokument_symbol(n: int, band_text: str = "PDF", band_farbe=ROT) -> Image.Image:
    """DE: Programmsymbol der Linie (Entwurf A) in n x n Pixeln, fuer jede
        Groesse eigens gezeichnet (Raster 1024): Blatt 180..844 x 80..944,
        Hoerer im Kasten 250..700 x 170..620, Band 660..860 mit Text
        (ab 32 px; darunter nur das farbige Band). Bis 32 px kraeftigerer
        Hoerer ohne Fugen.
    EN: Program icon of the line (draft A) at n x n pixels, drawn separately
        for each size (1024 grid): sheet 180..844 x 80..944, handset box
        250..700 x 170..620, band 660..860 with text (from 32 px; below that
        only the coloured band). Up to 32 px a stronger handset without gaps."""
    ueber = 4 if n <= 64 else 2
    s = n * ueber / 1024
    bild = Image.new("RGBA", (n * ueber, n * ueber), (0, 0, 0, 0))
    z = ImageDraw.Draw(bild)
    blatt_zeichnen(z, (180 * s, 80 * s, 844 * s, 944 * s), max(2, round(26 * s)))
    hoerer_zeichnen(z, (250 * s, 170 * s, 700 * s, 620 * s), BLAUGRAU, klein=n <= 32)
    z.rectangle((180 * s, 660 * s, 844 * s, 860 * s), fill=band_farbe)
    if n >= 32 and band_text:
        f = schrift(round(190 * s))
        w = z.textlength(band_text, font=f)
        z.text((512 * s - w / 2, 655 * s), band_text, font=f, fill=WEISS)
    return bild.resize((n, n), Image.LANCZOS)


def kopfbild(symbol: Image.Image, hoehe: int = 240) -> Image.Image:
    """DE: Kopf fuer Anleitungen: Symbol links, rechts Punktreihe ueber dem
        Schriftzug "telefonanleitungen.de" (fett + ".de" normal, Blaugrau),
        transparenter Hintergrund.
    EN: Header for manuals: icon left, on the right the dot row above the
        lettering "telefonanleitungen.de" (bold + ".de" regular, blue-grey),
        transparent background."""
    f_fett, f_norm = schrift(round(hoehe * 0.34)), schrift(round(hoehe * 0.34), fett=False)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w1 = probe.textlength("telefonanleitungen", font=f_fett)
    w2 = probe.textlength(".de", font=f_norm)
    luft = round(hoehe * 0.12)
    breite = hoehe + luft + round(w1 + w2) + 8
    bild = Image.new("RGBA", (breite, hoehe), (0, 0, 0, 0))
    bild.alpha_composite(symbol.resize((hoehe, hoehe), Image.LANCZOS), (0, 0))
    z = ImageDraw.Draw(bild)
    x = hoehe + luft
    d = round(hoehe * 0.13)
    punktreihe(z, x + 4, round(hoehe * 0.20), d, round(d * 1.55), max(2, round(d * 0.14)))
    z.text((x, round(hoehe * 0.42)), "telefonanleitungen", font=f_fett, fill=BLAUGRAU)
    z.text((x + w1, round(hoehe * 0.42)), ".de", font=f_norm, fill=BLAUGRAU)
    return bild


def pdf_zeichen(zeichnen, kasten, n: int, s: float) -> None:
    """DE: Kennzeichen "PDF-Blatt": rotes Blatt mit hellem Eselsohr, weisses
        "PDF" (Text ab 32 px). Kasten in Bildpixeln.
    EN: Badge "PDF sheet": red sheet with light dog-ear, white "PDF" (text
        from 32 px). Box in image pixels."""
    x0, y0, x1, y1 = kasten
    e = (x1 - x0) * 0.28
    umriss = [(x0, y0), (x1 - e, y0), (x1, y0 + e), (x1, y1), (x0, y1)]
    # DE: heller Saum trennt das Blatt vom Hoerer. EN: light rim separates it.
    zeichnen.line(umriss + [umriss[0]], fill=PAPIER, width=max(2, round(26 * s)), joint="curve")
    zeichnen.polygon(umriss, fill=ROT)
    zeichnen.polygon([(x1 - e, y0), (x1 - e, y0 + e), (x1, y0 + e)], fill=(0xE8, 0x9A, 0x88))
    if n >= 32:
        f = schrift(round((x1 - x0) * 0.40))
        w = zeichnen.textlength("PDF", font=f)
        zeichnen.text(((x0 + x1) / 2 - w / 2, y0 + (y1 - y0) * 0.40), "PDF", font=f, fill=WEISS)


def rahmen_symbol(n: int, kennzeichen=pdf_zeichen, variante: str = "D1") -> Image.Image:
    """DE: Programmsymbol der Linie (Entwurf D = B + C): abgerundeter Rahmen
        wie das Favicon, oben links die Punktreihe des Schriftzugs (ab 48 px),
        Hoerer, rechts unten ein Kennzeichen (PDF-Blatt; beim Diskettenretter
        die Diskette). kennzeichen(zeichnen, kasten, n, s) zeichnet es.
        Raster 1024 (D1): Rahmen 100..924, Linie 40, Radius 180;
        Punktreihe x 190, y 175, Punkt 62, Abstand 92 (5 Stueck);
        Hoerer-Kasten 150..570 x 260..680 (bis 32 px 130..610 x 150..630);
        Kennzeichen 545..880 x 500..880 mit Papier-Saum 26.
        Kleinstfassung 16/24 px: Rahmen 0..1024 mit 1 px (24: 1,5 px) Linie,
        Hoerer-Kasten 95..715 x 80..700 mit Staerke 1.9, Kennzeichen
        575..940 x 545..940.
        D2: ohne Punktreihe im Rahmen, Punkte stattdessen als Leiste ueber
        dem Rahmen-Oberrand (Rahmen 100..924 x 200..924).
    EN: Program icon of the line (draft D = B + C): rounded frame like the
        favicon, dot row of the lettering top left (from 48 px), handset,
        badge bottom right (PDF sheet; for the floppy rescuer the floppy).
        kennzeichen(draw, box, n, s) draws it."""
    ueber = 4 if n <= 64 else 2
    s = n * ueber / 1024
    bild = Image.new("RGBA", (n * ueber, n * ueber), (0, 0, 0, 0))
    z = ImageDraw.Draw(bild)
    klein = n <= 32
    linie = max(2, round((52 if klein else 40) * s))
    if variante == "D2":
        z.rounded_rectangle((100 * s, 200 * s, 924 * s, 924 * s), radius=170 * s, fill=PAPIER,
                            outline=BLAUGRAU, width=linie)
        if n >= 32:
            d = 104 if n >= 64 else 130
            abst = (824 - d) / 4
            punktreihe(z, 100 * s, 50 * s, d * s, abst * s, max(2, round(18 * s)))
        hoerer_zeichnen(z, (140 * s, 250 * s, 560 * s, 670 * s), BLAUGRAU, klein=klein)
        kennzeichen(z, (545 * s, 520 * s, 880 * s, 880 * s), n, s)
    elif n <= 24:
        # DE: Kleinstfassung (16/24 px, Mathias 25.12.2026: bei 16 px war der
        #     Hoerer kaum zu sehen): Rahmen bis an den Rand mit genau 1 px
        #     Linie (auf das Pixelraster gelegt), Hoerer groesser und deutlich
        #     kraeftiger (Faktor 1.9), Kennzeichen etwas kleiner in der Ecke.
        # EN: Tiniest version (16/24 px): frame to the edge with exactly 1 px
        #     line (snapped to the pixel grid), handset larger and much
        #     stronger (factor 1.9), badge slightly smaller in the corner.
        rand = ueber * (1 if n <= 16 else 1.5)
        z.rounded_rectangle((0, 0, n * ueber - 1, n * ueber - 1), radius=230 * s, fill=PAPIER,
                            outline=BLAUGRAU, width=round(rand))
        hoerer_zeichnen(z, (95 * s, 80 * s, 715 * s, 700 * s), BLAUGRAU, klein=True, faktor=1.9)
        kennzeichen(z, (575 * s, 545 * s, 940 * s, 940 * s), n, s)
    else:
        z.rounded_rectangle((100 * s, 100 * s, 924 * s, 924 * s), radius=180 * s, fill=PAPIER,
                            outline=BLAUGRAU, width=linie)
        if n >= 48:
            punktreihe(z, 190 * s, 175 * s, 62 * s, 92 * s, max(2, round(12 * s)))
            hoerer_zeichnen(z, (150 * s, 260 * s, 570 * s, 680 * s), BLAUGRAU, klein=klein)
        else:
            hoerer_zeichnen(z, (130 * s, 150 * s, 610 * s, 630 * s), BLAUGRAU, klein=klein)
        kennzeichen(z, (545 * s, 500 * s, 880 * s, 880 * s), n, s)
    return bild.resize((n, n), Image.LANCZOS)
