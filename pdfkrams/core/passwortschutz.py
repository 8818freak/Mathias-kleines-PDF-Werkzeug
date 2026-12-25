"""
DE: Passwortschutz zu PDF-Dateien HINZUFUEGEN -- das Gegenstueck zu
    core/reparatur.py's passwort_entfernen(). Ein Verfahren (RC4/AES,
    Schluessellaenge) plus Oeffnen-Passwort (User) und Rechte-Passwort
    (Owner) sowie einzeln schaltbare Berechtigungen (Drucken/Kopieren/
    Bearbeiten). Owner-Passwort ist die Instanz, die trotz gesetzter
    Einschraenkungen alles darf; bleibt es leer, wird das User-Passwort
    auch als Owner-Passwort verwendet (sonst waere die Datei ohne
    eigenes Rechte-Passwort unterwegs, was die meisten Betrachter als
    inkonsistent behandeln).

    Zusaetzlich zwei Stapel-Varianten: einen ganzen Ordner (samt
    Unterordnern) mit demselben Passwort versehen, oder eine Liste aus
    (Datei, individuelles Passwort)-Paaren abarbeiten. Beide arbeiten
    IN-PLACE (ueberschreiben die Originaldatei) -- das ist bewusst so,
    weil das der einzige Weg ist, "diese Dateien sind ab jetzt
    geschuetzt" zu erreichen, ohne Duplikate anzulegen; die GUI warnt
    davor, bevor ein Stapel gestartet wird.

EN: ADD password protection to PDF files -- the counterpart to
    core/reparatur.py's passwort_entfernen(). A method (RC4/AES, key
    length) plus an open password (user) and a permissions password
    (owner), and individually toggleable permissions (print/copy/edit).
    The owner password is the one that can do everything despite the
    restrictions; if left empty, the user password is also used as the
    owner password (otherwise the file would ship without its own
    permissions password, which most viewers treat as inconsistent).

    Plus two batch variants: protect an entire folder (including
    subfolders) with the same password, or work through a list of
    (file, individual password) pairs. Both operate IN-PLACE (overwrite
    the original file) -- deliberately so, since that's the only way to
    achieve "these files are now protected" without creating duplicates;
    the GUI warns about this before a batch run starts.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pikepdf

# DE: Anzeigename -> (Revision, AES statt RC4). R=2/3 sind reines RC4
#     (40- bzw. 128-Bit), R=4 erlaubt AES-128, R=6 ist immer AES-256.
#     Reihenfolge = Reihenfolge im Auswahlfeld der GUI.
# EN: Display name -> (revision, AES instead of RC4). R=2/3 are plain
#     RC4 (40- resp. 128-bit), R=4 allows AES-128, R=6 is always
#     AES-256. Order = order in the GUI's dropdown.
VERFAHREN: dict[str, tuple[int, bool]] = {
    "rc4_40": (2, False),
    "rc4_128": (3, False),
    "aes_128": (4, True),
    "aes_256": (6, True),
}
STANDARD_VERFAHREN = "aes_256"

# DE: Einzelne Rechte (pikepdf.Permissions-Feldname -> deutscher Anzeige-
#     name, gleiche Texte wie im Reiter "Sicherheit" der Dokument-
#     eigenschaften). Bei RC4 40-Bit (R=2) kennt das PDF nur vier Bits:
#     Drucken, Aendern, Kopieren (inkl. Barrierefreiheit) und
#     Kommentieren (inkl. Formulare) -- dort fallen Rechte zusammen.
# EN: Individual permissions (pikepdf.Permissions field name -> German
#     display name, same texts as in the document properties' "Security"
#     tab). With RC4 40-bit (R=2) the PDF only knows four bits: print,
#     modify, copy (incl. accessibility) and annotate (incl. forms) --
#     permissions merge there.
RECHTE: tuple[tuple[str, str], ...] = (
    ("print_lowres", "Drucken"),
    ("print_highres", "Drucken in hoher Qualität"),
    ("modify_other", "Dokument ändern"),
    ("modify_assembly", "Seiten einfügen/löschen/drehen"),
    ("extract", "Inhalt kopieren"),
    ("accessibility", "Inhalt für Barrierefreiheit"),
    ("modify_annotation", "Kommentieren"),
    ("modify_form", "Formularfelder ausfüllen"),
)


def alle_rechte(erlaubt: bool = True) -> dict[str, bool]:
    """DE: dict aller Rechte mit demselben Wert.
    EN: dict of all permissions with the same value."""
    return {schluessel: erlaubt for schluessel, _anzeige in RECHTE}


@dataclass(frozen=True)
class Schutzeinstellungen:
    """DE: Alle Einstellungen fuer eine Verschluesselung ausser dem/den
        eigentlichen Oeffnen-Passwort/-Passwoertern (das kommt je nach
        Aktion aus einem einzelnen Feld, einem Ordner-weiten Feld oder
        einer Liste).
    EN: All settings for an encryption run except the actual open
        password/passwords (that comes from a single field, a folder-wide
        field, or a list, depending on the action)."""

    verfahren: str = STANDARD_VERFAHREN
    owner_passwort: str = ""
    drucken_erlauben: bool = True
    kopieren_erlauben: bool = True
    bearbeiten_erlauben: bool = True
    # DE: Optional einzelne Rechte (Schluessel siehe RECHTE). Gesetzt
    #     ersetzt es die drei groben Schalter oben (Dokumenteigenschaften,
    #     Reiter "Sicherheit"); None = die groben Schalter gelten.
    # EN: Optional individual permissions (keys see RECHTE). If set, it
    #     replaces the three coarse switches above (document properties,
    #     "Security" tab); None = the coarse switches apply.
    rechte: dict[str, bool] | None = field(default=None, hash=False)


def _erlaubnis(e: Schutzeinstellungen) -> pikepdf.Permissions:
    if e.rechte is not None:
        werte = {schluessel: bool(e.rechte.get(schluessel, True)) for schluessel, _anzeige in RECHTE}
        # DE: Hochwertiges Drucken ohne Drucken ergibt keinen Sinn.
        # EN: High-quality printing without printing makes no sense.
        werte["print_highres"] = werte["print_highres"] and werte["print_lowres"]
        return pikepdf.Permissions(**werte)
    return pikepdf.Permissions(
        accessibility=True,
        extract=e.kopieren_erlauben,
        modify_annotation=e.bearbeiten_erlauben,
        modify_assembly=e.bearbeiten_erlauben,
        modify_form=e.bearbeiten_erlauben,
        modify_other=e.bearbeiten_erlauben,
        print_lowres=e.drucken_erlauben,
        print_highres=e.drucken_erlauben,
    )


def _verschluesselung(user_passwort: str, e: Schutzeinstellungen) -> pikepdf.Encryption:
    revision, aes = VERFAHREN[e.verfahren]
    erlaubt = _erlaubnis(e)
    # DE: metadata=True (pikepdf-Vorgabe) ist erst ab Revision 4 erlaubt --
    #     sonst schlugen RC4 40/128 Bit IMMER mit "Cannot encrypt metadata
    #     when R < 4" fehl.
    # EN: metadata=True (pikepdf default) is only allowed from revision 4
    #     on -- otherwise RC4 40/128-bit ALWAYS failed with "Cannot
    #     encrypt metadata when R < 4".
    return pikepdf.Encryption(
        owner=besitzer_passwort(user_passwort, e),
        user=user_passwort,
        R=revision, allow=erlaubt, aes=aes, metadata=revision >= 4,
    )


def hat_einschraenkungen(e: Schutzeinstellungen) -> bool:
    if e.rechte is not None:
        return not all(e.rechte.get(schluessel, True) for schluessel, _anzeige in RECHTE)
    return not (e.drucken_erlauben and e.kopieren_erlauben and e.bearbeiten_erlauben)


def besitzer_passwort(user_passwort: str, e: Schutzeinstellungen) -> str:
    """DE: Rechte-(Besitzer-)Passwort. Frueher bei leerem Feld = Oeffnungs-
        passwort -- dann ist jeder, der oeffnen darf, automatisch Besitzer
        und die Einschraenkungen (z. B. "Drucken verbieten") wirken NICHT.
        Deshalb muss die GUI bei Einschraenkungen ein eigenes (notfalls
        zufaelliges) Passwort setzen, siehe zufalls_passwort(); hier nur
        noch der Rueckfall ohne Einschraenkungen.
    EN: Permissions (owner) password. Previously, an empty field meant =
        open password -- then anyone allowed to open is automatically
        owner and the restrictions (e.g. "no printing") do NOT apply.
        Hence the GUI must set a separate (if need be random) password
        when restrictions are set, see zufalls_passwort(); only the
        fallback without restrictions remains here."""
    if e.owner_passwort:
        return e.owner_passwort
    if hat_einschraenkungen(e):
        return zufalls_passwort()
    return user_passwort


def zufalls_passwort() -> str:
    """DE: Zufaelliges, sicheres Rechte-Passwort.
    EN: Random, secure permissions password."""
    import secrets
    return secrets.token_urlsafe(15)


def passwort_hinzufuegen(quelle: Path, ziel: Path, user_passwort: str, e: Schutzeinstellungen) -> None:
    """DE: Oeffnet `quelle` (unverschluesselt oder mit bereits bekanntem
        Passwort) und speichert sie mit neuem Passwortschutz als `ziel`.
    EN: Opens `quelle` (unencrypted, or already known password) and saves
        it with new password protection as `ziel`."""
    with pikepdf.open(quelle, allow_overwriting_input=(quelle == ziel)) as pdf:
        pdf.save(ziel, encryption=_verschluesselung(user_passwort, e))


def verfahren_aus_revision(revision: int, aes: bool) -> str:
    """DE: Interner Verfahrensschluessel (siehe VERFAHREN) passend zu einer
        vorhandenen Verschluesselung -- R=4 mit RC4 gibt es hier nicht als
        eigenes Verfahren, dafuer naechstliegend RC4 128-Bit.
    EN: Internal method key (see VERFAHREN) matching an existing
        encryption -- R=4 with RC4 has no own method here, closest is RC4
        128-bit."""
    if revision <= 2:
        return "rc4_40"
    if revision == 3:
        return "rc4_128"
    if revision == 4:
        return "aes_128" if aes else "rc4_128"
    return "aes_256"


@dataclass
class SicherheitsEinstellung:
    """
    DE: Gewuenschte Sicherheit beim Speichern des Dokuments (Reiter
        "Sicherheit" der Dokumenteigenschaften). `verschluesseln=False` =
        ohne Schutz speichern. `aus_datei=True` heisst: Verfahren und
        Rechte wurden beim Oeffnen aus der (nur mit Rechte-Passwort
        geschuetzten) Datei uebernommen, deren Passwort aber unbekannt
        ist -- die GUI fragt dann beim Speichern, ob der Schutz (mit neuem
        Rechte-Passwort) bleiben soll. `rechte_passwort` leer + Einschraen-
        kungen = beim Speichern zufaellig (wird dann hier eingetragen,
        damit weiteres Speichern dasselbe nimmt, und ins Passwort-Log
        geschrieben). `eingabe_fehler` setzt die GUI (z. B. Wiederholung
        stimmt nicht) -- dann wird nicht gespeichert.
    EN: Desired security when saving the document ("Security" tab of the
        document properties). `verschluesseln=False` = save without
        protection. `aus_datei=True` means: method and permissions were
        taken over on opening from the file (protected only by a
        permissions password), whose password is unknown though -- the
        GUI then asks on saving whether to keep the protection (with a
        new permissions password). Empty `rechte_passwort` + restrictions
        = random on saving (then stored here, so further saves use the
        same, and written to the password log). `eingabe_fehler` is set by
        the GUI (e.g. repetition doesn't match) -- then nothing is saved.
    """

    verschluesseln: bool = False
    verfahren: str = STANDARD_VERFAHREN
    nutzer_passwort: str = ""
    rechte_passwort: str = ""
    rechte: dict[str, bool] = field(default_factory=alle_rechte)
    aus_datei: bool = False
    eingabe_fehler: str = ""

    def schutzeinstellungen(self) -> Schutzeinstellungen:
        return Schutzeinstellungen(verfahren=self.verfahren, owner_passwort=self.rechte_passwort,
                                   rechte=dict(self.rechte))

    def eingeschraenkt(self) -> bool:
        return hat_einschraenkungen(self.schutzeinstellungen())

    def wirkungslos(self) -> bool:
        """DE: Verschluesselung ohne Oeffnungspasswort und ohne jede
            Einschraenkung -- jeder darf alles, der Schutz waere sinnlos.
        EN: Encryption without open password and without any restriction
            -- everyone may do everything, protection would be pointless."""
        return self.verschluesseln and not self.nutzer_passwort and not self.eingeschraenkt()

    def rechte_passwort_festlegen(self) -> bool:
        """DE: Vor dem Verschluesseln: bei Einschraenkungen ohne eigenes
            Rechte-Passwort ein zufaelliges eintragen. True = neu erzeugt.
        EN: Before encrypting: with restrictions but no own permissions
            password, enter a random one. True = newly generated."""
        if self.verschluesseln and not self.rechte_passwort and self.eingeschraenkt():
            self.rechte_passwort = zufalls_passwort()
            return True
        return False


def sicherheit_aus_pdf(pdf: pikepdf.Pdf) -> SicherheitsEinstellung | None:
    """DE: Verfahren + Rechte einer geoeffneten, verschluesselten PDF als
        SicherheitsEinstellung (aus_datei=True, Passwoerter unbekannt);
        None bei unverschluesselter Datei.
    EN: Method + permissions of an opened, encrypted PDF as
        SicherheitsEinstellung (aus_datei=True, passwords unknown); None
        for an unencrypted file."""
    if not pdf.is_encrypted:
        return None
    enc = pdf.encryption
    aes = "aes" in str(getattr(enc, "stream_method", "")).lower()
    erlaubt = pdf.allow
    return SicherheitsEinstellung(
        verschluesseln=True,
        verfahren=verfahren_aus_revision(int(enc.R), aes),
        rechte={schluessel: bool(getattr(erlaubt, schluessel)) for schluessel, _anzeige in RECHTE},
        aus_datei=True,
    )


def verschluesselt_speichern(quelle: Path, ziel: Path, s: SicherheitsEinstellung) -> None:
    """DE: Speichert die unverschluesselte `quelle` (z. B. Zwischenfassung im
        Arbeitsordner) mit der Sicherheit `s` als `ziel`. Ist `quelle ==
        ziel`, wird ueber eine Kopie daneben gearbeitet (an Ort und
        Stelle). Ein noetiges Zufalls-Rechte-Passwort muss vorher per
        `s.rechte_passwort_festlegen()` eingetragen sein (sonst erzeugt
        besitzer_passwort() eins, das niemand kennt).
    EN: Saves the unencrypted `quelle` (e.g. intermediate version in the
        working folder) with security `s` as `ziel`. If `quelle == ziel`,
        works via a copy next to it (in place). A needed random
        permissions password must have been entered beforehand via
        `s.rechte_passwort_festlegen()` (otherwise besitzer_passwort()
        creates one nobody knows)."""
    if quelle == ziel:
        kopie = ziel.with_name(ziel.name + ".unverschluesselt.tmp")
        shutil.copyfile(ziel, kopie)
        try:
            passwort_hinzufuegen(kopie, ziel, s.nutzer_passwort, s.schutzeinstellungen())
        finally:
            kopie.unlink(missing_ok=True)
        return
    passwort_hinzufuegen(quelle, ziel, s.nutzer_passwort, s.schutzeinstellungen())


def ordner_verschluesseln(
    ordner: Path, user_passwort: str, e: Schutzeinstellungen,
    fortschritt: Callable[[int, int], None] | None = None,
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """
    DE: Verschluesselt jede PDF-Datei unter `ordner` (rekursiv, alle
        Unterordner) IN-PLACE mit demselben `user_passwort`. Liefert
        (erfolgreiche Pfade, [(Pfad, Fehlertext), ...]) -- eine einzelne
        fehlschlagende Datei (z. B. bereits verschluesselt, oder gerade
        durch ein anderes Programm geoeffnet) bricht den restlichen
        Stapel nicht ab.
    EN: Encrypts every PDF file under `ordner` (recursively, all
        subfolders) IN-PLACE with the same `user_passwort`. Returns
        (successful paths, [(path, error text), ...]) -- a single
        failing file (e.g. already encrypted, or currently open in
        another program) doesn't abort the rest of the batch.
    """
    dateien = sorted(ordner.rglob("*.pdf"))
    erfolgreich: list[Path] = []
    fehler: list[tuple[Path, str]] = []
    for i, pfad in enumerate(dateien, start=1):
        try:
            passwort_hinzufuegen(pfad, pfad, user_passwort, e)
            erfolgreich.append(pfad)
        except Exception as exc:  # noqa: BLE001 -- eine Datei darf den Stapel nicht stoppen
            fehler.append((pfad, str(exc)))
        if fortschritt is not None:
            fortschritt(i, len(dateien))
    return erfolgreich, fehler


def liste_verschluesseln(
    eintraege: list[tuple[Path, str]], e: Schutzeinstellungen,
    fortschritt: Callable[[int, int], None] | None = None,
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """
    DE: Verschluesselt jede in `eintraege` genannte Datei IN-PLACE mit
        ihrem jeweils EIGENEN Passwort (zweiter Wert des Tupels).
        Rueckgabe wie ordner_verschluesseln().
    EN: Encrypts every file named in `eintraege` IN-PLACE with its own
        individual password (second value of the tuple). Return value
        like ordner_verschluesseln().
    """
    erfolgreich: list[Path] = []
    fehler: list[tuple[Path, str]] = []
    for i, (pfad, user_passwort) in enumerate(eintraege, start=1):
        try:
            passwort_hinzufuegen(pfad, pfad, user_passwort, e)
            erfolgreich.append(pfad)
        except Exception as exc:  # noqa: BLE001 -- eine Datei darf den Stapel nicht stoppen
            fehler.append((pfad, str(exc)))
        if fortschritt is not None:
            fortschritt(i, len(eintraege))
    return erfolgreich, fehler
