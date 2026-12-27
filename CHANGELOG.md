# Änderungsprotokoll

**Deutsch** | [English](CHANGELOG.en.md)

Alle nennenswerten Änderungen an diesem Projekt werden hier festgehalten.

Mathias' kleines PDF-Werkzeug · Version 2.1.0 · Stand 27.12.2026

## [2.1.0] – 2026-12-27

### Neu

- **Werkzeug „Verlustfrei verkleinern (JBIG2)“**: macht vorhandene
  PDF-Dateien ohne jeden Qualitätsverlust kleiner, für eine Datei oder
  einen ganzen Ordner (wahlweise mit Unterordnern). Schwarzweiß-Seitenbilder
  (CCITT G3/G4, Flate/LZW/unkomprimiert mit 1 Bit je Pixel, auch
  Bildmasken) werden mit jbig2enc bitgenau nach JBIG2 umgepackt –
  ausschließlich im verlustfreien Verfahren „generic region“, nie im
  Symbol-/Textmodus (Zeichen-Mustererkennung). Jedes Bild wird nach dem
  Umpacken dekodiert und Bit für Bit verglichen und nur ersetzt, wenn es
  kleiner wird und gleich bleibt. Dazu verlustfrei: unbenutzte und doppelte
  Objekte entfernen, Datenströme dichter packen, Objekt-Streams. JPEG-,
  JPEG2000-, Farb- und Graustufenbilder werden nicht neu kodiert. Das
  Ergebnis wird nur übernommen, wenn die Datei kleiner ist und Seitenzahl
  und Text gleich bleiben; Änderungsdatum und Zugriffsrechte der Datei
  bleiben erhalten. Digital signierte und verschlüsselte Dateien werden
  übersprungen. Fehlt jbig2enc, erscheint ein Hinweis, und es wird nur die
  Struktur komprimiert.
- **Werkzeug „Textschicht übertragen“**: legt den unsichtbaren Text einer
  OCR-Fassung (z. B. ABBYY FineReader) auf die unveränderten Seiten des
  Original-Scans – für ein Dateipaar oder zwei Ordner (Zuordnung über
  gleichen Dateinamen bzw. gleichen Unterordner). Die Seitenbilder bleiben
  Byte für Byte erhalten; übernommen werden nur die Textobjekte
  (Darstellungsart unsichtbar), ohne eingebettete Schriftprogramme. Seiten
  mit abweichender Drehung oder Hoch-/Querlage werden übersprungen und
  gemeldet; hat das Original schon Text, wird die Datei nicht doppelt
  belegt (wahlweise nur die Seiten ohne eigenen Text).
- **Stapelverarbeitung für beide Werkzeuge**: Ausgabe in einen Zielordner
  (Unterordner werden nachgebildet, auf Wunsch auch nicht verbesserte
  Dateien mitkopiert) oder Originale ersetzen mit Sicherungskopie (je Lauf
  ein Ordner mit Datum und Uhrzeit, Vorgabe außerhalb der bearbeiteten
  Ordner). Der Lauf geht im Hintergrund, das Programm bleibt bedienbar;
  Fortschritt je Lauf und je Datei, Abbrechen-Knopf. Abschlussbericht als
  Tabelle (Datei, vorher, nachher, Ersparnis, Status, Grund), speicherbar
  als TSV.
- Tastenkürzel: Verlustfrei verkleinern ⌥⌘U (Strg+Alt+U), Textschicht
  übertragen ⌥⌘T (Strg+Alt+T).

### Behoben

- Englische Oberfläche und Fenstersymbol wirkten im fertigen Programm
  (Windows-exe und Mac-App) nicht, nur beim Start aus dem Quellcode; betraf
  schon 2.0.
- Windows: Die Dateidialoge erscheinen jetzt in der Programmsprache.
- Fenster (Hauptfenster, Betrachter, Anleitung) passen sich bei hoher
  Bildschirmskalierung und beim Wiederöffnen an den sichtbaren Bereich an.
- Betrachter: Die Leiste ist zweizeilig, damit „Mit Liste koppeln“ und „In
  eigenem Fenster“ bei schmalem Fenster nicht abgeschnitten werden.
- Fällt jbig2enc während der Arbeit aus, meldet das Programm das deutlich
  (Status „mit Warnung“, Grund, Warnhinweis) statt still nur die Struktur zu
  komprimieren.
- Windows: jbig2enc wird mitgeliefert (MSYS2, Quelltexte der Bibliotheken
  liegen dem Release bei).

### Dokumentation

- Anleitung um beide Werkzeuge ergänzt; die PDF-Handbücher tragen jetzt
  auf jeder Seite unten „Seite X von Y · Programm Ver. · Stand“.

## [2.0.0] – 2026-12-25

### Neu

- **Archivangaben** im Werkzeug „Metadaten bearbeiten“: eine Bezugskette
  aus Gerät, übergeordnetem Produkt (z. B. Telefonanlage) und Erweiterung
  (z. B. Zusatzmodul), jede Ebene mit eigener Version, alles freiwillig;
  dazu Dokumentart, Sprache(n), Ausgabedatum des Originaldokuments,
  Ausgabestand, Hersteller und Vertriebsmarke. Bisher gespeicherte
  Angaben „Gerät/Produkt“ und „SW-/FW-Version“ gelten als Gerät und
  dessen Version. Gespeichert im Info-Wörterbuch und in den
  XMP-Metadaten der PDF, beim Öffnen wieder gelesen. Knopf „Erkennen“
  bestimmt die Sprachen aus der Textebene, „Ältestes aus PDF“ schlägt das
  älteste gespeicherte Erstellungsdatum vor (auch aus eingefügten Teilen).
  Das Ausgabedatum darf frei geschrieben werden (1998-05, 05/98, Mai 1998).
- **Namensbaukasten** vor „Speichern unter“ (in den Einstellungen
  abschaltbar): setzt den Dateinamen aus den Archivangaben, Titel, freiem
  Text, bisherigem Namen oder laufender Nummer zusammen – Reihenfolge per
  Ziffer, Vorsatz und Trenner je Teil, leere Teile fallen samt Trenner
  weg. Mehrere benannte Voreinstellungen, eingebaut
  „Telefonanleitungen-Archiv“ nach dem Muster
  `<Gerät> <Dokumentart> [V x.y] [EN FR …] JJJJ-MM` (rein deutsche
  Dokumente ohne Kennung).
- **Datumsformat frei wählbar** (Einstellungen und je Voreinstellung):
  Vorgaben wie JJJJ-MM, JJ-MM, TT.MM.JJJJ, „Mai 1998“, „Okt 98“ oder ein
  eigenes Muster aus den Bausteinen JJJJ/JJ/MMMM/MMM/MM/TT.
- **Batch-Umbenennen** mit Benennung „Namensbaukasten“ (jede PDF nach
  ihren eigenen Archivangaben), Datum „ältestes Erstellungsdatum der PDF“
  und wählbarem Datumsformat.
- **PDF-Betrachter:** Bereich mit gedrückter Maustaste markieren, dann
  Rechtsklick „Text kopieren“ oder „In Metadaten übernehmen als …“. Ohne
  Textebene wird der Bereich mit der Texterkennung des Betriebssystems
  gelesen; der Text lässt sich vor der Übernahme korrigieren.
- Neues Werkzeug **„Seitenzahlen und Stempel“**: Seitenzahl oder
  Stempeltext per Klick in die Vorschau platzieren, Formate „12“,
  „Seite 12“, „- 12 -“, „12 / 40“, „Seite 12 von 40“, römisch oder eigener
  Text mit Platzhaltern; Schrift, Größe, Farbe, Startnummer, Bereich,
  gerade Seiten gespiegelt. Wird als echter, durchsuchbarer Vektortext
  geschrieben.
