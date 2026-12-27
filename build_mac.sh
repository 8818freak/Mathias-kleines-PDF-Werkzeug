#!/bin/bash
# DE: Signier-Identitaet (selbstsigniert, Anmelde-Schluesselbund), siehe unten.
# EN: Signing identity (self-signed, login keychain), see below.
SIGN_ID="8818freak Codesign"
# DE: Baut die eigenstaendige macOS-App "Mathias kleines PDF-Werkzeug.app" samt
#     .dmg zum Weitergeben. Einmal im Terminal ausfuehren:
#         chmod +x build_mac.sh && ./build_mac.sh
#     Kein Python wird auf dem Zielrechner benoetigt, die App ist vollstaendig
#     eigenstaendig. Der interne Name ist bewusst OHNE Apostroph (siehe
#     build_windows.bat fuer den Hintergrund) -- der Fenstertitel/Ueber-Dialog
#     im Programm selbst zeigt weiterhin ganz normal "Mathias' kleines
#     PDF-Werkzeug" mit Apostroph.
#
# EN: Builds the standalone macOS app "Mathias kleines PDF-Werkzeug.app"
#     plus a .dmg for sharing. Run once from the terminal:
#         chmod +x build_mac.sh && ./build_mac.sh
#     No Python is needed on the target machine, the app is fully
#     self-contained. The internal name deliberately has NO apostrophe (see
#     build_windows.bat for why) -- the program's own window title/About
#     dialog still shows the normal "Mathias' kleines PDF-Werkzeug" with the
#     apostrophe.

set -euo pipefail
cd "$(dirname "$0")"

APPNAME="Mathias kleines PDF-Werkzeug"

echo "Lege virtuelle Umgebung an ..."
python3 -m venv .venv
# DE: Alles ueber "python -m ..." aufrufen statt ueber pip/pyinstaller-
#     Startskripte -- deren Startzeile (#!) enthaelt den absoluten Pfad
#     zum Zeitpunkt der Installation und bricht, sobald der Projektordner
#     verschoben wird (so geschehen beim Umzug nach ~/Softwareentwicklung).
# EN: Call everything via "python -m ..." instead of the pip/pyinstaller
#     launcher scripts -- their shebang line holds the absolute path at
#     install time and breaks as soon as the project folder is moved (as
#     happened when moving to ~/Softwareentwicklung).
PY="$(pwd)/.venv/bin/python"

echo
echo "Installiere Abhaengigkeiten ..."
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r requirements.txt
"$PY" -m pip install pyinstaller

echo
echo "Erzeuge .spec-Datei ..."
# DE: Erst nur die .spec-Datei erzeugen (nicht direkt bauen), damit wir
#     CFBundleDocumentTypes ergaenzen koennen -- dafuer gibt es keine
#     PyInstaller-Kommandozeilenoption, nur den info_plist-Parameter im
#     BUNDLE()-Aufruf der .spec-Datei. Damit merkt sich macOS, dass diese
#     App PDF- und Bilddateien oeffnen kann (taucht in "Öffnen mit" auf
#     und bleibt dort gemerkt) -- LSHandlerRank "Alternate" beansprucht
#     dabei NICHT automatisch die Standard-App-Rolle, das bleibt eine
#     bewusste Entscheidung des Nutzers in den Finder-Einstellungen.
# EN: First only generate the .spec file (don't build directly yet), so
#     we can add CFBundleDocumentTypes -- there's no PyInstaller
#     command-line option for that, only the info_plist parameter in the
#     .spec file's BUNDLE() call. This makes macOS remember that this
#     app can open PDF and image files (shows up in "Open With" and
#     stays remembered there) -- LSHandlerRank "Alternate" deliberately
#     does NOT claim the default-app role automatically, that stays the
#     user's own choice in Finder's settings.
# DE: Texterkennung (core/ocr.py) nutzt Apple Vision ueber pyobjc -- dessen
#     Framework-Module laden sich teils dynamisch nach, daher ausdruecklich
#     mitnehmen (sonst "Texterkennung nicht verfuegbar" in der fertigen App).
# EN: Text recognition (core/ocr.py) uses Apple Vision via pyobjc -- its
#     framework modules partly load lazily, so include them explicitly
#     (otherwise "text recognition unavailable" in the finished app).
# DE: Eigenes Programmsymbol (symbol/symbol_erzeugen.py). Ohne --icon nahm
#     PyInstaller sein Standardsymbol -- im Befehl-Tab-Umschalter war dann
#     kein (eigenes) Programmsymbol zu sehen.
# EN: Own program icon (symbol/symbol_erzeugen.py). Without --icon
#     PyInstaller used its default icon -- the Cmd-Tab switcher then showed
#     no (own) program icon.
if [ ! -f symbol/Programmsymbol.icns ]; then
  "$PY" symbol/symbol_erzeugen.py
