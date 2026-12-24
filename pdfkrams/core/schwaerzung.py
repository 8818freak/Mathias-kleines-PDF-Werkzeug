"""
DE: Schwaerzen (Redaction) -- brennt deckend schwarze Rechtecke dauerhaft
    in die Bildpixel einer Seite ein, statt sie nur optisch zu ueberdecken.
    Das ist der entscheidende Unterschied zu einem einfachen schwarzen
    Kasten auf einer unveraenderten PDF-Seite: liesse man die Original-
    Vektorseite (Text/Grafik) im PDF bestehen und legte nur eine schwarze
    Flaeche DARUEBER, waere der darunterliegende Text weiterhin markier-
    und kopierbar bzw. durch simples Entfernen der Flaeche wieder
    sichtbar -- ein haeufiger, ernsthafter Fehler bei "Schwaerzungen" in
    echten Aktensystemen. Deshalb erzwingen alle Exportpfade (siehe
    combine.py, komprimierung.py) fuer Seiten mit Schwaerzungen die
    Rasterung (keine Vektor-Passthrough-Abkuerzung mehr) und brennen die
    Rechtecke danach in genau dieses Rasterbild ein -- was am Ende in der
    PDF landet, ist ein reines Bild ohne darunterliegenden Text/Vektor-
    inhalt in den geschwaerzten Bereichen.

EN: Redaction -- permanently burns fully opaque black rectangles into a
    page's image pixels, instead of merely visually covering them. This
    is the crucial difference from a plain black box on an otherwise
    unmodified PDF page: leaving the original vector page (text/graphics)
    intact in the PDF and placing only a black shape ON TOP of it would
    leave the underlying text still selectable/copyable, resp. visible
    again by simply removing the shape -- a common, serious mistake in
    real-world "redaction" of case files. That's why every export path
    (see combine.py, komprimierung.py) forces rasterization (no more
    vector-passthrough shortcut) for pages with redactions, and only then
    burns the rectangles into that very raster image -- what ends up in
    the PDF is a plain image with no underlying text/vector content left
    in the redacted areas.
"""

from __future__ import annotations

from PIL import Image, ImageDraw

# DE: Global verwendete Schwaerzungsfarbe -- deckend, keine Transparenz
#     (siehe Moduldocstring, warum "deckend" hier sicherheitsrelevant
#     ist). Standard Schwarz, wie in Akten/Verwaltungsschriftgut ueblich;
#     ueber pdfkrams.einstellungen (Praeferenzen-Dialog) umstellbar --
#     dieses Modul selbst bleibt bewusst Qt-frei, siehe farbe_setzen().
# EN: Globally used redaction color -- fully opaque, no transparency
#     (see module docstring for why "opaque" is safety-relevant here).
#     Defaults to black, as customary in case files/administrative
#     records; adjustable via pdfkrams.einstellungen (Preferences
#     dialog) -- this module itself deliberately stays Qt-free, see
#     farbe_setzen().
STANDARDFARBE = (0, 0, 0)
_aktuelle_farbe: tuple[int, int, int] = STANDARDFARBE


def farbe_setzen(rgb: tuple[int, int, int]) -> None:
    """DE: Legt die global verwendete Schwaerzungsfarbe fest (siehe
        schwaerzungen_anwenden). Wird von pdfkrams.einstellungen bei
        Programmstart und bei jeder Aenderung der Praeferenz aufgerufen.
    EN: Sets the globally used redaction color (see
        schwaerzungen_anwenden). Called by pdfkrams.einstellungen on
        startup and whenever the preference changes."""
    global _aktuelle_farbe
    _aktuelle_farbe = rgb


def farbe() -> tuple[int, int, int]:
    return _aktuelle_farbe


def schwaerzungen_anwenden(
    bild: Image.Image, schwaerzungen: list[tuple[float, float, float, float]],
    farbe: tuple[int, int, int] | None = None,
) -> Image.Image:
    """
    DE: Zeichnet jedes Schwaerzungs-Rechteck (x0, y0, x1, y1 als Anteile
        0..1 von `bild`) deckend in `farbe` (Standard: die aktuell
        eingestellte globale Schwaerzungsfarbe, siehe farbe_setzen()) in
        eine Kopie von `bild` ein. Leere Liste liefert `bild` unveraendert
        zurueck (dieselbe Referenz, keine unnoetige Kopie).
    EN: Draws every redaction rectangle (x0, y0, x1, y1 as fractions 0..1
        of `bild`) fully opaque in `farbe` (default: the currently
        configured global redaction color, see farbe_setzen()) into a
        copy of `bild`. An empty list returns `bild` unchanged (the same
        reference, no needless copy).
    """
    if not schwaerzungen:
        return bild
    ziel_farbe = farbe if farbe is not None else _aktuelle_farbe
    ergebnis = bild.copy()
    zeichner = ImageDraw.Draw(ergebnis)
    breite, hoehe = ergebnis.size
    for x0, y0, x1, y1 in schwaerzungen:
        kasten = (round(x0 * breite), round(y0 * hoehe), round(x1 * breite), round(y1 * hoehe))
        zeichner.rectangle(kasten, fill=ziel_farbe)
    return ergebnis