- Neues Werkzeug **„Texterkennung (OCR)“**: unsichtbare Textebene mit
  Bordmitteln des Betriebssystems – macOS Apple Vision, Windows-OCR,
  unter Linux Tesseract, falls installiert. Seiten mit sichtbarem Text
  werden übersprungen, bei vorhandener Erkennung wird nachgefragt.
- Neues Werkzeug **„Verzeichniseditor“**: erkennt gedruckte
  Inhaltsverzeichnisse (auch per Texterkennung), ordnet die gedruckten
  Seitenzahlen den Seiten zu (Seitenbeschriftungen oder Versatz) und
  erzeugt daraus Lesezeichen und/oder klickbare Links; Einträge in einer
  Tabelle bearbeitbar.
- **Ausschießen** im Werkzeug „Seiten zerteilen“: Knopf „Teilstücke
  zuordnen (Ausschießen) …“ – jedem Teilstück eines Blattes seine
  Seitenzahl geben, als Vorlage speichern, Lesereihenfolge prüfen, alle
  Blätter in einem Schritt teilen und einsortieren.
- **Zuschneiden: „Ränder automatisch erkennen“** – trennt das Motiv vom
  schwarzen, weißen oder gemischten Scannerhintergrund, mit
  Sicherheitsabstand 0–3 mm; Ergebnis als Vorschlag in den Randfeldern,
  optional Schieflage mit erkennen und geraderücken, wahlweise Ränder je
  Seite automatisch beim Anwenden. Im Zweifel bleibt lieber Rand stehen;
  Sicherheitsabstand, Geraderücken und „je Seite“ werden gemerkt.
- **Dokumenteigenschaften, Reiter „Sicherheit“ bearbeitbar:** beim
  Speichern verschlüsseln (Verfahren, Öffnungs- und Rechte-Passwort,
  einzelne Rechte) oder die Verschlüsselung entfernen; Passwörter kommen
  ins Passwort-Log. Bei einer Datei mit unbekanntem Rechte-Passwort fragt
  das Speichern nach, Vorgabe ist „Ohne Schutz speichern“.
- **Zwei-Finger-Zoom** auf dem Trackpad in allen vergrößerbaren Ansichten,
  zentriert um die Finger; Befehl/Strg+Scrollen geht weiterhin.
- **Weiterspringen nach dem Bearbeiten** je Werkzeug in den Einstellungen
  wählbar: nicht, zur nächsten, zur vorigen oder zur nächsten markierten
  Seite. Vorgabe „zur nächsten Seite“, beim Drehen „nicht weiterspringen“.
- **Tastenkürzel nach Acrobat-Vorbild**, alle sichtbar in den Menüs: neues
  Menü „Dokument“ mit Seiten einfügen (Befehl-Umschalt-I, hinter der
  aktuellen Seite), Seiten löschen (Befehl-Umschalt-D), Seiten drehen
  (Befehl-Umschalt-R), Seiten zuschneiden (Befehl-Umschalt-T) und
  Lesezeichen setzen (Befehl-B); im Menü „Ansicht“ Vergrößern/Verkleinern
  (Befehl-+/-), Ganze Seite (Befehl-0), Seitenbreite, Suchen (Befehl-F),
  Weitersuchen (Befehl-G, Befehl-Umschalt-G), Gehe zu Seite
  (Befehl-Umschalt-N), nächste/vorige Seite (Befehl-Bild ab/auf),
  erste/letzte Seite (Befehl-Umschalt-Pfeil), Vollbild. Übersicht mit
  Herkunft jedes Kürzels in der Bedienungsanleitung („Tastenkürzel“).
  Windows: Strg statt Befehl.
- **Ausrichtung erkennen** (Seiten drehen und Ausschießen): schlägt per
  Texterkennung vor, welche Seiten auf dem Kopf oder quer liegen; Seiten
  ohne Text werden nach bis zu vier Seiten davor und danach beurteilt.
  Liste mit Begründung und Sicherheit, gedreht wird erst nach Rückfrage.
  Im Ausschießen-Dialog außerdem Drehknöpfe für das gezeigte Blatt und
  die Option „Rückseiten liegen auf dem Kopf“ (Vorgabe aus).
- **PDF reparieren ehrlich und gründlicher:** mehrere Verfahren nacheinander
  (qpdf-Rekonstruktion, MuPDF-Wiederherstellung, Neuaufbau Seite für Seite,
  unlesbare Seiten notfalls als Bild), jedes Ergebnis wird streng geprüft.
  Behoben: Bei abgeschnittenen Dateien entstand ein Dateiabschluss ohne
  /Size -- die macOS-Vorschau lehnte die „reparierte“ Datei ab, obwohl eine
  Erfolgsmeldung kam. Erfolg wird nur noch gemeldet, wenn die Prüfung
  bestanden ist, sonst eine Warnung mit genauer Aufstellung.
- **Windows: Dateieigenschaften > Details** zeigen jetzt Beschreibung,
  Produktname, Version, Firma und Copyright (Versionsangaben werden beim
  Bau automatisch aus der Programmversion erzeugt).
- **Programmsymbol in 16 und 24 px** eigens vereinfacht (größerer,
  kräftigerer Hörer, schmaler Rahmen) – in Listen und Taskleisten besser
  erkennbar.
- **Kontaktadresse** steht nicht mehr im Klartext im Quellcode, in den
  Webseiten-Texten und im Text der PDF-Anleitungen (Schutz vor
  Adresssammlern); im Über-Fenster und in der Hilfe ist sie weiterhin
  sichtbar und anklickbar.
- **Ansicht beim Öffnen** (Dokumenteigenschaften): Seitenlayouts klarer
  benannt (Doppelseiten nebeneinander/fortlaufend, ohne oder mit einzelner
  Startseite/Deckblatt); beim Öffnen mehrerer Dateien (Zusammenfügen)
  gelten Ansicht und Druckvorgaben der ersten Datei.
- **Betrachter: Doppelseiten** nebeneinander, mit oder ohne einzelne
  Startseite (Auswahl neben dem Zoom, Vorgabe aus dem Seitenlayout des
  Dokuments); Blättern springt um ein Paar.
- **Jedes Werkzeug hat ein Tastenkürzel**, sichtbar im Menü Werkzeuge:
  Acrobat-Kürzel, wo es je eins gab (Dokumenteigenschaften ⌘D, Seiten drehen
  ⇧⌘R, Seiten zuschneiden ⇧⌘T, Lesezeichen ⌘B), sonst eigene mit ⌥⌘ +
  Anfangsbuchstabe (z. B. Texterkennung ⌥⌘O, Schwärzen ⌥⌘S, Passwortschutz
  ⌥⌘P); Befehl-1 … 9 bleiben zusätzlich. Nächstes/vorheriges Werkzeug jetzt
  ⌥⌘↓/⌥⌘↑ (Windows Strg+Tab / Strg+Umschalt+Tab) statt des schlecht
  lesbaren ⌘Ä/⌘Ö.
- **Tastenkürzel auch in Kontextmenüs** sichtbar (z. B. Text kopieren im
  Betrachter); die Werkzeugliste nennt Befehl-1 … 9 im Tooltip.
- **Eigenes Programmsymbol** (abgerundeter Rahmen mit Telefonhörer, der
  Punktreihe von Telefonanleitungen.de und rotem PDF-Blatt) für Dock,
  Befehl-Tab-Umschalter, Fenster und Windows-exe; jede Größe eigens
  gezeichnet, auch bei 16 Pixeln erkennbar. Die Handbuch-PDFs tragen auf der
  ersten Seite Symbol und Schriftzug.
- **Über-Dialog:** nennt den Autor und verlinkt Telefonanleitungen.de
  klickbar.

### Geändert

- **Kurze Einblendungen statt Meldungsfenstern zum Wegklicken:** Erfolgs-
  und Infomeldungen erscheinen unten im Fenster (Erfolg grün ✓, Hinweis
  blau i, Warnung orange !), verschwinden von selbst und stehen zusätzlich
  in der Statusleiste. Dialoge gibt es nur noch bei Fragen, ungesicherten
  Änderungen, Überschreiben/Löschen und echten Fehlern.
