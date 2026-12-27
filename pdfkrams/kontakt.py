"""
DE: Kontaktadresse fuer Fehlerberichte -- wird erst zur Laufzeit aus Teilen
    zusammengesetzt, damit sie im Quellcode/Repository (GitHub) nirgends als
    zusammenhaengender Text oder mailto-Link steht und Adresssammler-Bots sie
    nicht finden. Im Programm (Ueber-Fenster, Hilfe) ist sie ganz normal
    sichtbar und klickbar.
EN: Contact address for bug reports -- assembled from parts only at run
    time, so it never appears as contiguous text or a mailto link in the
    source code/repository (GitHub) and address-harvesting bots can't find
    it. Inside the program (About window, help) it is visible and clickable
    as usual.
"""
from __future__ import annotations

import html as _html

# DE: Teile in vertauschter Reihenfolge, Trennzeichen per chr().
# EN: Parts in shuffled order, separators via chr().
_TEILE = {"d": "de", "b": "mann", "c": "anleitungen", "a": "telefon"}

# DE: Platzhalter in der Hilfe-HTML (pdfkrams/hilfe/*/anleitung.html); das
#     Hilfefenster ersetzt ihn beim Laden durch einen mailto-Link, der
#     Anleitungs-Erzeuger je nach Fassung durch Umrisse (PDF) bzw. einen
#     Verweis auf die PDF-Anleitung (Webseite).
# EN: Placeholder in the help HTML; the help window replaces it on loading
#     with a mailto link, the manual generator with outlines (PDF) resp. a
#     reference to the PDF manual (website).
PLATZHALTER = "[[KONTAKT_MAIL]]"


def mailadresse() -> str:
    """DE: Die Kontaktadresse als Text. EN: The contact address as text."""
    t = _TEILE
    return t["a"] + t["b"] + chr(64) + t["a"] + t["c"] + chr(46) + t["d"]


def verschleiert() -> str:
    """DE: Schreibweise fuer Dokumente (PDF/HTML/MD, seit 2.1): nie die echte Adresse und
        nie mailto, sondern "… (at) … (Punkt) de" -- in allen Sprachen gleich.
    EN: spelling for documents (PDF/HTML/MD, since 2.1): never the real address and never
        mailto, but "… (at) … (Punkt) de" -- the same in every language."""
    t = _TEILE
    return f"{t['a']}{t['b']} (at) {t['a']}{t['c']} (Punkt) {t['d']}"


def mailto_link() -> str:
    """DE: HTML-Link (mailto) mit der Adresse. EN: HTML mailto link."""
    adresse = _html.escape(mailadresse())
    return f'<a href="mailto:{adresse}">{adresse}</a>'


def html_einsetzen(text: str) -> str:
    """DE: Platzhalter in einem HTML-Text durch den mailto-Link ersetzen.
    EN: Replace the placeholder in an HTML text with the mailto link."""
    return text.replace(PLATZHALTER, mailto_link())
