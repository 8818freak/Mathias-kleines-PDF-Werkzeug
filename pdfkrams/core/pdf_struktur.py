"""
DE: Liest dokumentweite Strukturinformationen einer Quell-PDF, die beim
    Neuaufbau (Speichern) sonst verloren gingen: Lesezeichen (Gliederung)
    und Seitenbeschriftungen (Page Labels). Beim Laden einer PDF in die
    Seitenliste werden sie den einzelnen Seiten (WorkingPage) zugeordnet
    -- so ueberleben sie Speichern, Umsortieren und Loeschen einzelner
    Seiten. Frueher verlor "Speichern" einer geoeffneten PDF alle
    vorhandenen Lesezeichen und Seitenbeschriftungen.

EN: Reads document-wide structure information of a source PDF that would
    otherwise be lost on rebuild (saving): bookmarks (outline) and page
    labels. When a PDF is loaded into the page list they get attached to
    the individual pages (WorkingPage) -- so they survive saving,
    reordering and deleting single pages. "Save" on an opened PDF used to
    lose all existing bookmarks and page labels.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pymupdf as fitz


@lru_cache(maxsize=64)
def _struktur(pfad: str, _mtime: float, _groesse: int) -> tuple[dict, dict]:
    lesezeichen: dict[int, list[tuple[int, str]]] = {}
    beschriftungen: dict[int, dict] = {}
    try:
        with fitz.open(pfad) as doc:
            if doc.needs_pass:
                return {}, {}
            for ebene, titel, seite in doc.get_toc(simple=True):
                if seite >= 1:
                    lesezeichen.setdefault(seite - 1, []).append((int(ebene), str(titel)))
            for regel in doc.get_page_labels() or []:
                beschriftungen[int(regel.get("startpage", 0))] = regel
    except Exception:  # noqa: BLE001
        # DE: Defekte PDF -- dann eben ohne Struktur laden.
        # EN: Damaged PDF -- then just load without structure.
        return {}, {}
    return lesezeichen, beschriftungen


def pdf_struktur(pfad: Path) -> tuple[dict[int, list[tuple[int, str]]], dict[int, dict]]:
    """
    DE: Liefert ({seitenindex: [(ebene, titel), ...]}, {seitenindex:
        page-label-regel}) fuer eine PDF. Gecacht nach Pfad +
        Aenderungszeit + Groesse (eine ueberschriebene Datei wird neu
        gelesen).
    EN: Returns ({page_index: [(level, title), ...]}, {page_index:
        page_label_rule}) for a PDF. Cached by path + modification time +
        size (an overwritten file gets re-read).
    """
    try:
        st = pfad.stat()
    except OSError:
        return {}, {}
    return _struktur(str(pfad), st.st_mtime, st.st_size)


def struktur_uebernehmen(wp) -> None:
    """
    DE: Lesezeichen und Seitenbeschriftung der Quellseite auf eine frisch
        erzeugte WorkingPage uebertragen: das erste Lesezeichen der Seite
        wird zum (im Lesezeichen-Werkzeug bearbeitbaren) Haupteintrag,
        weitere landen in `weitere_lesezeichen`.
    EN: Transfer the source page's bookmarks and page label onto a freshly
        created WorkingPage: the page's first bookmark becomes the main
        entry (editable in the bookmarks tool), further ones go to
        `weitere_lesezeichen`.
    """
    if wp.source.kind != "pdf":
        return
    lesezeichen, beschriftungen = pdf_struktur(wp.source.path)
    eintraege = lesezeichen.get(wp.source.index, [])
    if eintraege:
        ebene, titel = eintraege[0]
        if ebene <= 2:
            wp.lesezeichen_titel = titel
            wp.lesezeichen_ebene = max(1, ebene)
            wp.weitere_lesezeichen = list(eintraege[1:])
        else:
            # DE: Das Werkzeug kennt nur Ebene 1/2 -- tiefere Eintraege
            #     unveraendert als "weitere" mitfuehren.
            # EN: The tool only knows levels 1/2 -- carry deeper entries
            #     along unchanged as "further" ones.
            wp.weitere_lesezeichen = list(eintraege)
    regel = beschriftungen.get(wp.source.index)
    if regel is not None:
        wp.beschriftung_stil = regel.get("style", "") or ""
        wp.beschriftung_praefix = regel.get("prefix", "") or ""
        wp.beschriftung_start = int(regel.get("firstpagenum", 1) or 1)