fi
# DE: jbig2enc (seit 2.1, fuer "Verlustfrei verkleinern") mitliefern, falls auf
#     dem Baurechner installiert (brew install jbig2enc): jbig2enc_sammeln.py
#     kopiert Programm + Bibliotheken nach build/jbig2enc und schreibt die
#     Verweise auf @loader_path um. Fehlt es, wird die App ohne gebaut -- das
#     Werkzeug zeigt dann einen Hinweis. Lizenz: THIRD-PARTY-NOTICES.md.
# EN: Bundle jbig2enc (since 2.1, for "Lossless shrink") if installed on the
#     build machine: jbig2enc_sammeln.py copies program + libraries into
#     build/jbig2enc and rewrites references to @loader_path. If missing, the
#     app is built without it -- the tool then shows a notice.
JBIG2_DATEN=()
if "$PY" jbig2enc_sammeln.py build/jbig2enc; then
  JBIG2_DATEN=(--add-data "build/jbig2enc:jbig2enc")
else
  echo "Hinweis: jbig2enc nicht gefunden -- App ohne JBIG2-Kodierer (brew install jbig2enc)."
fi
"$PY" -m PyInstaller.utils.cliutils.makespec --windowed --name "$APPNAME" \
  --icon symbol/Programmsymbol.icns \
  --osx-bundle-identifier de.telefonanleitungen.pdfkrams \
  --hidden-import objc --hidden-import Foundation --hidden-import CoreML \
  --collect-submodules Vision --collect-submodules Quartz \
  --add-data "pdfkrams/uebersetzungen:pdfkrams/uebersetzungen" \
  --add-data "pdfkrams/hilfe:pdfkrams/hilfe" \
  --add-data "pdfkrams/logo:pdfkrams/logo" \
  ${JBIG2_DATEN[@]+"${JBIG2_DATEN[@]}"} \
  pdfkrams/main.py

"$PY" - "$APPNAME.spec" <<'PYEOF'
import sys

pfad = sys.argv[1]
with open(pfad, encoding="utf-8") as f:
    inhalt = f.read()

info_plist = """    info_plist={
        'CFBundleDocumentTypes': [
            {
                'CFBundleTypeName': 'PDF-Dokument',
                'LSItemContentTypes': ['com.adobe.pdf'],
                'CFBundleTypeRole': 'Editor',
                'LSHandlerRank': 'Alternate',
            },
            {
                'CFBundleTypeName': 'Bilddatei',
                'LSItemContentTypes': [
                    'public.jpeg', 'public.png', 'public.tiff', 'com.microsoft.bmp',
                ],
                'CFBundleTypeRole': 'Editor',
                'LSHandlerRank': 'Alternate',
            },
        ],
    },
"""

marker = "bundle_identifier='de.telefonanleitungen.pdfkrams',"
if marker not in inhalt:
    raise SystemExit(f"Erwartete Zeile nicht gefunden in {pfad} -- PyInstaller-Spec-Format geaendert?")
# DE: Versionsnummer aus pdfkrams/info.py ins Bundle (Finder "Informationen"),
#     sonst stand dort 0.0.0.
# EN: Version number from pdfkrams/info.py into the bundle (Finder "Get
#     Info"), otherwise it showed 0.0.0.
import re
with open("pdfkrams/info.py", encoding="utf-8") as f:
    version = re.search(r'^VERSION\s*=\s*"([^"]+)"', f.read(), re.M).group(1)
inhalt = inhalt.replace(marker, marker + f"\n    version='{version}',\n" + info_plist)

with open(pfad, "w", encoding="utf-8") as f:
    f.write(inhalt)
print(f"CFBundleDocumentTypes in {pfad} ergaenzt.")
PYEOF

echo
echo "Baue die App ..."
"$PY" -m PyInstaller --noconfirm "$APPNAME.spec"

