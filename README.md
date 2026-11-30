# Resolve User Launcher

Eigene Oberfläche pro User für **DaVinci Resolve** an einem gemeinsam genutzten Rechner:
Fensterlayout, Spaltenansicht im Media Pool, gespeicherte Spalten-Layouts und die aktive Tastaturbelegung.
Layout-Presets liegen in einem gemeinsamen Archiv.

Resolve hat dafür keine API. Der Launcher setzt deshalb **vor** dem Start die Einstellungsdateien des
gewählten Users zusammen, startet Resolve und sichert nach dem Beenden zurück. Details: [docs/KONZEPT.md](docs/KONZEPT.md).

**Zusammenfassung mit Vor- und Nachteilen und Schutz vor Datenverlust:** [deutsch (PDF)](docs/ZUSAMMENFASSUNG.pdf) · [English (PDF)](docs/SUMMARY.pdf) – Quelltext [ZUSAMMENFASSUNG.md](docs/ZUSAMMENFASSUNG.md) / [SUMMARY.md](docs/SUMMARY.md), PDFs neu erzeugen mit `python docs/make_pdf.py` (braucht `reportlab`).

Stand: Version 0.2, getestet mit Resolve Studio 21.2 auf macOS. Windows-Build vorhanden, aber **nicht mit echtem Resolve geprüft**.

## Benutzung

**macOS:** `Resolve Profile.app` öffnen (unsigniert – auf einem fremden Mac beim ersten Start Rechtsklick → Öffnen).

**Windows:** ZIP aus dem Release entpacken (ganzen Ordner behalten), `Resolve Profile.exe` starten
(unsigniert – SmartScreen: „Weitere Informationen“ → „Trotzdem ausführen“). Resolve wird unter
`C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe` gesucht; anderer Ort: Umgebungsvariable `RESOLVE_APP`.
Einstellungsordner: `%APPDATA%\Blackmagic Design\DaVinci Resolve\Preferences` (sonst `RESOLVE_PREFS`).
Profil wählen → „Resolve starten als …“. Resolve normal beenden; der Launcher sichert danach automatisch.

**Kommandozeile:**
```
python launcher.py status
python launcher.py neu NAME [--kopie-von USER]
python launcher.py start NAME
python launcher.py archiv [hinzu DATEI | aus-aktuell | loeschen NAME]
```
Ablage der Profile: `~/Library/Application Support/Resolve Profile Launcher/` bzw. `%APPDATA%\Resolve Profile Launcher` (in der App unter „Ablage“ änderbar,
z. B. auf ein NAS). Resolve muss beim Wechsel geschlossen sein.

**Sicherungen** (Ordner `sicherung/` in der Ablage): vor jedem Start die Resolve-Dateien (`<Datum>_<Zeit>_vor_start`, die letzten 20), vor jedem Überschreiben eines Profils dessen alter Stand (`profile/<User>/<Datum>_<Zeit>`, die letzten 20 je User), entfernte Profile (`entfernt_*`) und Archiv-Presets (`archiv_entfernt/`) unbegrenzt. Zurückholen: Dateien von Hand zurückkopieren (Resolve und Launcher-Sitzung geschlossen).

## Einrichten (Entwicklung)

1. Python 3.13 von python.org installieren.
2. `python3.13 -m venv .venv`
3. `.venv/bin/pip install -r requirements.txt`
4. Starten: Doppelklick auf `Resolve Profile.command` oder `.venv/bin/python launcher_gui.py`

Windows: `py -3.13 -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`, Start mit `Resolve Profile.bat`.

## Testen

```
.venv/bin/python tests/test_launcher.py
.venv/bin/python tests/test_snap.py
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_gui.py
```
Die Tests arbeiten mit Auszügen echter Resolve-Dateien in `tests/fixtures/`; Resolve wird nicht angefasst.
Handtests mit echtem Resolve: [docs/handtests/](docs/handtests/) – für Windows zuerst [TEST_WINDOWS.md](docs/handtests/TEST_WINDOWS.md).

## Build

1. Version in `launcher.py` (`__version__`) erhöhen.
2. macOS: `packaging/build_mac.command` → `dist/v<Version>/Resolve Profile.app`.
3. Windows: Tag pushen (`git tag v<Version> && git push origin v<Version>`) – GitHub Actions baut, testet und hängt
   `Resolve_Profile_v<Version>_Windows.zip` ans Release. Ohne Tag: Actions → „Build Windows“ → Run workflow (Artefakt).
   Lokal auf Windows: `packaging\build_win.bat`.

Builds werden nie überschrieben. PySide6 bleibt unter 6.10 (ab 6.10 brauchen die Binaries macOS 15).

## Aufbau

| Datei | Zweck |
|---|---|
| `uipreset.py` | Format von `UI.preset` und Workspace-Exporten |
| `keyboardpreset.py` | Tastatur-Presets aus `keyboard.preset.xml` lesen (aus OpenGate, MIT, siehe `THIRD_PARTY_NOTICES.md`) |
| `launcher.py` | Kernlogik und Kommandozeile |
| `launcher_gui.py` | Oberfläche (PySide6) |
| `resolve_snap.py` | Testwerkzeug (macOS + Windows): Schnappschüsse der Resolve-Einstellungen vergleichen, `list` zeigt die Orte |
| `packaging/` | PyInstaller-Spec, Build-Skripte (Mac/Windows), Icon |
| `.github/workflows/build.yml` | Windows-Build in GitHub Actions |
| `docs/` | Konzept, Handtest-Anleitungen |
