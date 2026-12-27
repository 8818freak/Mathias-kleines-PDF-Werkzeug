# Mathias' kleines PDF-Werkzeug

[English](README.md) | **Deutsch**

Eine grafische Anwendung zum Nachbearbeiten gescannter Dokumente -- für
macOS und Windows, ohne dass irgendein zusätzliches Programm installiert
werden muss.

Kostenlos bereitgestellt von [Telefonanleitungen.de](https://www.telefonanleitungen.de).

![Screenshot](docs/screenshot.png)

## Ideale Vorlage für OCR

Weil dieses Werkzeug Scans zerstörungsfrei begradigt, schwarze Ränder
abschneidet, vertauschte Broschürenseiten zurücksortiert und Text-/
Strichseiten säubert -- **ohne dabei die native Auflösung der Scans zu
verändern** --, eignet es sich gut als Vorstufe für eine anschließende
Texterkennung (OCR). Seit Version 2.0
ist zusätzlich eine einfache Texterkennung eingebaut (Werkzeug
„Texterkennung (OCR)“) -- sie nutzt die Bordmittel des Betriebssystems:
Apple Vision unter macOS, die Windows-Texterkennung unter Windows, Tesseract
unter Linux, falls installiert. Für anspruchsvolle Vorlagen bleibt eine
spezialisierte Software (z. B. ABBYY FineReader) die bessere Wahl; dieses
Programm liefert dafür sauber ausgerichtetes, korrekt beschnittenes
Bildmaterial in unveränderter Auflösung.

![Seite mit der Maus geraderücken](docs/pdf-werkzeug-drehen.gif)

*Geraderücken mit farbiger Wasserwaage: frei mit der Maus ziehen oder per
Pfeiltasten in 0,1°-Schritten feinjustieren -- die native Auflösung bleibt dabei
unangetastet.*

## Was es kann

Zeigt PDFs in einem eingebauten Betrachter so an, wie sie gespeichert würden
(auch als eigenes Fenster auf einem zweiten Monitor), fügt Seiten aus
verschiedenen Dateien zu einer PDF zusammen, dreht schief gescannte Seiten
gerade, trennt mehrere Seiten aus einem einzelnen Scan, fügt umgekehrt
mehrere Teile (z. B. A4-Scans einer A1-Zeichnung) zu einer großen Seite
zusammen, bringt gescannte Doppelseiten aus gehefteten Broschüren
automatisch in die richtige Lesereihenfolge, ordnet eine
durcheinandergeratene Seitenfolge neu, bringt Seiten auf ein exaktes
DIN-Format oder Maß in mm (inkl. automatischem Abschneiden schwarzer
Scan-Ränder), schwärzt Text und Bilder echt und dauerhaft, druckt
Seitenzahlen und Stempel auf, macht Scans mit der Texterkennung des
Betriebssystems durchsuchbar, macht aus einem gedruckten
Inhaltsverzeichnis Lesezeichen und Links, erfasst Archivangaben (Gerät,
Dokumentart, Version, Sprachen, Ausgabedatum …) und bildet daraus
einheitliche Dateinamen, bearbeitet die Dokumenteigenschaften wie in
Acrobat (auch Verschlüsselung), zerlegt eine PDF in einzelne Bilddateien
und verkleinert die Dateigröße großer Scans deutlich. Alles in
einer einzigen App, ohne Internetverbindung und ohne zusätzliche Software.

![PDF-Betrachter](docs/pdf-werkzeug-betrachter.jpg)

*„PDF-Betrachter“: das erste Werkzeug zeigt die Seiten mit allen Bearbeitungen,
mit Lesezeichenleiste, Zoom und Textsuche (Treffer gelb markiert) -- auf Wunsch
auch in einem eigenen Fenster, das jede Änderung live mitzeichnet.*

![Seitenmaß normieren](docs/pdf-werkzeug-seitenmass.jpg)

*„Seitenmaß normieren“: exaktes DIN-/US-/Freimaß mit automatischer Erkennung und
Abschneiden schwarzer Scan-Ränder.*

![Seiten zusammenfügen](docs/pdf-werkzeug-zusammenfuegen.jpg)

*„Seiten zusammenfügen“: mehrere Teilscans einer großformatigen Vorlage (z. B.
Schaltplan) Kante an Kante zu einer Seite, mit Feindrehung und Randbeschnitt je
Teil.*

![Seiten zerteilen](docs/pdf-werkzeug-teilen.gif)

*„Seiten zerteilen“: Schnittlinien mit der Maus setzen und eine gescannte
Doppelseite in einzelne Seiten trennen -- Spalten und Zeilen ergeben ein
beliebiges Raster.*

## Funktionen

Die Werkzeuge in der Reihenfolge, in der sie im Programm aufgelistet sind
(Befehl-1 bis Befehl-9 springen direkt zu den ersten neun):

- **PDF-Betrachter** (neu in 1.15) -- ein normaler PDF-Betrachter als
  erstes Werkzeug, der die Seiten der gemeinsamen Dateiliste so zeigt, wie
  sie gespeichert würden (inkl. Drehung, Spiegelung, Schwärzungen und
  geplanter Schnittlinien in Rot): Blättern, Seitenzahl-Sprung, Zoom
  (ganze Seite, Seitenbreite, Prozent, Befehl +/-, Befehl+Scrollen,
  Zwei-Finger-Zoom), Lesezeichenleiste und Textsuche mit Markierung der
  Treffer. Zusätzlich als eigenes, nicht-modales Fenster (Ansicht >
  „PDF-Betrachter in eigenem Fenster“, Befehl-Wahl-B), z. B. für einen
  zweiten Monitor -- es bleibt offen und zeichnet jede Bearbeitung live
  nach, während man im Hauptfenster weiterarbeitet. „Mit Liste koppeln“
  hält Betrachter und Dateiliste auf derselben Seite.
  Seit 2.0: einen Bereich mit der Maus markieren und per Rechtsklick
  seinen Text kopieren oder in ein Metadatenfeld übernehmen -- bei Scans
  ohne Textebene wird der Bereich mit der Texterkennung des Systems
  gelesen.
- **PDF erstellen** -- PDF/JPG/BMP/TIF(F) (auch mehrseitige TIFFs) zu einer
  PDF-Datei zusammenfügen. Auch nur markierte Seiten als eigene, neue Datei
  entnehmen (kopiert oder verschoben). Beim Speichern einer geöffneten PDF
  bleiben Lesezeichen, Seitenbeschriftungen und Dokumenteigenschaften
  erhalten.
- **Seiten drehen** -- frei mit der Maus gerade ziehen, oder 90°/180°,
  Spiegeln, „abwechselnd drehen“ für gescannte Doppelseiten; Schräglage
  lässt sich auch automatisch per Textzeilen-Erkennung vorschlagen, seit
  2.0 auch die Ausrichtung (auf dem Kopf/quer; leere Seiten nach den
  Nachbarseiten, Vorschlag mit Rückfrage). Die
  Farbe der Referenzlinien (Wasserwaage) ist frei wählbar -- praktisch bei
  farbigen Vorlagen, auf denen die Standardfarbe schlecht zu erkennen ist.
- **Seiten zerteilen** -- beliebiges Raster aus Zeilen × Spalten, Schnittlinien
  mit der Maus ziehen, automatische Ausrichtung auf ruhige Bildbereiche.
  Neu in 2.0: **Ausschießen** -- jedem Teilstück eines ausgeschossenen
  Blattes seine logische Seitenzahl geben, als Vorlage speichern,
  Lesereihenfolge prüfen und alle Blätter in einem Rutsch teilen und
  einsortieren.
- **Heftseiten teilen und neu sortieren** -- gescannte Doppelseiten aus
  gehefteten Broschüren automatisch in die richtige Reihenfolge bringen
  (inkl. überbreiter Umschlag-/Aufklappseiten).
- **Seiten zusammenfügen** -- mehrere Teile (z. B. A4-Scans einer großen
  Zeichnung) zu einer Seite verbinden: Raster-Anordnung, frei verschiebbar,
  Feindrehung und Randbeschnitt je Teil.
- **Seiten zuschneiden** -- Seiten von allen vier Rändern aus um ein frei
  wählbares Maß beschneiden (z. B. einen Lochrandstreifen oder Heftrand
  entfernen), mit ziehbaren Linien in der Vorschau und Live-Anzeige der
  Ergebnisgröße inkl. Formatvorschlag. Neu in 2.0: **Ränder automatisch
  erkennen** -- trennt das Motiv vom schwarzen, weißen oder gemischten
  Scannerhintergrund, mit Sicherheitsabstand 0--3 mm, als Vorschlag in den
  Randfeldern, auf Wunsch mit Geraderücken der Schieflage und je Seite
  einzeln.
- **Seitenreihenfolge ändern** -- eine durcheinandergeratene Seitenfolge per
  Zielnummer neu anordnen, plus automatische Sortierung nach Aufnahmedatum.
  Dazu ein Dialog, der Dateien auf der Platte durchlaufend umbenennt
  (sortiert nach Datum oder Name), auf Wunsch mit angehängtem Datum
  (Erstellungs-/Aufnahmedatum, Änderungsdatum oder -- neu in 2.0 -- das
  älteste Erstellungsdatum der PDF) in frei wählbarem Format, oder -- neu
  in 2.0 -- benannt per **Namensbaukasten** aus den Archivangaben jeder
  PDF; mit Live-Vorschau, die Zeitstempel der Dateien bleiben unverändert.
- **Seiten benennen** -- vergibt PDF-native Seitenbeschriftungen (wie in
  Acrobats Seiten-Navigator), unabhängig von der tatsächlichen
  Blattreihenfolge -- z. B. Umschlagseiten in römischen Ziffern vor und
  nach einem in arabischen Ziffern durchnummerierten Buchblock.
- **Seitenzahlen und Stempel** (neu in 2.0) -- per Klick in die Vorschau
  eine Seitenzahl oder einen Stempeltext („12“, „Seite 12“, „- 12 -“,
  „Seite 12 von 40“, römisch, eigener Text mit Platzhaltern) auf einen
  Seitenbereich drucken; Schrift, Größe, Farbe, Startnummer, gerade Seiten
  gespiegelt. Wird als echter, durchsuchbarer Vektortext geschrieben.
- **Bildbereinigung** -- für gescannte Schwarzweiß-/Textvorlagen:
  Binarisieren (Schwellwert, auf Wunsch automatisch per Otsu-Verfahren
  vorgeschlagen) und Despeckle (kleine dunkle Flecken/Staub entfernen),
  beide Schritte unabhängig voneinander zuschaltbar, mit Live-Vorschau.
- **Seiten entfernen** -- markierte Seiten manuell sofort löschen, oder
  automatisch nach wahrscheinlich leeren Seiten suchen lassen (typisch bei
  automatisiertem Scannen mit Einzug), als Vorschläge zum Abwählen statt
  automatisch zu löschen.
- **Seitenmaß normieren** -- Seiten auf ein exaktes DIN-A-Format, ein
  US-Format (Letter, Legal, …) oder ein freies Maß bringen (Millimeter
  oder Zoll, umstellbar in den Einstellungen); schwarze Scan-Ränder werden
  dabei automatisch erkannt und abgeschnitten, inkl. Größenvorschlag je
  Seite. Automatik-Modus: erkennt das naheliegendste Format je Seite
  automatisch und normiert jede Seite darauf -- praktisch für Dokumente
  mit z. B. einem A3-Deckblatt vor A4-Innenseiten, in einem Durchgang.
- **Lesezeichen setzen** -- für Broschüren/Bücher jeder Seite optional
  einen Kapitel- oder Unterkapitel-Titel geben, wird beim Speichern
  automatisch zu einem Lesezeichen/Inhaltsverzeichnis in der PDF-Datei.
- **Texterkennung (OCR)** (neu in 2.0) -- legt mit den Bordmitteln des
  Betriebssystems (macOS Apple Vision, Windows-Texterkennung, unter Linux
  Tesseract, falls installiert) eine unsichtbare Textebene auf gescannte
  Seiten, damit sie durchsuchbar und kopierbar werden. Seiten mit
  sichtbarem Text werden übersprungen.
- **Verzeichniseditor** (neu in 2.0) -- erkennt gedruckte
  Inhaltsverzeichnisse (auch auf reinen Scans per Texterkennung), ordnet
  die gedruckten Seitenzahlen den PDF-Seiten zu und erzeugt daraus
  Lesezeichen und/oder klickbare Links auf den Verzeichnisseiten; alle
  Einträge in einer Tabelle bearbeitbar.
- **Text und Bilder Schwärzen** -- beliebig viele Bereiche einer Seite
  dauerhaft unkenntlich machen (frei gezeichnete, verschiebbare
  Rechtecke), mit wählbarer Farbe und einem Knopf zum Übertragen auf
  weitere Seiten. Seit 1.15 echte PDF-Schwärzung: Text unter den
  Rechtecken wird aus der Datei gelöscht, Bildpixel darunter werden
  überschrieben, der Rest der Seite bleibt Text/Vektor und damit
  durchsuchbar; lässt sich etwas nicht sicher entfernen (oder ist die
  Seite frei gedreht/gespiegelt), wird die Seite zur Sicherheit gerastert.
  Reste des ungeschwärzten Originalbildes werden aus der Datei entfernt.
- **PDF in Bilder und PDFs zerteilen** -- als einzelne durchnummerierte
  Bild- oder PDF-Dateien oder als eine mehrseitige TIFF-Datei exportieren.
  Auch nur markierte Seiten als eigene, weiterhin mehrseitige PDF-Datei
  entnehmen (kopiert oder verschoben), statt sie in Einzelseiten zu
  zerlegen.
- **PDF verkleinern & PDF/A** -- Dateigröße durch JPEG-Kodierung deutlich
  verringern (erkennt bereits effizient komprimierte Schwarzweißseiten und
  lässt sie unverändert), verlustfreie Struktur-Komprimierung, sowie
  PDF/A-2b-Kennzeichnung für die Archivierung. Jede der drei Funktionen
  auch als Stapel-Variante für mehrere, komplett eigenständige Dateien auf
  einmal.
- **Verlustfrei verkleinern (JBIG2)** (neu in 2.1) -- macht vorhandene
  PDF-Dateien ohne jeden Qualitätsverlust kleiner: Schwarzweiß-Scans
  (CCITT, Flate/LZW mit 1 Bit je Pixel) werden bitgenau nach JBIG2
  umgepackt -- ausschließlich im verlustfreien Verfahren „generic region“,
  nie im Symbol-/Textmodus mit Zeichen-Mustererkennung. Jedes Bild wird
  nachgeprüft (Pixel für Pixel), JPEG/Farbe/Grau bleiben unberührt, das
  Ergebnis wird nur übernommen, wenn die Datei kleiner wird. Für eine Datei
  oder ganze Ordner (mit Unterordnern), Ausgabe in einen Zielordner oder
  Originale ersetzen mit Sicherung, Abschlussbericht als Tabelle und TSV.
  Braucht das freie Programm jbig2enc (siehe Systemvoraussetzungen).
- **Textschicht übertragen** (neu in 2.1) -- legt den unsichtbaren Text
  einer OCR-Fassung (z. B. ABBYY FineReader) auf die unveränderten Seiten
  des Original-Scans; die Seitenbilder bleiben Byte für Byte erhalten. Für
  ein Dateipaar oder zwei Ordner (Zuordnung über gleichen Dateinamen);
  gedrehte Seiten werden übersprungen und gemeldet, vorhandener Text wird
  nicht gedoppelt.
- **PDF reparieren & entsperren** -- drei getrennte Funktionen: eine
  beschädigte PDF-Datei reparieren, die sich nicht mehr öffnen lässt
  (mehrere Verfahren nacheinander, jedes Ergebnis streng geprüft, ehrliche
  Meldung, was gerettet wurde);
  den Passwortschutz einer Datei entfernen, wenn das Passwort bekannt
  ist; oder ein vergessenes Passwort wiederherstellen (Wörterbuch-Angriff
  oder Brute-Force nach Zeichenart und Länge, mit Zeitschätzung und
  Abbrechen-Knopf).
- **Passwortschutz** -- vier getrennte Funktionen mit gemeinsamen
  Verschlüsselungseinstellungen (RC4/AES, Rechte-Passwort,
  Berechtigungen): eine einzelne Datei schützen, einen ganzen Ordner
  samt Unterordnern verschlüsseln, Dateien nach einer CSV-Liste
  verschlüsseln, sowie ein exportierbares Log der vergebenen Passwörter.
- **Metadaten bearbeiten** -- dokumentweite PDF-Metadaten (Titel, Autor,
  Anbieter, Stichwörter) statt pro Seite, und seit 2.0 die
  **Archivangaben** Gerät, übergeordnetes Produkt und Erweiterung (je mit
  eigener Version, alles freiwillig), Dokumentart,
  Sprache(n) (aus der Textebene erkennbar), Ausgabedatum (auf Wunsch das
  älteste Datum aus der PDF), Ausgabestand, Hersteller und Vertriebsmarke
  -- gespeichert im Info-Wörterbuch und im XMP. Sie
  sind die Bausteine des **Namensbaukastens**, der beim „Speichern unter“
  den Dateinamen zusammensetzt (z. B.
  `Tiptel 195 Bedienungsanleitung V 2.1 DE EN 1998-05.pdf` mit der
  eingebauten Voreinstellung „Telefonanleitungen-Archiv“); mehrere
  benannte Voreinstellungen, frei wählbares Datumsformat, abschaltbar.
- **Dokumenteigenschaften** (neu in 1.15) -- alles, was Acrobat unter
  Datei > Dokumenteigenschaften (Befehl-D) zeigt, in denselben Reitern
  ansehen und bearbeiten: Beschreibung (Titel, Autor, Thema, Stichwörter,
  Erstellungs-/Änderungsdatum, Anwendung, dazu PDF-Version, Seitengröße,
  Dateigröße u. a.), Sicherheit (Verschlüsselung und Rechte), Schriften,
  Ansicht beim Öffnen (Navigationsregisterkarte, Seitenlayout inkl.
  Doppelseiten mit/ohne einzelne Startseite, Vergrößerung, Startseite,
  Fensteroptionen; beim Zusammenfügen gelten die Werte der ersten Datei,
  der eigene Betrachter folgt dem Seitenlayout), Benutzerdefiniert (eigene
  Info-Felder) und Erweitert (Sprache, Basis-URL, Leserichtung, schnelle
  Webanzeige/linearisiert, Druckvorgaben: Seitenanpassung, Duplex,
  Papierquelle, Exemplare). Seit 2.0 ist der Reiter Sicherheit
  bearbeitbar: beim Speichern verschlüsseln (Verfahren, Öffnungs- und
  Rechte-Passwort, Rechte) oder die Verschlüsselung entfernen. Auch über
  das Datei-Menü bzw. Befehl-D
  (Strg-D) erreichbar; die XMP-Metadaten werden synchron gehalten, beim
  Öffnen einer einzelnen PDF werden ihre Angaben übernommen.

![Metadaten bearbeiten mit Archivangaben](docs/pdf-werkzeug-archivangaben.jpg)

*„Metadaten bearbeiten“: die Archivangaben und der daraus gebildete Dateiname.*

![Namensbaukasten](docs/pdf-werkzeug-namensbaukasten.jpg)

*Der Namensbaukasten vor „Speichern unter“: Namensteile wählen, per Ziffer
ordnen, Vorsatz und Trenner je Teil, benannte Voreinstellungen.*

![Seitenzahlen und Stempel](docs/pdf-werkzeug-stempel.jpg)

*„Seitenzahlen und Stempel“: dorthin klicken, wo die Zahl stehen soll.*

![Texterkennung](docs/pdf-werkzeug-texterkennung.jpg)

*„Texterkennung (OCR)“ mit den Bordmitteln des Betriebssystems.*

![Verzeichniseditor](docs/pdf-werkzeug-verzeichnis.jpg)

*„Verzeichniseditor“: aus einem gedruckten Inhaltsverzeichnis werden
Lesezeichen und Links.*

![Zuschneiden mit automatischer Randerkennung](docs/pdf-werkzeug-zuschneiden-autorand.jpg)

*„Seiten zuschneiden“ mit „Ränder automatisch erkennen“ bei einem Scan mit
dunklem Scannerhintergrund.*

![Dokumenteigenschaften](docs/pdf-werkzeug-dokumenteigenschaften.jpg)

*„Dokumenteigenschaften“: dieselben Reiter wie Acrobats Befehl-D-Dialog, zum
Ansehen und Bearbeiten.*

![Heftseiten teilen und neu sortieren](docs/pdf-werkzeug-heftseiten.gif)

*„Heftseiten teilen und neu sortieren“: aus den Doppelseiten-Scans eines
Sattelhefts werden mit einem Klick die Einzelseiten in der richtigen
Lesereihenfolge -- automatisch, ohne manuelles Ziehen.*

![Dateien umbenennen mit Datum](docs/pdf-werkzeug-umbenennen-datum.jpg)

*Dateien auf der Platte umbenennen, mit angehängtem Datum „ JJ-MM“ und
Live-Vorschau.*

Alle Werkzeuge arbeiten auf derselben gemeinsamen Dateiliste -- einmal
laden, mit mehreren Werkzeugen nacheinander bearbeiten, ohne zwischendurch
exportieren zu müssen. Seiten lassen sich in der Übersicht auch direkt mit
der Maus neu anordnen (oder über „Reihenfolge umkehren“ im
Bearbeiten-Menü), dazu: natives Menü mit Datei schließen/Speichern/
Speichern unter/Rückgängig/Wiederholen (fragt bei ungespeicherten
Änderungen nach), Drag & Drop an eine bestimmte Stelle in der Dateiliste
für neue Dateien, eine durchsuchbare Bedienungsanleitung im Programm
selbst (Hilfe-Menü bzw. Befehl-?/F1), Fortschrittsanzeigen bei allen
längeren Vorgängen. macOS merkt sich außerdem, dass das Programm PDF- und
Bilddateien öffnen kann (Finder-Menü „Öffnen mit“) -- unter Windows
entsprechend über die Registry.

In allen Werkzeugen ist die gerade bearbeitete Seite in der Dateiliste
deutlich markiert (oranger Rahmen, Eckdreieck, fette Schrift), und die
Markierung bleibt nach „Anwenden“ und Rückgängig erhalten. Nach dem
Bearbeiten einer Seite springt die Liste auf Wunsch selbst weiter -- je
Werkzeug zur nächsten, zur vorigen oder zur nächsten markierten Seite oder
gar nicht (Einstellungen). Erfolgs- und Infomeldungen erscheinen als kurze
Einblendung unten im Fenster statt als Meldungsfenster zum Wegklicken.
Alle vergrößerbaren Ansichten können Zwei-Finger-Zoom auf dem Trackpad.
Getaggte PDFs (Barrierefreiheits-Struktur) behalten beim Speichern ihre
Struktur für unverändert übernommene Seiten.

Tastenkürzel im Überblick -- alle stehen sichtbar in den Menüs; wo Adobe
Acrobat (Mac) für dieselbe Funktion ein Kürzel hat oder hatte, wird dieses
verwendet; jedes Werkzeug hat eins (eigene mit Befehl-Wahl + Anfangsbuchstabe,
wo Acrobat 4 bis DC keins hatte). Unter Windows gilt Strg statt Befehl und
Alt statt Wahl:

| Funktion | Mac | Windows | Herkunft |
|---|---|---|---|
| Dateien öffnen | ⌘O | Strg+O | System-Standard |
| Datei schließen | ⌘W | Strg+W | System-Standard |
| Speichern / Speichern unter | ⌘S / ⇧⌘S | Strg+S / Strg+Umschalt+S | System-Standard |
| Rückgängig / Wiederholen | ⌘Z / ⇧⌘Z | Strg+Z / Strg+Y | System-Standard |
| Markierte Seiten entfernen | ⌫ / ⌦ | Rücktaste / Entf | eigenes |
| Einstellungen | ⌘, | Strg+, | System-Standard |
| Werkzeugliste ein/aus | ⌥⌘L | Strg+Alt+L | eigenes |
| Betrachter in eigenem Fenster | ⌥⌘B | Strg+Alt+B | eigenes |
| Vergrößern / Verkleinern | ⌘+ (⌘=) / ⌘- | Strg++ / Strg+- | Acrobat |
| Ganze Seite | ⌘0 | Strg+0 | Acrobat |
| Suchen (im Betrachter) | ⌘F | Strg+F | Acrobat |
| Weitersuchen / Rückwärts suchen | ⌘G / ⇧⌘G | Strg+G / Strg+Umschalt+G | Acrobat |
| Gehe zu Seite | ⇧⌘N | Strg+Umschalt+N | Acrobat |
| Nächste / vorige Seite | ⌘Bild ab / ⌘Bild auf | Strg+Bild ab / Strg+Bild auf | Acrobat |
| Erste / letzte Seite | ⇧⌘↑ / ⇧⌘↓ | Strg+Umschalt+↑ / ↓ | Acrobat |
| Vollbild ein/aus | ⌃⌘F | F11 | System-Standard (Acrobats ⌘L ist hier „links drehen“) |
| Seiten einfügen (hinter der aktuellen Seite) | ⇧⌘I | Strg+Umschalt+I | Acrobat („Dateien einfügen“) |
| Seiten löschen (markierte) | ⇧⌘D | Strg+Umschalt+D | Acrobat |
| Werkzeug: PDF-Betrachter | ⌘1 | Strg+1 | eigenes (Acrobat hat kein Betrachter-Werkzeug; Acrobats ⌘1 = Originalgröße) |
| Werkzeug: PDF erstellen | ⌘2 | Strg+2 | eigenes (Acrobat „Dateien kombinieren“/„PDF erstellen“: kein Kürzel) |
| Werkzeug: Seiten drehen | ⇧⌘R, ⌘3 | Strg+Umschalt+R, Strg+3 | Acrobat bis XI („Seiten drehen“) |
| Werkzeug: Seiten zerteilen | ⌘4 | Strg+4 | eigenes (Acrobat „Dokument teilen“/„Seiten extrahieren“: kein Kürzel) |
| Werkzeug: Heftseiten teilen und neu sortieren | ⌘5 | Strg+5 | eigenes (keine Acrobat-Entsprechung) |
| Werkzeug: Seiten zusammenfügen | ⌘6 | Strg+6 | eigenes (Acrobat „Dateien kombinieren“: kein Kürzel) |
| Werkzeug: Seiten zuschneiden | ⇧⌘T, ⌘7 | Strg+Umschalt+T, Strg+7 | Acrobat bis XI („Seiten beschneiden“; ab DC dort „Leere Seite einfügen“) |
| Werkzeug: Seitenreihenfolge ändern | ⌘8 | Strg+8 | eigenes (Acrobat „Seiten verwalten“: kein Kürzel) |
| Werkzeug: Seiten benennen | ⌘9 | Strg+9 | eigenes (Acrobat „Seitenbeschriftung“: kein Kürzel) |
| Werkzeug: Seitenzahlen und Stempel | ⌥⌘Z | Strg+Alt+Z | eigenes, Z = Zahlen (Acrobat „Kopf- und Fußzeile“/„Bates“: kein Kürzel) |
| Werkzeug: Bildbereinigung | ⌥⌘G | Strg+Alt+G | eigenes, G = Grafik (keine Acrobat-Entsprechung) |
| Werkzeug: Seiten entfernen | ⌥⌘X | Strg+Alt+X | eigenes (Acrobats ⇧⌘D löscht hier direkt die markierten Seiten, Menü Dokument) |
| Werkzeug: Seitenmaß normieren | ⌥⌘N | Strg+Alt+N | eigenes, N = Normieren (keine Acrobat-Entsprechung) |
| Werkzeug: Lesezeichen setzen | ⌘B | Strg+B | Acrobat („Neues Lesezeichen“, alle Versionen) |
| Werkzeug: Texterkennung (OCR) | ⌥⌘O | Strg+Alt+O | eigenes, O = OCR (Acrobat „Text erkennen“: kein Kürzel) |
| Werkzeug: Verzeichniseditor | ⌥⌘V | Strg+Alt+V | eigenes, V = Verzeichnis (keine Acrobat-Entsprechung) |
| Werkzeug: Text und Bilder Schwärzen | ⌥⌘S | Strg+Alt+S | eigenes, S = Schwärzen (Acrobat „Schwärzen“: kein Kürzel) |
| Werkzeug: PDF in Bilder und PDFs zerteilen | ⌥⌘J | Strg+Alt+J | eigenes, J = JPEG (Acrobat „PDF exportieren“: kein Kürzel) |
| Werkzeug: PDF verkleinern & PDF/A | ⌥⌘K | Strg+Alt+K | eigenes, K = kleiner (Acrobat „PDF optimieren“/„Verkleinern“: kein Kürzel) |
| Werkzeug: Verlustfrei verkleinern (JBIG2) | ⌥⌘U | Strg+Alt+U | eigenes, U = umpacken (keine Acrobat-Entsprechung) |
| Werkzeug: Textschicht übertragen | ⌥⌘T | Strg+Alt+T | eigenes, T = Text (keine Acrobat-Entsprechung) |
| Werkzeug: PDF reparieren & entsperren | ⌥⌘R | Strg+Alt+R | eigenes, R = Reparieren (keine Acrobat-Entsprechung) |
| Werkzeug: Passwortschutz | ⌥⌘P | Strg+Alt+P | eigenes, P = Passwort (Acrobat „Schützen“/„Sicherheit“: kein Kürzel) |
| Werkzeug: Metadaten bearbeiten | ⌥⌘I | Strg+Alt+I | eigenes, I = Info (in Acrobat Teil von ⌘D Dokumenteigenschaften) |
| Werkzeug: Dokumenteigenschaften | ⌘D | Strg+D | Acrobat (alle Versionen; auch im Menü Datei) |
| Nächstes / vorheriges Werkzeug | ⌥⌘↓ / ⌥⌘↑ (zusätzlich ⌘] / ⌘[) | Strg+Tab / Strg+Umschalt+Tab | eigenes |
| Im Drehen-Werkzeug: links / rechts drehen | ⌘L / ⌘R | Strg+L / Strg+R | eigenes |
| Bedienungsanleitung | ⌘? | F1 | System-Standard |

Die Oberfläche ist auf Deutsch und Englisch verfügbar (in den
Einstellungen umstellbar, Deutsch bleibt die Voreinstellung), dazu eine
frei wählbare Maßeinheit (mm/Zoll) für „Seitenmaß normieren“ -- beides
absichtlich nicht an die Systemsprache gekoppelt, da bearbeitete PDFs aus
jedem Land stammen können.

## Systemvoraussetzungen

- **macOS** 11 (Big Sur) oder neuer, 64-Bit (Apple Silicon oder Intel).
- **Windows** 10 (64-Bit) oder neuer.
- **Linux**: keine vorgefertigte Version, aber da die App reines Python +
  PySide6 ist, läuft/baut sie auch dort -- siehe „Selbst bauen“ unten.
- Ca. 250 MB freier Speicherplatz für die App, zusätzlich freier Platz für
  Zwischendateien während der Bearbeitung (grob das 2--3fache der Größe
  der bearbeiteten PDF-Dateien).
- Keine Internetverbindung nötig (optional zuschaltbare Update-Prüfung
  ausgenommen, siehe unten -- standardmäßig aus), nichts selbst zu
  installieren: die fertige App/exe bringt Python und alle Bibliotheken
  (siehe [Technik](#technik) unten) bereits fest eingebaut mit --
  eigenständig lauffähig, ohne dass auf dem Zielrechner vorher Python oder
  externe Programme wie ImageMagick/Ghostscript vorhanden sein müssen.
- Die Texterkennung nutzt, was das Betriebssystem mitbringt: Apple Vision
  unter macOS, die Windows-Texterkennung unter Windows (für jede Sprache
  muss in den Windows-Einstellungen ein OCR-Sprachpaket installiert sein),
  unter Linux das Programm `tesseract`, falls installiert (z. B.
  `sudo apt install tesseract-ocr tesseract-ocr-deu`) -- ohne es geht
  alles andere, nur die Texterkennung nicht.
- „Verlustfrei verkleinern (JBIG2)“ braucht für das Umpacken nach JBIG2 das
  freie Programm [jbig2enc](https://github.com/agl/jbig2enc) (Apache-2.0).
  Den fertigen Fassungen für macOS und Windows liegt es bei. Beim Start aus
  dem Quelltext: macOS `brew install jbig2enc`, Linux z. B.
  `sudo apt install jbig2enc` bzw. aus dem Quelltext, Windows `jbig2.exe`
  in den Programmordner legen. Ohne es wird nur die Struktur verlustfrei
  komprimiert.
- Optionale Update-Prüfung (standardmäßig **aus**): einmal beim
  Programmstart eine einzelne, anonyme Anfrage an GitHub, ob eine
  neuere Version vorliegt -- ein-/ausschaltbar in den Einstellungen,
  zusätzlich jederzeit manuell auslösbar über das Menü „Nach Updates
  suchen …“ im Anwendungsmenü.

## Hinweis zu Windows

Entwickelt und getestet wird ausschließlich auf macOS -- die Windows-Version
wird nicht selbst getestet, funktioniert aber hoffentlich fehlerfrei. Bei
Fehlern bitte mit einer genauen, nachvollziehbaren Beschreibung als [Issue auf GitHub](https://github.com/8818freak/Mathias-kleines-PDF-Werkzeug/issues)
melden oder an die Adresse in der PDF-Bedienungsanleitung schreiben, dann wird so schnell wie möglich korrigiert.

## Installation

### Vorgefertigte Version

Siehe [Releases](../../releases) für eine fertige macOS-App (.dmg) bzw.
Windows-exe, falls vorhanden. Empfohlen für alle, die einfach nur die App
benutzen möchten, ohne sich um Python o. ä. zu kümmern -- alles ist
bereits enthalten (siehe Systemvoraussetzungen oben). Die fertigen
Programmversionen und die Anleitungen als PDF gibt es außerdem im
[Downloadbereich von Telefonanleitungen.de](https://www.telefonanleitungen.de/downloads/Verschiedenes/Mathias%20kleines%20PDF-Werkzeug)
(nach Anmeldung).

### Über PyPI

Alternative für alle mit vorhandener Python-Installation, die einen
kleineren Download bevorzugen (die vorgefertigte App bringt Python und
alle Bibliotheken gebündelt mit, ein pip-Install lädt stattdessen nur die
Pakete, die nicht schon vorhanden sind):

```bash
pip install pdfkrams
pdfkrams
```

### Selbst bauen

Voraussetzung: Python 3.11--3.13 (entwickelt/gebaut mit 3.12).

```bash
git clone <URL dieses Repositories>
cd app
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pdfkrams.main
```

Unter Linux genügt (mit installiertem Python 3) schon dieser letzte Befehl,
`python -m pdfkrams.main`, ohne weiteres um die App direkt zu starten --
alle Abhängigkeiten gibt es als fertige Wheels für Linux auf PyPI.

Eine eigenständige App/exe/Binary bauen -- unter macOS `./build_mac.sh`,
unter Windows `build_windows.bat` per Doppelklick, unter Linux
`./build_linux.sh` ausführen. Alle drei installieren die Abhängigkeiten
automatisch in eine eigene virtuelle Umgebung und bauen dann mit
[PyInstaller](https://pyinstaller.org/). (Die Linux-Variante wird nicht
selbst getestet, siehe Skript-Kommentar für Details.)

## Dokumentation

Eine ausführliche, durchsuchbare Bedienungsanleitung ist direkt in der App
eingebaut (Menü „Hilfe“ bzw. Befehl-?/F1). Online zusätzlich hier:

- **Produktseite:** <https://www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug>
- **Anleitung (online):** <https://www.telefonanleitungen.de/mathias-kleines-pdf-werkzeug-anleitung>
- **Downloadbereich mit den Anleitungen als PDF (Deutsch und Englisch)
  und den fertigen Programmversionen** (nach Anmeldung):
  <https://www.telefonanleitungen.de/downloads/Verschiedenes/Mathias%20kleines%20PDF-Werkzeug>

Alle Änderungen je Version stehen im [Änderungsprotokoll](CHANGELOG.md)
([English](CHANGELOG.en.md)).

## Technik

- [PySide6](https://pypi.org/project/PySide6/) (Qt für Python) -- Oberfläche
- [PyMuPDF](https://pypi.org/project/pymupdf/) -- PDF lesen/schreiben/rendern, Schwärzung
- [Pillow](https://pypi.org/project/pillow/) -- Bildverarbeitung inkl. TIFF
- [pikepdf](https://pypi.org/project/pikepdf/) -- PDF/A-Metadaten, Dokumenteigenschaften, XMP
- [numpy](https://pypi.org/project/numpy/) -- Bildanalyse (Schräglagenerkennung, Bildbereinigung, Randerkennung)
- [pyobjc](https://pypi.org/project/pyobjc/) (`pyobjc-framework-Vision` u. a., nur macOS) -- Texterkennung über Apple Vision
- [PyWinRT](https://pypi.org/project/winrt-runtime/) (Pakete `winrt-*`, nur Windows) -- Texterkennung über die Windows-Texterkennung

Bewusst ohne jede externe Kommandozeilen-Abhängigkeit (kein ImageMagick,
kein Ghostscript; einzige Ausnahme ist ein optionales, bereits
installiertes Tesseract unter Linux) -- alles reine Python-Bibliotheken, damit sich eine
vollständig eigenständige App/exe bauen lässt.

## Lizenz

[GNU General Public License v3.0](LICENSE)

Die mitgelieferten Bibliotheken stehen unter ihren eigenen Lizenzen --
insbesondere **PyMuPDF (AGPL-3.0)** und **PySide6/Qt (LGPL-3.0)**, dazu
pikepdf/certifi (MPL-2.0), Pillow (HPND) und NumPy (BSD). Alle sind mit der
GPLv3 kombinierbar; Einzelheiten und die geforderten Hinweise stehen in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