def pdf_seite_schwaerzen(
    seite, schwaerzungen: list[tuple[float, float, float, float]],
    farbe: tuple[int, int, int] | None = None,
) -> bool:
    """
    DE: Echte PDF-Schwaerzung einer (bereits fertig gedrehten) PyMuPDF-
        Seite, wie in Acrobat "Schwaerzen anwenden": Text unter den
        Rechtecken wird aus dem Inhaltsstrom GELOESCHT, Bildpixel darunter
        werden ueberschrieben, vollstaendig verdeckte Vektorgrafik wird
        entfernt, Links/Anmerkungen im Bereich verschwinden -- der Rest
        der Seite bleibt verlustfrei Vektor/Text (anders als die
        Rasterung, bei der auch die unbeteiligte Textebene, z. B. eine
        OCR-Schicht, verloren ging). Die Rechtecke sind Anteile 0..1 der
        Seite, WIE SIE ANGEZEIGT WIRD (nach /Rotate) -- daher Umrechnung
        ueber derotation_matrix in das ungedrehte Seitenkoordinatensystem.

        Liefert False, wenn danach noch etwas uebrig ist, das sich nicht
        sicher entfernen liess (Vektorgrafik, die nur TEILWEISE unter
        einem Rechteck liegt, oder Text im Bereich) -- der Aufrufer muss
        die Seite dann zur Sicherheit doch rastern (siehe combine.py).
        Fuer diesen Fall muss er eine unveraenderte Kopie bereithalten.

    EN: True PDF redaction of an (already finally rotated) PyMuPDF page,
        like Acrobat's "Apply redactions": text under the rectangles is
        DELETED from the content stream, image pixels underneath are
        overwritten, fully covered vector graphics are removed,
        links/annotations in the area disappear -- the rest of the page
        stays lossless vector/text (unlike rasterizing, which also lost
        the unrelated text layer, e.g. an OCR layer). Rectangles are
        fractions 0..1 of the page AS DISPLAYED (after /Rotate) -- hence
        conversion via derotation_matrix into the unrotated page
        coordinate system.

        Returns False if something remains afterwards that couldn't be
        removed safely (vector graphics only PARTLY under a rectangle, or
        text in the area) -- the caller must then rasterize the page
        after all to be safe (see combine.py), keeping an unmodified copy
        for that case.
    """
    import pymupdf as fitz

    if not schwaerzungen:
        return True
    r, g, b = farbe if farbe is not None else _aktuelle_farbe
    fuell = (r / 255.0, g / 255.0, b / 255.0)
    breite, hoehe = seite.rect.width, seite.rect.height
    bereiche = []
    for x0, y0, x1, y1 in schwaerzungen:
        angezeigt = fitz.Rect(x0 * breite, y0 * hoehe, x1 * breite, y1 * hoehe)
        bereich = (angezeigt * seite.derotation_matrix).normalize()
        bereiche.append(bereich)
        seite.add_redact_annot(bereich, fill=fuell, cross_out=False)
    verlustbehaftet_vorher = any(
        eintrag[8] in ("DCTDecode", "JPXDecode") for eintrag in seite.get_images(full=True)
    )
    seite.apply_redactions(
        images=fitz.PDF_REDACT_IMAGE_PIXELS,
        graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
        text=fitz.PDF_REDACT_TEXT_REMOVE,
    )
    if verlustbehaftet_vorher:
        _geschwaerzte_bilder_als_jpeg(seite)

    # DE: Nachkontrolle -- kein Text mehr im Bereich, und keine fremde
    #     Vektorgrafik, die in einen Bereich hineinragt (die eigenen
    #     Fuellflaechen, die apply_redactions zeichnet, sind ausgenommen).
    # EN: Post-check -- no text left in the area, and no foreign vector
    #     graphics reaching into an area (the fill shapes drawn by
    #     apply_redactions itself are excluded).
    for bereich in bereiche:
        innen = fitz.Rect(bereich.x0 + 0.5, bereich.y0 + 0.5, bereich.x1 - 0.5, bereich.y1 - 0.5)
        if innen.is_empty:
            continue
        if seite.get_text("text", clip=innen).strip():
            return False
    for zeichnung in seite.get_drawings():
        zr = fitz.Rect(zeichnung["rect"])
        # DE: Waagerechte/senkrechte Linien haben ein entartetes Rechteck
        #     (Hoehe bzw. Breite 0), das nie etwas "schneidet" -- leicht
        #     aufweiten, damit auch sie erkannt werden.
        # EN: Horizontal/vertical lines have a degenerate rectangle (zero
        #     height resp. width) that never "intersects" anything --
        #     widen slightly so they get detected too.
        zr = fitz.Rect(zr.x0 - 0.1, zr.y0 - 0.1, zr.x1 + 0.1, zr.y1 + 0.1)
        if any(_ist_eigene_fuellung(zeichnung, zr, b_) for b_ in bereiche):
            continue
        for bereich in bereiche:
            innen = fitz.Rect(bereich.x0 + 0.5, bereich.y0 + 0.5, bereich.x1 - 0.5, bereich.y1 - 0.5)
            if not innen.is_empty and zr.intersects(innen):
                return False
    return True