- **Seitenleiste:** Die aktuelle Seite hat einen orangen Rahmen, ein
  Eckdreieck und fette Schrift; die Markierung bleibt auch ohne Fokus
  sichtbar. Lange Dateinamen werden mittig mit „…“ gekürzt, der volle
  Name steht im Tooltip.
- **Getaggte PDFs** behalten beim Speichern ihre Struktur
  (Barrierefreiheit) für unverändert übernommene Seiten, auch beim
  Umsortieren, Löschen und Drehen in 90°-Schritten. Bei gerasterten,
  gespiegelten, geteilten oder geschwärzten Seiten wird sie entfernt,
  die Einblendung „Gespeichert“ weist dann darauf hin. Aufdrucke werden
  als Artefakt markiert.
- Werkzeugliste: „Seitenzahlen und Stempel“ steht nach „Seiten
  benennen“, „Texterkennung (OCR)“ und „Verzeichniseditor“ nach
  „Lesezeichen setzen“. Die Tastenkürzel Befehl/Strg+1…9 bleiben
  unverändert.
- Die Mac-App ist mit einer festen Kennung signiert; macOS fragt dadurch
  nicht mehr bei jedem Start erneut nach dem Zugriff auf externe
  Laufwerke.
- Neue Abhängigkeiten: pyobjc-framework-Vision u. a. (macOS) und PyWinRT
  (`winrt-*`, Windows) für die Texterkennung.

### Behoben

- Nach „Anwenden“ (z. B. beim Zuschneiden) und nach Rückgängig war die
  Markierung in der Seitenleiste weg, und es wurde auf die vorige statt
  auf die nächste Seite gesprungen. Die Markierung bleibt jetzt in allen
  Werkzeugen erhalten.

## [1.15.0] – 2026-12-24

### Neu

- Eingebauter **PDF-Betrachter** als erstes Werkzeug der Liste. Er zeigt
  die Seiten der gemeinsamen Dateiliste so, wie sie gespeichert würden --
  mit Drehung, Spiegelung, Schwärzungen und, bei zur Teilung vorgemerkten
  Seiten, den geplanten Schnitten als rote Linien. Blättern per Knöpfen,
  Bild auf/ab, Pfeiltasten, Leertaste, Pos1/Ende oder über den Seitenrand
  hinaus scrollen; Sprung zu einer Seitenzahl; Zoom „Ganze Seite“,
  „Seitenbreite“ oder Prozentwert (auch per Befehl +/-, Befehl+Scrollen
  oder Zwei-Finger-Zoom); ein- und ausblendbare Lesezeichenleiste;
  Textsuche mit gelber Markierung der Treffer (in PDF-Seiten mit
  Textebene). „Mit Liste koppeln“ hält Betrachter und Dateiliste auf
  derselben Seite.
- Den Betrachter gibt es zusätzlich als **eigenes Fenster** (Ansicht >
  „PDF-Betrachter in eigenem Fenster“, Befehl-Wahl-B bzw. Strg-Alt-B,
  oder Knopf „In eigenem Fenster“), z. B. für einen zweiten Monitor. Es
  bleibt offen, merkt sich Größe und Position und zeichnet jede
  Bearbeitung live nach, während im Hauptfenster mit anderen Werkzeugen
  weitergearbeitet wird.
- Neues Werkzeug **„Dokumenteigenschaften“** wie Acrobats Befehl-D, auch
  über Datei > „Dokumenteigenschaften …“ bzw. Befehl-D (Strg-D)
  erreichbar. Reiter Beschreibung (Titel, Autor, Thema, Stichwörter,
  Erstellungs-/Änderungsdatum, Anwendung, dazu nur lesbar PDF-Version,
  Seitengröße, Seitenzahl, Dateigröße, getaggt, schnelle Webanzeige),
  Sicherheit (Verschlüsselung und Rechte der geöffneten Datei), Schriften
  (Name, Typ, Kodierung, eingebettet), Ansicht beim Öffnen
  (Navigationsregisterkarte, Seitenlayout, Vergrößerung, Startseite,
  Fensteroptionen), Benutzerdefiniert (eigene Info-Felder) und Erweitert
  (Sprache, Basis-URL, Leserichtung, schnelle Webanzeige/linearisiert,
  Druckvorgaben Seitenanpassung/Duplex/Papierquelle/Exemplare). Die
  XMP-Metadaten werden beim Speichern synchron gehalten; beim Öffnen einer
  einzelnen PDF werden ihre vorhandenen Angaben übernommen.
- Beim Umbenennen von Dateien auf der Platte (Werkzeug
  „Seitenreihenfolge ändern“ > „Dateien auf der Platte nach Datum
  umbenennen …“) kann das Datum der jeweiligen Datei als „ JJ-MM“ an den
  Namen angehängt werden, z. B. „SEL_0001 26-10“ -- wahlweise das
  Erstellungs-/Aufnahmedatum (Aufnahmezeit im Bild, sonst Erstelldatum in
  der PDF, sonst Erstelldatum der Datei) oder das Änderungsdatum. Die
  Zeitstempel der Dateien selbst bleiben unverändert.
- Die Vorschau im Umbenennen-Dialog aktualisiert sich jetzt bei jeder
  Änderung sofort (Live-Vorschau).

### Geändert

- Schwärzen ist jetzt eine **echte PDF-Schwärzung** wie „Schwärzung
  anwenden“ in Acrobat: Text unter den Rechtecken wird aus der Datei
  gelöscht, Bildpixel darunter werden überschrieben, vollständig
  verdeckte Grafik wird entfernt. Der Rest der Seite bleibt Text/Vektor
  und damit durchsuchbar (bisher wurde jede geschwärzte Seite komplett
  gerastert, wodurch z. B. eine OCR-Textebene verloren ging). Nach dem
  Schwärzen wird jede Seite nachgeprüft; bleibt Text im Bereich, ragt
  eine nur teilweise verdeckte Linie hinein oder ist die Seite frei
  gedreht/gespiegelt, wird sie wie bisher zur Sicherheit gerastert. Reste
  des ungeschwärzten Originalbildes werden aus der Datei entfernt, sodass
  sie sich auch mit PDF-Analysewerkzeugen nicht wiederherstellen lassen;
  geschwärzte Scanbilder werden wieder komprimiert abgelegt.
- Durch den Betrachter an erster Stelle sind die Werkzeugkürzel Befehl-1
  bis Befehl-9 um eins verschoben (Befehl-1 = PDF-Betrachter, Befehl-2 =
  PDF erstellen usw.).
- „Metadaten bearbeiten“ und „Dokumenteigenschaften“ teilen sich Titel,
  Autor, Thema und Stichwörter; es gilt die zuletzt vorgenommene Eingabe.
- Englische Übersetzung um alle neuen Texte ergänzt; Bedienungsanleitung
  (Programmhilfe, PDF und online) um die neuen Werkzeuge erweitert.

### Behoben

- Beim Speichern einer geöffneten PDF gingen ihre Lesezeichen,
  Seitenbeschriftungen sowie Titel und Autor verloren. Sie bleiben jetzt
  erhalten, auch mehrere Lesezeichen auf derselben Seite.
- Drehen, Schwärzen, Zerteilen und Lesezeichen setzen wurden nicht als
  „ungespeicherte Änderungen“ erkannt -- beim Schließen kam deshalb keine
  Rückfrage, und die Änderungen konnten verloren gehen.
- Miniaturen zeigten Schwärzungen bei ungedrehten Seiten -- dem
  Normalfall -- gar nicht an, sodass es aussah, als funktioniere das
  Schwärzen nicht.
- Ein über den Seitenrand hinaus gezogenes Schwärzungsrechteck bekam
  Koordinaten außerhalb der Seite; ein beim Zeichnen verworfenes
  Mini-Rechteck blieb trotzdem in der Seite gespeichert.