# DE: Signieren (seit 2.0). Mit ad-hoc-Signatur merkt sich macOS (TCC) die
#     Zugriffsfreigabe fuer externe Laufwerke nicht dauerhaft und fragt bei
#     jedem Start erneut. Ist im Schluesselbund die selbstsignierte
#     Identitaet "8818freak Codesign" vorhanden, wird damit signiert --
#     dann bleibt die Designated Requirement (Bundle-ID + Zertifikat) von
#     Version zu Version gleich und die Freigabe gilt dauerhaft. Ohne
#     gehaertete Laufzeit (--options runtime): ohne Apple-Notarisierung
#     bringt sie nichts, und PyInstaller braucht dafuer Zusatz-Entitlements.
#     Ohne die Identitaet bleibt es bei ad-hoc (mit Hinweis).
# EN: Signing (since 2.0). With an ad-hoc signature macOS (TCC) does not
#     permanently remember the access permission for external drives and
#     asks again on every launch. If the self-signed identity "8818freak
#     Codesign" (SIGN_ID) exists in the keychain, it is used -- the designated
#     requirement (bundle ID + certificate) then stays the same from
#     version to version and the permission sticks. No hardened runtime
#     (--options runtime): without Apple notarization it brings nothing,
#     and PyInstaller would need extra entitlements for it. Without the
#     identity it stays ad-hoc (with a notice).
# DE: Jede Signatur braucht den privaten Schluessel -- beim ersten Mal im
#     Schluesselbund-Dialog „Immer erlauben“ waehlen, sonst fragt macOS je
#     eingebetteter Datei einzeln.
# EN: Every signature needs the private key -- choose "Always Allow" in the
#     keychain dialog the first time, otherwise macOS asks per embedded file.
IDENTITAET="${PDFKRAMS_CODESIGN_IDENTITAET:-$SIGN_ID}"
if security find-certificate -c "$IDENTITAET" >/dev/null 2>&1; then
  echo
  echo "Signiere mit \"$IDENTITAET\" ..."
  codesign --force --deep --sign "$IDENTITAET" --identifier de.telefonanleitungen.pdfkrams "dist/$APPNAME.app"
  codesign --verify --deep --strict "dist/$APPNAME.app" && echo "Signatur geprueft."
  codesign -d -r- "dist/$APPNAME.app" 2>&1 | grep designated || true
else
  echo
  echo "HINWEIS: Signier-Identitaet \"$IDENTITAET\" nicht gefunden -- die App bleibt ad-hoc signiert;"
  echo "         macOS fragt dann ggf. bei jedem Start erneut nach Zugriffsrechten (externe Laufwerke)."
fi

# DE: Versionsnummer fuer den dmg-Namen (Mathias 25.12.2026: immer als dmg,
#     Name "Mathias kleines PDF-Werkzeug Ver. <x.y bzw. x.y.z> Mac.dmg").
# EN: Version number for the dmg name (always a dmg, named
#     "Mathias kleines PDF-Werkzeug Ver. <x.y bzw. x.y.z> Mac.dmg").
VERSION=$(sed -n 's/^VERSION *= *"\([^"]*\)".*/\1/p' pdfkrams/info.py)
# DE: Hauptversion x.y.0 als "Ver. x.y", Fehlerbereinigung als "Ver. x.y.z" (Archivkonvention).
# EN: main release x.y.0 as "Ver. x.y", bugfix as "Ver. x.y.z" (archive convention).
case "$VERSION" in *.*.0) KURZ="${VERSION%.0}";; *) KURZ="$VERSION";; esac
DMGNAME="$APPNAME Ver. $KURZ Mac.dmg"

echo
echo "Baue das .dmg ..."
rm -rf "dist/dmg_tmp"
mkdir -p "dist/dmg_tmp"
cp -R "dist/$APPNAME.app" "dist/dmg_tmp/"
ln -s /Applications "dist/dmg_tmp/Applications"
hdiutil create -volname "$APPNAME" \
  -srcfolder "dist/dmg_tmp" \
  -ov -format UDZO \
  "dist/$DMGNAME"
rm -rf "dist/dmg_tmp"

echo
echo "Fertig! Die App liegt in:"
echo "dist/$APPNAME.app"
echo "dist/$DMGNAME"