def _ist_eigene_fuellung(zeichnung: dict, zr, bereich) -> bool:
    """DE: True, wenn `zeichnung` die von apply_redactions selbst gezeichnete
        Fuellflaeche fuer `bereich` ist (gefuelltes Rechteck, deckungsgleich).
    EN: True if `zeichnung` is the fill shape apply_redactions itself drew
        for `bereich` (filled rectangle, congruent)."""
    if zeichnung.get("fill") is None:
        return False
    return (abs(zr.x0 - bereich.x0) < 1 and abs(zr.y0 - bereich.y0) < 1
            and abs(zr.x1 - bereich.x1) < 1 and abs(zr.y1 - bereich.y1) < 1)


def _geschwaerzte_bilder_als_jpeg(seite) -> None:
    """
    DE: apply_redactions schreibt ein geschwaerztes Bild als unkomprimierte
        Rohpixel zurueck -- bei einer urspruenglich JPEG/JPEG2000-
        komprimierten Scanseite wird die Datei dadurch ein Vielfaches
        groesser (Test: 0,26 MB -> 2,9 MB nach Flate). Solche Bilder werden
        hier wieder als JPEG (Qualitaet 90) abgelegt -- das Original war
        ohnehin schon verlustbehaftet. Bilevel-/Graustufen-Strichbilder
        (JBIG2/CCITT-Herkunft) bleiben unberuehrt (siehe CLAUDE.md Lektion 4).
    EN: apply_redactions writes a redacted image back as uncompressed raw
        pixels -- for a scan page that was originally JPEG/JPEG2000
        compressed, the file grows many times over (test: 0.26 MB ->
        2.9 MB after Flate). Such images are stored as JPEG (quality 90)
        again here -- the original was lossy anyway. Bilevel/grayscale
        line images (JBIG2/CCITT origin) stay untouched (see CLAUDE.md
        lesson 4).
    """
    import io

    import pymupdf as fitz

    dokument = seite.parent
    for eintrag in seite.get_images(full=True):
        xref, filter_name = eintrag[0], eintrag[8]
        if filter_name not in ("", "FlateDecode") or eintrag[4] < 8:
            continue
        try:
            pix = fitz.Pixmap(dokument, xref)
            if pix.alpha or pix.n not in (1, 3):
                continue
            modus = "L" if pix.n == 1 else "RGB"
            bild = Image.frombytes(modus, (pix.width, pix.height), bytes(pix.samples))
            puffer = io.BytesIO()
            bild.save(puffer, format="JPEG", quality=90)
            # DE: Stream direkt am selben Objekt ersetzen statt
            #     replace_image() -- das legte ein zweites, doppeltes
            #     Bildobjekt an (Datei wieder groesser).
            # EN: Replace the stream directly on the same object instead
            #     of replace_image() -- that created a second, duplicate
            #     image object (file bigger again).
            dokument.update_stream(xref, puffer.getvalue(), compress=False)
            dokument.xref_set_key(xref, "Filter", "/DCTDecode")
            dokument.xref_set_key(xref, "DecodeParms", "null")
            dokument.xref_set_key(xref, "BitsPerComponent", "8")
            dokument.xref_set_key(xref, "ColorSpace", "/DeviceGray" if modus == "L" else "/DeviceRGB")
        except Exception:  # noqa: BLE001
            # DE: Nur Groessenoptimierung -- im Fehlerfall Rohbild behalten.
            # EN: Size optimization only -- keep the raw image on failure.
            continue