- Verlustfreies Komprimieren (Werkzeug „PDF verkleinern & PDF/A“) und
  „PDF reparieren“ löschten Titel und Autor der Datei.
- Die „Als PDF exportieren …“-Knöpfe der einzelnen Werkzeuge übernahmen
  die Metadaten nicht.
- „Kopieren statt verschieben“ im Umbenennen-Dialog konnte eine noch
  nicht kopierte Quelldatei im selben Ordner überschreiben (Datenverlust);
  ein vorhandenes Ziel gilt beim Kopieren jetzt immer als Namenskollision.
- `build_mac.sh` lief nach dem Verschieben des Projektordners nicht mehr
  (die Startskripte der virtuellen Umgebung enthalten den alten absoluten
  Pfad); alle Werkzeuge werden jetzt über `python -m …` aufgerufen.
- Das Werkzeug „Seiten entfernen“ (Leerseiten) stürzte ab, wenn nach dem
  Suchen eine Änderung rückgängig gemacht und dann „Entfernen“ gedrückt
  wurde; „Seiten zusammenfügen“ konnte nach Rückgängig falsche Seiten
  ersetzen.
- Passwortschutz: Die Verfahren RC4 40 Bit und RC4 128 Bit schlugen immer
  fehl.
- Passwortschutz: Rechte-Einschränkungen (z. B. „Drucken verbieten“)
  wirkten nicht, wenn kein eigenes Rechte-Passwort eingegeben war. Ohne
  Eingabe wird jetzt ein zufälliges Rechte-Passwort erzeugt und im
  Passwort-Protokoll gemerkt.
- „Als PDF/A-2b kennzeichnen“ löschte Titel, Autor, Thema, Stichwörter und
  Datumsangaben der Datei.
- Mit Öffnungspasswort geschützte oder defekte PDFs führten beim Öffnen
  zu einem Fehler ohne Meldung; sie werden jetzt mit Hinweis auf „PDF
  reparieren & entsperren“ übersprungen.
- Lesezeichen und Seitenbeschriftungen gingen bei jedem „Anwenden“
  (Zuschneiden, Seitenmaß, Bildbereinigung, Teilen, Heftseiten,
  Zusammenfügen) verloren.
- Interne Sprunglinks (z. B. Inhaltsverzeichnis → Kapitel) gingen beim
  Speichern und beim Verkleinern verloren.
- Seiten mit echtem Vektortext wurden beim Verkleinern gerastert -- Text
  ging verloren und die Datei wurde größer statt kleiner. Sie werden jetzt
  unverändert übernommen. Die verkleinerte Datei wird außerdem nicht mehr
  zum Speicherziel (Befehl-S überschrieb sie sonst wieder).
- Einzeln exportierte PDFs (Seiten als einzelne Dateien) bekamen keine
  Metadaten.
- „Metadaten bearbeiten“ zeigte nach dem Schließen einer Datei noch die
  alten Werte an.
- Bilder: EXIF-Ausrichtung von Handyfotos wird beachtet, transparente
  PNG-Flächen werden weiß statt schwarz, 16-Bit-TIFFs werden korrekt
  dargestellt; unveränderte JPEGs werden ohne Neukodierung eingebettet.
- Englische Oberfläche: Die Miniaturen zeigten „Seite N“ statt „Page N“.

## [1.14.2] – 2026-09-22

### Behoben

- Shift-Klick-Bereichsauswahl in der Dateiliste markierte zusätzlich die
  allererste Seite, ohne das sichtbar zu zeigen -- z. B. Seite 2 anklicken,
  dann Umschalt+Klick auf Seite 20 markierte fälschlich auch Seite 1 mit.
  Ursache: Qts eigenes `setSpacing()` in Kombination mit dem für den
  Drag&Drop-Fix (1.12) nötigen ListMode+Flow(LeftToRight)+Wrapping
  verfälscht die Ankerberechnung für Bereichsauswahl -- eine weitere
  Eigenheit dieser exakten Kombination auf dieser Plattform (per
  isoliertem Minimaltest bestätigt). Der Kachelabstand kommt jetzt
  stattdessen aus dem Rand des eigenen Anzeige-Delegates statt aus
  `setSpacing()`.
- Rückgängig/Wiederholen (Befehl-Z / Umschalt-Befehl-Z) reagierte nicht,
  solange ein Zahlenfeld (z. B. Spalten/Zeilen bei „Seiten zerteilen“)
  noch den Tastaturfokus hatte -- das Feld fing die Tastenkombination für
  sein eigenes, dort bedeutungsloses internes Text-Undo ab, bevor sie das
  App-weite Rückgängig erreichte. Betraf praktisch jedes Zahlenfeld in
  der App. Echte Textfelder (Titel, Präfix, Lesezeichen, …) bleiben
  bewusst unverändert -- dort kann ein eigenes Undo sinnvoll sein.

## [1.14.1] – 2026-09-21

### Behoben

- Absturz (SIGABRT) beim Programmstart, sobald die (optionale) stille
  Update-Prüfung tatsächlich eine neuere Version fand -- die
  Rückmeldung an das Hauptfenster lief über eine einfache
  Python-Closure statt ein echtes QObject, wodurch Qt die
  Thread-Zugehörigkeit nicht erkennen konnte und die Callback-Funktion
  faelschlich im Hintergrund-Thread statt im Hauptthread aufrief.
  Versuchte diese Callback-Funktion daraufhin, ein natives Fenster zu
  öffnen (die Update-verfügbar-Meldung), stürzte macOS ab, weil ein
  Fenster außerhalb des Hauptthreads erzeugt wurde. Betraf nur, wer die
  Update-Prüfung in den Einstellungen aktiviert hatte, wirkte sich aber
  bereits beim naechsten Programmstart aus, sobald tatsächlich eine
  neue Version vorlag -- also insbesondere direkt nach jeder
  Veröffentlichung. Beide betroffenen Hintergrund-Ausführungspfade
  (still und mit Fortschrittsanzeige) abgesichert.
- Befehl-W (Strg-W) schloss das Hilfefenster nicht -- war nie
  verdrahtet.

## [1.14] – 2026-09-14

### Hinzugefügt

- Werkzeugliste neu sortiert und mehrere Werkzeuge umbenannt, um Gruppen
  ähnlicher Aufgaben zusammenzuführen (z. B. alle Seiten-Umordnen-Werkzeuge
  nebeneinander): „Seiten teilen“ → „Seiten zerteilen“, „Heftseiten
  teilen“ → „Heftseiten teilen und neu sortieren“, „Seiten nummerieren“ →
  „Seitenreihenfolge ändern“, „Leerseiten entfernen“ → „Seiten entfernen“
  (jetzt zusätzlich mit direkter manueller Entfernen-Funktion, ohne
  Suche), „Schwärzen“ → „Text und Bilder Schwärzen“, „PDF in Bilder
  teilen“ → „PDF in Bilder und PDFs zerteilen“.
- „Seiten entnehmen“ in „PDF erstellen“ und „PDF in Bilder und PDFs
  zerteilen“ -- nur die markierten Seiten als eigene, neue (bei letzterem
  weiterhin mehrseitige) PDF-Datei exportieren, als Kopie oder verschoben
  (aus der aktuellen Liste entfernt).
- Stapelverarbeitung für alle drei Funktionen in „PDF verkleinern &
  PDF/A“ -- mehrere, komplett eigenständige Dateien auf einmal einzeln
  verarbeiten (statt der gemeinsamen Dateiliste als eine Datei), mit
  freier Wahl zwischen gleichem Ordner (mit/ohne Namenszusatz) oder einem
  einzigen Zielordner für alle. Ein Fehler bei einer Datei bricht die
  übrigen nicht ab.
