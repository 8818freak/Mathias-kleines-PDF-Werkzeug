"""
DE: Erhalt der Barrierefreiheits-Struktur ("Tags") getaggter PDFs beim
    Speichern. `combine.export_pdf` baut die Ausgabe seitenweise mit
    PyMuPDF `insert_pdf` neu auf -- dabei geht der Strukturbaum
    (StructTreeRoot mit ParentTree, RoleMap, ClassMap, MarkInfo) verloren,
    die Datei waere fuer Bildschirmleser nicht mehr ausgezeichnet.

    Dieses Modul uebertraegt den Strukturbaum nach dem Speichern per
    pikepdf in die fertige Datei: nur fuer Seiten, die unveraendert als
    Vektorseite uebernommen wurden (Drehung in 90-Grad-Schritten erlaubt,
    Umsortieren und Loeschen ebenfalls). Elemente, deren Inhalt nur auf
    weggefallenen, gerasterten, geteilten oder geschwaerzten Seiten lag,
    werden entfernt, der ParentTree wird neu aufgebaut. Geschwaerzte Seiten
    verlieren ihre Struktur bewusst: Alternativtexte (/Alt, /ActualText)
    koennten sonst den geschwaerzten Inhalt verraten. Mehrere getaggte
    Quelldateien werden zu einem gemeinsamen Baum zusammengefuehrt.

    Keine Qt-Abhaengigkeit.

EN: Preserving the accessibility structure ("tags") of tagged PDFs on
    saving. `combine.export_pdf` rebuilds the output page by page with
    PyMuPDF `insert_pdf` -- which loses the structure tree (StructTreeRoot
    with ParentTree, RoleMap, ClassMap, MarkInfo); the file would no longer
    be marked up for screen readers.

    This module transfers the structure tree into the finished file via
    pikepdf after saving: only for pages taken over unchanged as vector
    pages (rotation in 90 degree steps allowed, as are reordering and
    deleting). Elements whose content lay only on dropped, rasterized,
    split or redacted pages are removed, the ParentTree is rebuilt.
    Redacted pages deliberately lose their structure: alternative texts
    (/Alt, /ActualText) could otherwise reveal the redacted content.
    Several tagged source files are merged into one common tree.

    No Qt dependency.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pikepdf
from pikepdf import Array, Dictionary, Name

# DE: Hinweistexte fuer den Nutzer (deutsch; die GUI uebersetzt sie per
#     self.tr(hinweis) -- handgepflegt in den .ts-Dateien).
# EN: Notices for the user (German; the GUI translates them via
#     self.tr(hinweis) -- maintained by hand in the .ts files).
HINWEIS_TEILWEISE = (
    "Die Barrierefreiheits-Struktur (Tags) wurde für die unverändert übernommenen "
    "Seiten erhalten. Für gerasterte, geteilte, geschwärzte oder doppelt vorhandene "
    "Seiten wurde sie entfernt – diese Seiten sind für Bildschirmleser nicht mehr "
    "ausgezeichnet."
)
HINWEIS_ENTFERNT = (
    "Die Barrierefreiheits-Struktur (Tags) der Quelldatei wurde entfernt, weil keine "
    "Seite unverändert übernommen wurde (z. B. gerastert, geteilt oder geschwärzt). "
    "Die gespeicherte PDF ist für Bildschirmleser nicht mehr ausgezeichnet."
)
HINWEIS_FEHLER = (
    "Die Barrierefreiheits-Struktur (Tags) der Quelldatei konnte nicht übertragen "
    "werden. Die gespeicherte PDF ist für Bildschirmleser nicht ausgezeichnet."
)

# DE: Schluessel eines Strukturelements, die gesondert behandelt werden
#     (Verweise auf Seiten/Elternelemente/Kinder) und nicht einfach
#     kopiert werden duerfen -- copy_foreign wuerde sonst ganze Quellseiten
#     mit in die Ausgabe ziehen.
# EN: Keys of a structure element that get special treatment (references
#     to pages/parents/children) and must not simply be copied --
#     copy_foreign would otherwise drag whole source pages into the output.
_SONDERSCHLUESSEL = {"/P", "/K", "/Pg", "/Ref", "/Obj", "/Stm", "/StmOwn"}

_NUR_QQ = re.compile(rb"^[\sqQ]*$")


def ist_getaggt(pdf: pikepdf.Pdf) -> bool:
    """DE: Hat die PDF einen Strukturbaum?
    EN: Does the PDF have a structure tree?"""
    wurzel = pdf.Root.get("/StructTreeRoot")
    return isinstance(wurzel, Dictionary) and "/K" in wurzel


def quellen_sichern(seiten) -> dict[Path, bytes]:
    """
    DE: Vor dem Speichern aufrufen: liest die getaggten PDF-Quellen der
        Seitenliste in den Speicher. Noetig, weil "Speichern" haeufig genau
        die Quelldatei ueberschreibt -- danach waere ihr Strukturbaum weg.
        Ungetaggte Quellen kosten nur ein kurzes Oeffnen.
    EN: Call before saving: reads the tagged PDF sources of the page list
        into memory. Needed because "Save" often overwrites exactly the
        source file -- its structure tree would be gone afterwards.
        Untagged sources only cost a quick open.
    """
    gesichert: dict[Path, bytes] = {}
    geprueft: set[Path] = set()
    for wp in seiten:
        pfad = wp.source.path
        if wp.source.kind != "pdf" or pfad in geprueft:
            continue
        geprueft.add(pfad)
        try:
            with pikepdf.open(pfad) as pdf:
                getaggt = ist_getaggt(pdf)
            if getaggt:
                gesichert[pfad] = Path(pfad).read_bytes()
        except Exception:  # noqa: BLE001
            # DE: Nicht lesbar -- dann eben ohne Struktur.
            # EN: Not readable -- then simply without structure.
            continue
    return gesichert


def als_artefakt_markieren(doc, seite, vorher: list[int]) -> None:
    """
    DE: Inhaltsstroeme, die seit `vorher` (Liste der Stream-xrefs aus
        `seite.get_contents()`) neu auf die PyMuPDF-Seite gekommen sind
        (z. B. Seitenzahl-Aufdrucke), als /Artifact einklammern. So liest
        ein Bildschirmleser einen nachtraeglichen Aufdruck in einer
        getaggten PDF nicht mitten im Text vor. Reine q/Q-Klammern von
        PyMuPDF bleiben unangetastet.
    EN: Wrap content streams newly added to the PyMuPDF page since
        `vorher` (list of stream xrefs from `seite.get_contents()`) (e.g.
        page number imprints) as /Artifact. That way a screen reader does
        not read a later imprint in the middle of the text of a tagged
        PDF. Plain q/Q wrappers from PyMuPDF are left untouched.
    """
    alt = set(vorher)
    for xref in seite.get_contents():
        if xref in alt:
            continue
        daten = doc.xref_stream(xref) or b""
        if _NUR_QQ.match(daten):
            continue
        doc.update_stream(xref, b"/Artifact BMC\n" + daten + b"\nEMC\n")


def _rechteck(annot) -> tuple | None:
    try:
        return tuple(float(v) for v in annot.Rect)
    except Exception:  # noqa: BLE001
        return None


def _annot_zuordnen(quell_seite, ziel_seite) -> dict[tuple[int, int], Dictionary]:
    """
    DE: Ordnet Anmerkungen der Quellseite denen der Ausgabeseite zu
        (gleicher Typ, Rechteck bis auf 1 pt gleich) -- insert_pdf legt
        Links neu an, die Objekte selbst sind also andere.
    EN: Maps annotations of the source page to those of the output page
        (same subtype, rectangle equal within 1 pt) -- insert_pdf creates
        links anew, so the objects themselves differ.
    """
    ergebnis: dict[tuple[int, int], Dictionary] = {}
    ziel_annots = [a for a in ziel_seite.obj.get("/Annots", Array()) if isinstance(a, Dictionary)]
    benutzt: set[int] = set()
    for qa in quell_seite.obj.get("/Annots", Array()):
        if not isinstance(qa, Dictionary) or not qa.is_indirect:
            continue
        qr = _rechteck(qa)
        if qr is None:
            continue
        for nr, za in enumerate(ziel_annots):
            if nr in benutzt or za.get("/Subtype") != qa.get("/Subtype"):
                continue
            zr = _rechteck(za)
            if zr is not None and all(abs(a - b) <= 1.0 for a, b in zip(qr, zr)):
                benutzt.add(nr)
                ergebnis[qa.objgen] = za
                break
    return ergebnis


class _Uebertragung:
    """DE: Baut den Strukturbaum einer oder mehrerer Quellen in der Ausgabe neu auf.
    EN: Rebuilds the structure tree of one or more sources in the output."""

    def __init__(self, ausgabe: pikepdf.Pdf, lebenszeichen=None) -> None:
        self.aus = ausgabe
        self.lebenszeichen = lebenszeichen
        self.zaehler = 0
        # DE: Ausgabeseite -> {MCID: Element}; Anmerkung -> Element.
        # EN: Output page -> {MCID: element}; annotation -> element.
        self.mcids: dict[int, dict[int, Dictionary]] = {}
        self.annots: list[tuple[Dictionary, Dictionary]] = []
        self.ids: dict[str, Dictionary] = {}
        self.wurzel_kinder: list[Dictionary] = []
        self.rolemap = Dictionary()
        self.classmap = Dictionary()
        self.namespaces = Array()

    def _fremd(self, wert):
        """DE: Wert aus der Quelle in die Ausgabe kopieren (ohne Seitenverweise).
        EN: Copy a value from the source into the output (without page references)."""
        if isinstance(wert, (Dictionary, Array)) and wert.is_indirect:
            return self.aus.copy_foreign(wert)
        if isinstance(wert, Dictionary):
            return Dictionary({k: self._fremd(v) for k, v in wert.items()})
        if isinstance(wert, Array):
            return Array([self._fremd(v) for v in wert])
        if isinstance(wert, pikepdf.Stream):
            return self.aus.copy_foreign(wert)
        # DE: Auch direkte Namen/Zeichenketten gehoeren pikepdf-intern zur
        #     Quelle -- neu anlegen.
        # EN: Even direct names/strings belong to the source inside
        #     pikepdf -- create them anew.
        if isinstance(wert, Name):
            return Name(str(wert))
        if isinstance(wert, pikepdf.String):
            return pikepdf.String(bytes(wert))
        return wert

    def quelle(self, quelle: pikepdf.Pdf, seiten_abbildung: dict[int, int]) -> None:
        """
        DE: `seiten_abbildung`: Quellseitenindex -> Ausgabeseitenindex
            (nur unveraendert uebernommene Seiten, jede hoechstens einmal).
        EN: `seiten_abbildung`: source page index -> output page index
            (only pages taken over unchanged, each at most once).
        """
        self.q_seiten = {s.obj.objgen: i for i, s in enumerate(quelle.pages)}
        self.abbildung = seiten_abbildung
        self.annot_abb: dict[tuple[int, int], tuple[Dictionary, int]] = {}
        for qi, ai in seiten_abbildung.items():
            for objgen, za in _annot_zuordnen(quelle.pages[qi], self.aus.pages[ai]).items():
                self.annot_abb[objgen] = (za, ai)
        self.besucht: set[tuple[int, int]] = set()

        wurzel = quelle.Root.StructTreeRoot
        kinder = wurzel.get("/K")
        kinder = list(kinder) if isinstance(kinder, Array) else [kinder]
        for kind in kinder:
            if isinstance(kind, Dictionary):
                neu, _ = self._element(kind)
                if neu is not None:
                    self.wurzel_kinder.append(neu)
        for schluessel, ziel in (("/RoleMap", self.rolemap), ("/ClassMap", self.classmap)):
            vorhanden = wurzel.get(schluessel)
            if isinstance(vorhanden, Dictionary):
                for k, v in vorhanden.items():
                    if k not in ziel:
                        ziel[k] = self._fremd(v)
        ns = wurzel.get("/Namespaces")
        if isinstance(ns, Array):
            for eintrag in ns:
                self.namespaces.append(self._fremd(eintrag))
        sprache = quelle.Root.get("/Lang")
        if sprache is not None and "/Lang" not in self.aus.Root:
            self.aus.Root.Lang = self._fremd(sprache)

    def _ausgabeseite(self, pg) -> int | None:
        if not isinstance(pg, Dictionary):
            return None
        qi = self.q_seiten.get(pg.objgen)
        return None if qi is None else self.abbildung.get(qi)

    def _element(self, elem: Dictionary):
        """
        DE: Strukturelement rekursiv uebertragen. Liefert (neues Element
            oder None, hatte_inhalt). Ein Element, das Inhalt hatte, von
            dem nichts mehr uebrig ist, entfaellt; inhaltslose Elemente
            (z. B. leere Tabellenzellen) bleiben erhalten.
        EN: Transfer a structure element recursively. Returns (new element
            or None, had_content). An element that had content of which
            nothing is left is dropped; elements without content (e.g.
            empty table cells) are kept.
        """
        self.zaehler += 1
        if self.lebenszeichen is not None and self.zaehler % 500 == 0:
            # DE: Grosse Baeume (zehntausende Elemente) brauchen Sekunden --
            #     die GUI soll dabei nicht als "abgestuerzt" erscheinen.
            #     Ein Abbruchwunsch wird hier bewusst ignoriert.
            # EN: Large trees (tens of thousands of elements) take seconds
            #     -- the GUI should not appear "crashed" meanwhile. A cancel
            #     request is deliberately ignored here.
            try:
                self.lebenszeichen()
            except Exception:  # noqa: BLE001
                self.lebenszeichen = None
        if elem.is_indirect:
            if elem.objgen in self.besucht:
                return None, False
            self.besucht.add(elem.objgen)
        neu = self.aus.make_indirect(Dictionary())
        for k, v in elem.items():
            if k not in _SONDERSCHLUESSEL:
                neu[k] = self._fremd(v)
        eigene_seite = self._ausgabeseite(elem.get("/Pg"))
        if eigene_seite is not None:
            neu.Pg = self.aus.pages[eigene_seite].obj

        kinder = elem.get("/K")
        if kinder is None:
            liste = []
        elif isinstance(kinder, Array):
            liste = list(kinder)
        else:
            liste = [kinder]
        hatte_inhalt = False
        neue_kinder = []
        for kind in liste:
            if isinstance(kind, int) and not isinstance(kind, bool):
                hatte_inhalt = True
                if eigene_seite is not None:
                    mcid = int(kind)
                    self.mcids.setdefault(eigene_seite, {})[mcid] = neu
                    neue_kinder.append(mcid)
            elif isinstance(kind, Dictionary):
                typ = kind.get("/Type")
                if typ == Name.MCR:
                    hatte_inhalt = True
                    if "/Stm" in kind:
                        # DE: Inhalt in einem Formular-XObject -- nicht unterstuetzt.
                        # EN: Content inside a form XObject -- not supported.
                        continue
                    seite = self._ausgabeseite(kind.get("/Pg")) if "/Pg" in kind else eigene_seite
                    if seite is None or "/MCID" not in kind:
                        continue
                    mcid = int(kind.MCID)
                    self.mcids.setdefault(seite, {})[mcid] = neu
                    if seite == eigene_seite:
                        neue_kinder.append(mcid)
                    else:
                        neue_kinder.append(Dictionary(Type=Name.MCR, MCID=mcid,
                                                      Pg=self.aus.pages[seite].obj))
                elif typ == Name.OBJR:
                    hatte_inhalt = True
                    obj = kind.get("/Obj")
                    treffer = self.annot_abb.get(obj.objgen) if isinstance(obj, Dictionary) else None
                    if treffer is None:
                        continue
                    za, seite = treffer
                    self.annots.append((za, neu))
                    neue_kinder.append(Dictionary(Type=Name.OBJR, Obj=za,
                                                  Pg=self.aus.pages[seite].obj))
                else:
                    kind_neu, kind_inhalt = self._element(kind)
                    hatte_inhalt = hatte_inhalt or kind_inhalt
                    if kind_neu is not None:
                        kind_neu.P = neu
                        neue_kinder.append(kind_neu)
        if hatte_inhalt and not neue_kinder:
            return None, True
        if neue_kinder:
            neu.K = neue_kinder[0] if len(neue_kinder) == 1 else Array(neue_kinder)
        if "/Pg" in neu and not any(isinstance(k, int) for k in neue_kinder):
            # DE: /Pg nur behalten, wenn noch MCIDs darauf verweisen.
            # EN: Only keep /Pg while MCIDs still refer to it.
            del neu["/Pg"]
        kennung = neu.get("/ID")
        if isinstance(kennung, pikepdf.String):
            self.ids.setdefault(bytes(kennung), neu)
        return neu, hatte_inhalt

    def abschliessen(self) -> bool:
        """
        DE: StructTreeRoot, ParentTree und MarkInfo in der Ausgabe setzen.
            Liefert False, wenn nichts uebrig blieb.
        EN: Set StructTreeRoot, ParentTree and MarkInfo in the output.
            Returns False if nothing was left.
        """
        if not self.wurzel_kinder:
            return False
        wurzel = self.aus.make_indirect(Dictionary(Type=Name.StructTreeRoot))
        for kind in self.wurzel_kinder:
            kind.P = wurzel
        wurzel.K = self.wurzel_kinder[0] if len(self.wurzel_kinder) == 1 else Array(self.wurzel_kinder)

        nums = Array()
        schluessel = 0
        for seitennr in sorted(self.mcids):
            zuordnung = self.mcids[seitennr]
            eintraege = Array([zuordnung.get(m) for m in range(max(zuordnung) + 1)])
            seite = self.aus.pages[seitennr].obj
            seite.StructParents = schluessel
            nums.append(schluessel)
            nums.append(self.aus.make_indirect(eintraege))
            schluessel += 1
        for annot, elem in self.annots:
            annot.StructParent = schluessel
            nums.append(schluessel)
            nums.append(elem)
            schluessel += 1
            seite = annot.get("/P")
            if isinstance(seite, Dictionary) and "/Tabs" not in seite:
                seite.Tabs = Name.S
        wurzel.ParentTree = self.aus.make_indirect(Dictionary(Nums=nums))
        wurzel.ParentTreeNextKey = schluessel
        if len(self.rolemap):
            wurzel.RoleMap = self.rolemap
        if len(self.classmap):
            wurzel.ClassMap = self.classmap
        if len(self.namespaces):
            wurzel.Namespaces = self.namespaces
        if self.ids:
            namen = Array()
            for kennung in sorted(self.ids):
                namen.append(pikepdf.String(kennung))
                namen.append(self.ids[kennung])
            wurzel.IDTree = self.aus.make_indirect(Dictionary(Names=namen))
        self.aus.Root.StructTreeRoot = wurzel
        self.aus.Root.MarkInfo = Dictionary(Marked=True)
        return True


def _alte_verweise_entfernen(pdf: pikepdf.Pdf) -> None:
    """DE: Von insert_pdf mitkopierte, jetzt ungueltige Strukturverweise loeschen.
    EN: Delete structure references copied by insert_pdf that are now invalid."""
    for seite in pdf.pages:
        if "/StructParents" in seite.obj:
            del seite.obj["/StructParents"]
        for annot in seite.obj.get("/Annots", Array()):
            if isinstance(annot, Dictionary) and "/StructParent" in annot:
                del annot["/StructParent"]
    for schluessel in ("/StructTreeRoot", "/MarkInfo"):
        if schluessel in pdf.Root:
            del pdf.Root[schluessel]


def struktur_uebertragen(ziel: Path, seiten, zuordnung: dict[tuple[Path, int], int],
                         quellen: dict[Path, bytes], lebenszeichen=None) -> str:
    """
    DE: Nach dem Speichern aufrufen. `seiten` = exportierte WorkingPages,
        `zuordnung` = (Quelldatei, Quellseite) -> Ausgabeseite der
        unveraendert uebernommenen Vektorseiten (aus export_pdf, Duplikate
        dort schon ausgeschlossen), `quellen` = Ergebnis von
        quellen_sichern(). Schreibt den Strukturbaum in `ziel` und liefert
        einen Hinweistext fuer den Nutzer oder "" (nichts verloren bzw.
        keine getaggte Quelle).
    EN: Call after saving. `seiten` = exported WorkingPages, `zuordnung` =
        (source file, source page) -> output page of the vector pages taken
        over unchanged (from export_pdf, duplicates already excluded
        there), `quellen` = result of quellen_sichern(). Writes the
        structure tree into `ziel` and returns a notice for the user or ""
        (nothing lost or no tagged source).

    DE: `lebenszeichen` (optional, ohne Argumente) wird waehrend langer
        Uebertragungen regelmaessig aufgerufen (z. B. processEvents).
    EN: `lebenszeichen` (optional, no arguments) is called regularly
        during long transfers (e.g. processEvents).
    """
    if not quellen:
        return ""
    verwendet = sum(1 for wp in seiten if wp.source.kind == "pdf" and wp.source.path in quellen)
    behalten = {pfad: {qi: ai for (p, qi), ai in zuordnung.items() if p == pfad} for pfad in quellen}
    anzahl_behalten = sum(len(v) for v in behalten.values())
    try:
        with pikepdf.open(ziel, allow_overwriting_input=True) as aus:
            _alte_verweise_entfernen(aus)
            uebertragung = _Uebertragung(aus, lebenszeichen)
            # DE: Quellen in der Reihenfolge ihres ersten Auftretens in der Ausgabe.
            # EN: Sources in the order of their first appearance in the output.
            for pfad in sorted((p for p in behalten if behalten[p]), key=lambda p: min(behalten[p].values())):
                with pikepdf.open(io.BytesIO(quellen[pfad])) as quelle:
                    uebertragung.quelle(quelle, behalten[pfad])
            erhalten = uebertragung.abschliessen()
            aus.save(ziel)
    except Exception:  # noqa: BLE001
        return HINWEIS_FEHLER
    if not erhalten or anzahl_behalten == 0:
        return HINWEIS_ENTFERNT
    if verwendet > anzahl_behalten:
        return HINWEIS_TEILWEISE
    return ""