- Bearbeiten-Menü zeigt jetzt zusätzlich die Schnellaktionen des gerade
  sichtbaren Werkzeugs (bislang bei „Seiten drehen“: Befehl-L/-R drehen
  jetzt immer ALLE markierten Seiten, unabhängig vom „Anwenden auf“-Feld).
  Neu außerdem: Befehl-1 bis -9 sowie Befehl-]/[ zum direkten Springen
  zwischen Werkzeugen, und Rückschritt/Entfernen löschen markierte Seiten
  werkzeugübergreifend.

### Behoben

- Nach dem Drehen und Speichern zeigte die App fälschlich „ungespeicherte
  Änderungen“ an, obwohl korrekt gespeichert wurde -- der beim Speichern
  nötige Listen-Neuaufbau löste selbst ein „geändert“-Signal aus, das den
  Status sofort wieder zurücksetzte.

## [1.13.2] – 2026-09-13

### Behoben

- Update-Prüfung fand nie ein Update, selbst wenn eines vorlag -- die
  HTTPS-Anfrage an GitHub scheiterte still an einem auf manchen
  Mac-Installationen fehlenden/unvollständigen Zertifikatsbündel
  (`CERTIFICATE_VERIFY_FAILED`), was die absichtlich grosszuegige
  Fehlerbehandlung ("darf die App nie stören") ununterscheidbar von
  "kein Update gefunden" behandelte. Verwendet jetzt explizit `certifi`s
  eigenes Zertifikatsbündel statt sich auf das der Systeminstallation zu
  verlassen.

## [1.13.1] – 2026-09-13

### Behoben

- Nach dem Speichern zeigte die Liste gedrehte/gespiegelte Seiten wieder
  wie vor der Drehung an (die Datei war korrekt gespeichert, nur die
  Miniatur-Anzeige veraltet) -- verursacht durch einen zwischengespeicherten
  Vorschau-Cache, der beim Neuladen nach dem Speichern denselben
  Datei-Pfad+Seite-Schlüssel wie vor der Bearbeitung wiederverwendete.
  Cache wird jetzt an dieser Stelle explizit geleert.
- Seite mit rechtwinkliger Drehung (90°/180°/270°) verlor beim Speichern
  eine ggf. bereits vorhandene native PDF-Rotation der Quellseite (z. B.
  von der Scan-Software gesetzt) -- die Vorschau zeigt native Rotation +
  eigene Drehung immer korrekt zusammen an, das verlustfreie Speichern
  überschrieb die native Rotation aber statt sie zu addieren. Seite
  erschien nach dem Speichern (teilweise) zurückgedreht. Betraf sowohl
  normales Speichern als auch die verlustfreie Komprimierung.
- „Heftseiten teilen“ erkannte nicht, wenn eine einzeln gedrehte Seite
  dadurch schmaler wurde als eine normale Doppelseite (z. B. weil sie vor
  dem Teilen über „Seiten drehen“ korrigiert wurde) -- eine solche Seite
  wurde stillschweigend wie eine normale Doppelseite in der Mitte
  durchgeschnitten, mit falschem Ergebnis. Warnt jetzt vorher und lässt
  abbrechen.
- Seitenliste: Beschriftungstext stand seit dem Drag&Drop-Fix (1.12) neben
  statt unter der Miniatur (Nebeneffekt der dortigen Umstellung von
  IconMode auf ListMode) -- eigenes Anzeige-Delegate zeichnet Text jetzt
  wieder darunter.

## [1.13] – 2026-09-13

### Hinzugefügt

- Neues Werkzeug „Seiten benennen“ -- vergibt PDF-native
  Seitenbeschriftungen (page labels, wie in Acrobats Seiten-Navigator),
  unabhängig von der tatsächlichen Blattreihenfolge. Praktisch z. B. für
  Umschlagseiten in römischen Ziffern vor und nach einem in arabischen
  Ziffern durchnummerierten Buchblock -- eine Gruppen-Vorlage lässt sich
  dabei mit passender Fortsetzungsnummer auf weitere, auch weiter hinten
  liegende Seiten ausdehnen. Eine Markierung hängt an der Seite selbst,
  nicht an ihrer Listenposition -- übersteht Umsortieren/Einfügen.
- Optionale Update-Prüfung (Einstellungen → „Beim Start nach neuen
  Versionen suchen“, standardmäßig **aus**) -- ist sie aus, stellt die
  App überhaupt keine Internetverbindung her. Zusätzlich jederzeit
  manuell auslösbar über „Nach Updates suchen …“ im Anwendungsmenü,
  unabhängig von dieser Einstellung.
- Verteilung zusätzlich über PyPI vorbereitet (`pyproject.toml`,
  `pip install pdfkrams`) -- für Nutzer mit vorhandener Python-
  Installation, die einen kleineren Download bevorzugen. Die
  vorgefertigte App/exe bleibt der empfohlene Weg für alle anderen.
- `build_linux.sh` u. README-Ergänzungen zur Linux-Unterstützung (aus
  einer vorherigen Runde nachgetragen, siehe dortiger Changelog-
  Eintrag).

### Behoben

- README: Hero-Screenshot zeigte abgeschnittene Dateinamen und keine
  Werkzeugleiste (zu schmale Spaltenbreite bei der Aufnahme) -- neu
  erzeugt mit sinnvoller Spaltenaufteilung.
- README: Formulierung „kein Python nötig“ konnte als sachlich falsch
  missverstanden werden (die App benötigt intern durchaus Python, bringt
  es aber fest eingebaut mit) -- präzisiert, plus die tatsächlich
  genutzten Bibliotheken explizit benannt statt „keine Abhängigkeiten“
  zu behaupten.
- Absturz (SIGABRT, "QThread: Destroyed while thread is still running")
  in der neuen, stillen Hintergrund-Ausführung möglich, wenn der Python-
  Garbage-Collector Thread/Worker vor Abschluss einsammelte, da der
  Qt-Elternbezug allein dafür nicht zuverlässig ausreicht -- behoben,
  indem eine Python-Referenz bis zum Abschluss explizit gehalten wird.

## [1.12] – 2026-09-12

### Hinzugefügt

- PDF verkleinern: neuer Knopf „Datei analysieren“ -- zeigt vorab, wie
  viele Seiten bereits effizient komprimiert sind (JBIG2/JPEG2000) und
  beim Verkleinern unverändert übernommen werden, statt sie zu JPEG
  umzukodieren.
- Bearbeiten-Menü: neue Aktion „Reihenfolge umkehren“ -- kehrt die
  gesamte Seitenliste um, oder bei mindestens zwei markierten Seiten
  nur deren Reihenfolge untereinander (unmarkierte Seiten bleiben an
  ihrer Stelle).
- Seitenmaß normieren: neuer Automatik-Modus „Format je Seite
  automatisch erkennen“ -- statt eines einzelnen global gewählten
  Zielformats wird jede Seite einzeln vermessen und auf ihr eigenes
  naheliegendstes bekanntes Format (A3, A4, US Letter, …) normiert.
  Praktisch für Dokumente mit z. B. einem A3-Deckblatt vor A4-
  Innenseiten -- ein Durchgang genügt statt mehrerer mit
  unterschiedlicher Auswahl.
- `build_linux.sh` -- Skript zum Selbstbauen eines eigenständigen
  Linux-Binaries, nach demselben Prinzip wie `build_mac.sh`/
  `build_windows.bat`. Ungetestet (keine Linux-Maschine in der
  Entwicklungsumgebung verfügbar), aber die App ist reines Python +
  PySide6 mit ausschließlich plattformübergreifenden Abhängigkeiten.
- Seiten drehen: Farbe der Referenzlinien (Wasserwaage) frei wählbar
  über sechs kleine Farbknöpfe oberhalb der Vorschau -- praktisch bei
  farbigen Vorlagen, auf denen die Standardfarbe Rot schlecht zu
  erkennen ist (z. B. bräunliche Seiten). Die Wahl wird gespeichert.

### Behoben

- PDF verkleinern: Seiten, die bereits als JPEG2000 (JPX) gespeichert
  waren (z. B. viele professionelle Scans), wurden blind zu normalem
  JPEG umkodiert -- bei einer 912-seitigen Testdatei wuchs die
  "verkleinerte" Ausgabe dadurch von 139 MB auf 349 MB, da JPEG2000 bei
  gleicher Qualität kompakter kodiert als JPEG. Solche Seiten werden
  jetzt wie bereits JBIG2/CCITT-kodierte Strichseiten unverändert
  übernommen.
- Seiten ließen sich in der Seitenübersicht per Maus-Drag nicht neu
  anordnen -- die Miniatur folgte beim Ziehen zwar der Maus, sprang
  beim Loslassen aber zur ursprünglichen Position zurück. Ursache: die
  Kombination aus Kachelansicht (`IconMode`) und `Movement.Static` war
  auf dieser Qt/PySide6/macOS-Kombination für interne Drag&Drop-
  Neuordnung nachweislich kaputt (per isoliertem Minimaltest
  bestätigt, außerhalb jedes eigenen Codes) -- der Drop wurde nirgends
  im Programm zugestellt. Behoben durch Umstellung auf `ListMode` mit
  Zeilenumbruch, das optisch identisch aussieht, aber Qts normale
  (funktionierende) Listen-Logik nutzt. Funktioniert jetzt überall in
  der Liste, auch für mehrere markierte, nicht zusammenhängende Seiten
  gleichzeitig.
- Nach "Speichern" in dieselbe Datei, aus der die Seiten stammen (z. B.
  eine frisch geöffnete Einzeldatei), zeigte ein Werkzeugwechsel (z. B.
  zu "Seiten zuschneiden") die Seite wieder schief, und Zuschneiden
  hatte keine Wirkung. Ursache: Drehung/Spiegelung/Schwärzung waren
  beim Speichern schon fest in die neuen Bildpixel eingebrannt worden,
  aber die entsprechenden Felder im Speicher blieben auf ihrem alten
  Wert stehen -- ein erneutes Rendern wandte sie ein zweites Mal an.
  Die Seitenliste wird nach so einem Speichern jetzt automatisch aus
  der frisch geschriebenen Datei neu geladen (wie Schließen +
  Neuöffnen), als ein Rückgängig-Schritt.

### Geändert

- Seitenmaß normieren: bei vielseitigen Dokumenten deutlich schneller
  (in Tests rund doppelt so schnell, ohne jeden Qualitätsverlust) --
  zwei Ursachen behoben: interne Zwischenbilder wurden mit einer
  unnötig aufwendigen (aber weiterhin verlustfreien) PNG-
  Kompressionsstufe gespeichert, und während der Stapelverarbeitung
  aktualisierte sich die (ohnehin vom Fortschrittsdialog verdeckte)
  Größenübersicht mehrfach unnötig.

## [1.11.1] – 2026-09-12

### Behoben

- Cmd+V/C/X/A funktionierte im Dateinamen-Feld der Speichern-/Öffnen-
  Dialoge weiterhin nicht richtig -- das native macOS-Panel liegt
  außerhalb der Qt-Kontrolle, und das in 1.10 ergänzte Bearbeiten-Menü
  fing das Tastenkürzel zwar ab ("es passiert etwas"), konnte es aber
  nicht ans native Feld weiterreichen. Alle Datei-Dialoge verwenden
  jetzt Qt's eigenen (nicht-nativen) Dialog, wodurch die Kürzel
  zuverlässig funktionieren.
- Cmd+A ("Alles auswählen") wirkte in der gemeinsamen Seitenliste
  überhaupt nicht (z. B. im Werkzeug "Heftseiten teilen") -- derselbe
  Menü-Eintrag griff bisher nur bei Textfeldern. Wirkt jetzt zusätzlich
  auf die Seitenliste selbst.

### Geändert

- Knöpfe und Gruppenrahmen sind app-weit kompakter (weniger
  Innenabstand) -- mehr Platz für Vorschau-/Arbeitsflächen, besonders
  spürbar bei "Seiten drehen" und "Seiten teilen". Dort außerdem zwei
  überlange Knopftexte gekürzt (Erklärung jetzt im Tooltip statt im
  Knopf selbst), da diese jeweils die Mindestbreite des ganzen
  Werkzeugs bestimmt hatten.
- Anleitung/Hilfe: "Seitenmaß normieren" erklärt jetzt ausdrücklich,
  dass Hoch-/Querformat je Seite automatisch erkannt und beim Anwenden
  berücksichtigt werden (eine Datei mit gemischt hoch/quer gescannten
  Seiten lässt sich in einem Durchgang normieren).

## [1.11] – 2026-09-11

### Hinzugefügt

- Neues Menü „Werkzeuge“ -- listet alle 17 Werkzeuge zusätzlich zur
  Seitenleiste zum Anklicken auf (mit Haken beim jeweils aktiven).
- Neues Menü „Ansicht“ mit „Werkzeugliste einblenden“ (Tastenkürzel
  F4) -- blendet die linke Seitenleiste aus/ein, um mehr Platz für
  Dateiliste und Werkzeugbereich zu schaffen; der Zustand wird über
  Programmstarts hinweg gemerkt.

### Behoben

- Die mittlere Spalte (Dateiliste) ließ sich über den Splitter kaum
  verschieben: `QStackedWidget` bemisst seine Mindestbreite
  standardmäßig am BREITESTEN aller enthaltenen Werkzeuge, auch
  unsichtbarer -- das breiteste Werkzeug blockierte dadurch den
  Splitter für alle anderen. Berichtet jetzt nur noch die Größe des
  aktuell sichtbaren Werkzeugs.
- Die drei Knöpfe „Dateien hinzufügen …“/„Auswahl entfernen“/„Liste
  leeren“ oben in der Dateiliste standen in einer nicht umbrechenden
  Zeile und erzwangen dadurch selbst eine Mindestbreite der mittleren
  Spalte -- jetzt ein zweizeiliges Raster.

## [1.10] – 2026-09-11

### Hinzugefügt

- Neues Werkzeug „PDF reparieren & entsperren“, mit drei getrennten,
  unabhängig nutzbaren Funktionen:
  - **Reparieren:** rekonstruiert eine defekte Querverweistabelle bzw.
    einen fehlerhaften Dateiabschluss in einer PDF-Datei, die sich nicht
    mehr öffnen lässt (probiert dafür sowohl pikepdf/qpdf als auch
    PyMuPDF, je nachdem, welche Bibliothek mit dem konkreten Schaden
    zurechtkommt).
  - **Passwort entfernen:** entfernt den Passwortschutz einer Datei, wenn
    das Passwort bereits bekannt ist.
  - **Passwort wiederherstellen:** für ein wirklich vergessenes Passwort
    -- Wörterbuch-Angriff (eigenes Passwort-Log und/oder eine Wortliste)
    oder Brute-Force nach Zeichenart und Länge, mit vorheriger Schätzung
    von Kombinationsanzahl und Dauer sowie einem jederzeit wirksamen
    Abbrechen-Knopf.
- Neues Werkzeug „Passwortschutz“, mit vier getrennten Funktionen, die
  sich eine gemeinsame Verschlüsselungseinstellung (Verfahren RC4/AES,
  Rechte-Passwort, Berechtigungen für Drucken/Kopieren/Bearbeiten)
  teilen:
  - **Einzelne Datei schützen:** ein Passwort zu einer einzelnen PDF
    hinzufügen.
  - **Ordner verschlüsseln:** alle PDF-Dateien in einem Ordner samt
    Unterordnern mit demselben Passwort direkt verschlüsseln.
  - **Nach Liste verschlüsseln:** Dateien anhand einer CSV-Liste
    (Dateipfad;Passwort) jeweils mit ihrem eigenen Passwort verschlüsseln.
  - **Passwort-Log:** merkt sich automatisch, welche Datei mit welchem
    Passwort versehen wurde -- Klartext, nur zur eigenen Ablage, als CSV
    export-/importierbar.
- Passwortfelder haben jetzt überall im Programm einen „anzeigen“-
  Umschalter zwischen verdecktem und Klartext-Passwort.
- „Seiten drehen“ wärmt beim Durchklicken die Vorschau der Nachbarseiten
  im Hintergrund vor -- spürbar flüssigeres Weiterblättern.
- Datei-Dialoge (Öffnen/Speichern/Ordner wählen) merken sich jetzt den
  zuletzt verwendeten Ordner, programmübergreifend.
- Die Spaltenbreiten des Hauptfensters (Werkzeugliste/Dateiliste/
  Werkzeug-Bereich) werden zwischen Programmstarts gemerkt; die
  Trennlinie ist breiter (leichter zu treffen) und lässt sich nicht mehr
  versehentlich auf 0 zusammenziehen.

### Behoben

- Cmd+V (Einfügen) funktionierte in Textfeldern von Dialogen (z. B.
  einer Passwort-Abfrage) nicht -- nur Einfügen per Rechtsklick ging.
  Ursache: ohne ein Bearbeiten-Menü mit den Standard-Tastenkürzeln
  Ausschneiden/Kopieren/Einfügen/Alles auswählen registriert macOS diese
  Kürzel gar nicht erst.
- Nach einem Export über ein werkzeug-eigenes „Als PDF exportieren“
  (PDF erstellen, Seiten drehen, Seiten teilen, Seiten nummerieren)
  dachte das Hauptfenster weiterhin, es gäbe ungespeicherte Änderungen,
  und Cmd+S schrieb nicht in die gerade exportierte Datei, sondern fragte
  erneut nach einem Speicherort. Dasselbe machte „Datei schließen“
  (Cmd+W) unnötig oft nach ungespeicherten Änderungen zurückfragen.
- Cmd+W schloss die Einstellungen und andere Dialogfenster nicht.
- Vorschau-Träge­heit beim Wechsel zwischen Seiten: alle acht Werkzeuge
  mit eigener großer Vorschau (Drehen, Zuschneiden, Schwärzen,
  Seitenmaß, Teilen, Nummerieren, Lesezeichen, Bildbereinigung)
  rendierten bei jedem Seitenwechsel mit, unabhängig davon, welches
  gerade sichtbar war -- bei vielen Seiten spürbar langsam.

## [1.9.1] – 2026-09-11

### Behoben

- Wichtiger Fehler: Werkzeuge mit eigener Vorschau (Seiten zuschneiden,
  Bildbereinigung, Schwärzen, Seiten teilen, Seitenmaß normieren,
  Lesezeichen setzen, Seiten nummerieren, Seiten drehen) aktualisierten
  ihre Vorschau nur bei geänderter Seitenauswahl, nicht beim bloßen
  Wechsel zwischen Werkzeugen. Wer z. B. in „Seiten drehen“ geradezog und
  dann zu „Seiten zuschneiden“ wechselte, sah dort weiterhin die alte,
  schiefe Seite, bis eine andere Seite ausgewählt wurde.

### Hinzugefügt

- Seiten-Vorschau (Miniaturen und alle Werkzeug-Vorschauen) wird jetzt
  zwischengespeichert -- spürbar schnelleres Laden beim Wechseln
  zwischen Werkzeugen und Seiten, besonders bei vielseitigen Dokumenten.
- „Seiten drehen“: Zoom/Verschieben wie bei den anderen Werkzeugen
  (Strg/Cmd+Scrollen, Pinch-Geste), dichteres Referenzraster, jetzt auch
  mit senkrechten Linien (vorher nur waagerecht).
- „Seiten drehen“: die 90°-Schnelldrehung lässt sich jetzt auch per
  Cmd+L (linksherum) und Cmd+R (rechtsherum) auslösen.
- macOS merkt sich jetzt, dass das Programm PDF- und Bilddateien öffnen
  kann (taucht im Finder unter „Öffnen mit“ auf und bleibt dort
  gemerkt) -- unter Windows entsprechend über die Registry (nur für den
  aktuellen Nutzer, ungetestet auf echtem Windows).
- Neuer Menüpunkt „Hilfe → Bedienungsanleitung“ (Cmd+? bzw. F1): öffnet
  die Anleitung in einem eigenen, durchsuchbaren Fenster (Cmd/Strg+F) --
  ohne externen PDF-Betrachter oder Browser, funktioniert identisch auf
  macOS und Windows.
- Logo von Telefonanleitungen.de im Über-Dialog, im Hilfe-Fenster und in
  den PDF-Anleitungen (nicht auf der Website-Fassung, dort ohnehin
  eindeutig).

## [1.9] – 2026-09-11

### Hinzugefügt

- Neues Werkzeug „Leerseiten entfernen“: sucht im gewählten Bereich nach
  wahrscheinlich leeren Seiten (per Tinte-Anteil) -- typisch beim
  automatisierten Scannen mit Einzug (unbedruckte Rückseiten, leere
  Trennblätter). Findet nur Vorschläge mit Häkchen zum Abwählen, löscht
  nichts automatisch.
- Neues Werkzeug „Schwärzen“: beliebig viele Bereiche einer Seite
  dauerhaft unkenntlich machen -- deckend gefüllte Rechtecke, frei mit
  der Maus gezeichnet, verschoben und in der Größe verändert, die beim
  Speichern wirklich in die Bildpixel eingebrannt werden (nicht nur
  optisch überdeckt). Betroffene Seiten werden dafür automatisch
  gerastert, auch wenn sie sonst verlustfrei als Vektorseite exportiert
  würden. Ein „Übertragen“-Knopf kopiert die Rechtecke einer Seite auf
  weitere -- praktisch für wiederkehrende Angaben (z. B. eine
  Aktennummer oben auf jeder Seite). Die Farbe ist in den Einstellungen
  wählbar (Standard: Schwarz).

## [1.8] – 2026-09-11

### Hinzugefügt

- „Datei → Datei schließen“ (Cmd+W bzw. Strg+W): leert die Dateiliste,
  ohne das Programm zu beenden -- fragt nach, falls es ungespeicherte
  Änderungen gibt. Dieselbe Rückfrage erscheint jetzt auch beim Beenden
  des Programms, falls ungespeicherte Änderungen vorliegen (gab es
  bisher gar nicht).
- Per Drag & Drop hinzugefügte Dateien lassen sich jetzt an einer
  bestimmten Stelle in die bereits geöffnete Dateiliste einfügen, statt
  immer nur ans Ende angehängt zu werden -- eine blaue Markierungslinie
  zeigt während des Ziehens, wo genau eingefügt würde.

## [1.7] – 2026-09-10

### Hinzugefügt

- Neues Werkzeug „Lesezeichen setzen“: für Broschüren/Bücher jeder Seite
  optional einen Kapitel- oder Unterkapitel-Titel geben -- wird beim
  Speichern automatisch zu einem Lesezeichen/Inhaltsverzeichnis (Outline)
  in der PDF-Datei. Übersicht aller gesetzten Lesezeichen in
  Seitenreihenfolge, ein Klick springt zur jeweiligen Seite.

## [1.6] – 2026-09-10

### Hinzugefügt

- Neues Werkzeug „Metadaten bearbeiten“: dokumentweite PDF-Metadaten
  (Titel, Autor, Anbieter, Produkt, Version, Releasedatum, Stichwörter)
  -- anders als alle anderen Werkzeuge gilt das fürs gesamte Dokument,
  nicht pro Seite. Wird beim Speichern automatisch übernommen (Titel/
  Autor+Anbieter/Produkt/Version+Datum+Stichwörter fließen in die vier
  PDF-Standardfelder Titel/Autor/Thema/Stichwörter ein), inkl. einer
  Textvorschau. „Speichern unter“ schlägt daraus automatisch einen
  Dateinamen vor (z. B. „Gigaset E290 - Bedienungsanleitung v1.2
  (26-09).pdf“). Neue Einstellungen: Standard-Anbieter (fällt sonst auf
  den zuletzt verwendeten zurück) und Datumsformat fürs Releasedatum.

### Behoben

- „PDF/A beim Export“ (im Werkzeug „PDF verkleinern & PDF/A“) schlug
  bislang immer fehl, da die PDF/A-Kennzeichnung dieselbe Datei, die
  gerade erst geschrieben wurde, direkt wieder überschreiben wollte --
  pikepdf verlangt dafür eine explizite Erlaubnis.

## [1.5] – 2026-09-10

### Hinzugefügt

- Neues Werkzeug „Bildbereinigung“: für gescannte Schwarzweiß-/
  Textvorlagen -- Binarisieren (Schwellwert, auf Wunsch automatisch per
  Otsu-Verfahren vorgeschlagen) und Despeckle (kleine dunkle Flecken/
  Staub entfernen), beide Schritte unabhängig voneinander zuschaltbar,
  mit Live-Vorschau. Binarisierte Seiten lassen sich anschließend in
  „PDF verkleinern & PDF/A“ oft deutlich kleiner komprimieren. Despeckle
  ist bewusst ohne die Abhängigkeit scipy umgesetzt (rein mit numpy), um
  die App schlank zu halten.

## [1.4] – 2026-09-09

### Hinzugefügt

- „Seiten drehen“: neuer Knopf „Schräglage automatisch erkennen“ -- schlägt
  je Seite im gewählten Bereich per Projektionsprofil-Analyse (Textzeilen
  zu horizontalen Bändern verdichten) einen Geraderichtungswinkel vor und
  setzt ihn direkt, weiter von Hand nachjustierbar. Seiten ohne
  zuverlässig erkennbares Zeilenmuster (Fotos, grafiklastige Seiten)
  bleiben unverändert, mit Meldung am Ende. Neue Abhängigkeit: numpy (für
  die Bildanalyse).

## [1.3] – 2026-09-09

### Hinzugefügt

- Neues Werkzeug „Seiten zuschneiden“: Seiten von allen vier Rändern aus
  um ein frei wählbares Maß beschneiden (z. B. einen Lochrandstreifen
  oder Heftrand entfernen) -- anders als „Seitenmaß normieren“ ohne
  Skalierung, mit ziehbaren Linien in der Vorschau (der abgeschnittene
  Bereich wird abgedunkelt dargestellt) und Live-Anzeige der
  Ergebnisgröße inkl. Formatvorschlag.
- Jede Fortschrittsanzeige zeigt jetzt zusätzlich "(N von M)" als Text an,
  nicht nur den Balken.
- Hinweis zu Windows im Über-Dialog, README und allen Anleitungen: die
  Windows-Version wird vom Autor nicht selbst getestet, Fehlerberichte
  bitte an den Autor (Adresse in der PDF-Anleitung).

### Behoben

- Fortschrittsanzeigen ergänzt, wo sie bisher fehlten: „Seitenmaß
  normieren“, „Seiten zusammenfügen“, und beim eigentlichen Teilen bzw.
  automatischen Ausrichten in „Seiten teilen“.
- Der Ladefortschritt zählt jetzt Seiten statt Dateien -- bei einer
  einzelnen vielseitigen Datei (z. B. eine 900-seitige PDF) bewegte sich
  der Balken vorher die ganze Zeit nicht.
- Ein rein deutscher Kommentar (ohne EN-Übersetzung) in `page_list.py`
  ergänzt.

## [1.2.2] – 2026-09-09

### Behoben

- „Öffnen mit …“ im Finder öffnete zwar die App, lud die gewünschte Datei
  aber nicht -- macOS übergibt sie als Apple-Event, nicht als
  Kommandozeilenargument, das wurde bisher gar nicht abgefangen. Betrifft
  jetzt auch den Fall, dass die App schon läuft. Unter Windows wird eine
  per Doppelklick/Dateizuordnung geöffnete Datei ebenfalls verarbeitet.
- „Speichern“ (Cmd+S) fragte immer nach einem Speicherort, selbst wenn
  genau eine bestehende PDF geöffnet wurde -- die App merkte sich nur
  Ziele aus „Speichern unter“. Wird jetzt beim Öffnen einer einzelnen PDF
  ebenfalls als Speicherziel übernommen; kommt eine weitere Datei hinzu,
  fragt „Speichern“ wieder nach, damit nichts versehentlich überschrieben
  wird.

## [1.2.1] – 2026-09-09

### Behoben

- Übersetzungslücke in der Seitenliste: Hinweise wie „→ Ziel 3“ oder
  „horiz. gespiegelt“ blieben auf Englisch immer Deutsch, weil
  `pyside6-lupdate` den Text innerhalb der verwendeten Lambda-Hilfsfunktion
  nicht automatisch erkennen konnte. Fehlende Einträge von Hand ergänzt.
- Windows-Build robuster gemacht: Das Selbst-Update von `pip` schlug unter
  Windows zuverlässig fehl (`pip.exe` kann sich nicht selbst überschreiben,
  während es läuft); jetzt über `python -m pip` aufgerufen.

## [1.2] – 2026-09-09

### Hinzugefügt

- Mehrsprachige Oberfläche: Deutsch (Standard) und Englisch, umstellbar im
  neuen Einstellungen-Dialog (`Bearbeiten → Einstellungen …`). Ein
  Sprachwechsel wirkt sich nach einem Neustart des Programms aus.
- Frei wählbare Maßeinheit (Millimeter/Zoll) für „Seitenmaß normieren“,
  wirkt sich sofort aus. Bewusst nicht an die Systemsprache/-region
  gekoppelt, da bearbeitete PDFs aus jedem Land stammen können.
- „Seitenmaß normieren“ bietet zusätzlich US-Papierformate (Letter, Legal,
  Executive, Tabloid/Ledger) neben den DIN-A-Formaten — beide Formatgruppen
  stehen immer gleichzeitig zur Auswahl, unabhängig von der Maßeinheit.

## [1.1] – 2026-09-09

### Hinzugefügt

- Neues Werkzeug „Seiten zusammenfügen“: mehrere Teile (z. B. A4-Scans
  einer A1-Zeichnung) per Raster-Anordnung zu einer Seite verbinden, frei
  verschiebbar, mit Feindrehung und Randbeschnitt je Teil.
- Neues Werkzeug „Seitenmaß normieren“: Seiten auf ein exaktes DIN-A-Format
  oder freies Maß in mm bringen, inklusive automatischer Erkennung und
  Abschneiden schwarzer Scan-Ränder sowie Größenvorschlag je Seite.

### Geändert

- `build_windows.bat` auf `--onefile` umgestellt (eine einzelne exe statt
  exe + separater `_internal`-Ordner, der sonst leicht für unwichtigen Kram
  gehalten und versehentlich gelöscht wird).

### Behoben

- „Heftseiten teilen“: Der Überbreite-Dialog lief bisher, während die
  Fortschrittsanzeige noch offen war — deren Fenster-Modalität blockierte
  Eingaben für den gleichzeitig geöffneten Dialog. Alle interaktiven
  Abfragen laufen jetzt vollständig vor der Fortschrittsanzeige.
- Über-Dialog: Copyright-Zeile und GPL-Gewährleistungsausschluss ergänzt
  (von der GPL-3.0 für interaktive Programme empfohlen).

## [1.0] – 2026-09-08

### Hinzugefügt

- Erste Veröffentlichung: grafisches Werkzeug zum Nachbearbeiten
  gescannter Dokumente (macOS/Windows) mit den Werkzeugen PDF erstellen,
  Seiten drehen, Seiten teilen, Heftseiten automatisch neu ordnen, Seiten
  nummerieren, PDF in Bilder teilen, PDF verkleinern & PDF/A.
