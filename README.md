# Resolve User Launcher

Eigene Oberfläche pro User für **DaVinci Resolve** an einem gemeinsam genutzten Rechner:
Fensterlayout, Spaltenansicht im Media Pool, gespeicherte Spalten-Layouts und die aktive Tastaturbelegung.
Layout-Presets liegen in einem gemeinsamen Archiv.

Resolve hat dafür keine API. Der Launcher setzt deshalb **vor** dem Start die Einstellungsdateien des
gewählten Users zusammen, startet Resolve und sichert nach dem Beenden zurück. Details: [docs/KONZEPT.md](docs/KONZEPT.md).

Stand: Version 0.1, getestet mit Resolve Studio 21.2 auf macOS. Windows ist noch nicht umgesetzt.

## Benutzung

**App:** `Resolve Profile.app` öffnen (unsigniert – auf einem fremden Mac beim ersten Start Rechtsklick → Öffnen).
Profil wählen → „Resolve starten als …“. Resolve normal beenden; der Launcher sichert danach automatisch.

**Kommandozeile:**
```
python launcher.py status
python launcher.py neu NAME [--kopie-von USER]
python launcher.py start NAME
python launcher.py archiv [hinzu DATEI | aus-aktuell | loeschen NAME]
```
Ablage der Profile: `~/Library/Application Support/Resolve Profile Launcher/` (in der App unter „Ablage“ änderbar,
z. B. auf ein NAS). Resolve muss beim Wechsel geschlossen sein.

## Einrichten (Entwicklung)

1. Python 3.13 von python.org installieren.
2. `python3.13 -m venv .venv`
3. `.venv/bin/pip install -r requirements.txt`
4. Starten: Doppelklick auf `Resolve Profile.command` oder `.venv/bin/python launcher_gui.py`

## Testen

```
.venv/bin/python tests/test_launcher.py
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_gui.py
```
Die Tests arbeiten mit Auszügen echter Resolve-Dateien in `tests/fixtures/`; Resolve wird nicht angefasst.
Handtests mit echtem Resolve: [docs/handtests/](docs/handtests/).

## Build (macOS)

1. Version in `launcher.py` (`__version__`) erhöhen.
2. `packaging/build_mac.command` ausführen → `dist/v<Version>/Resolve Profile.app`.

Builds werden nie überschrieben. PySide6 bleibt unter 6.10 (ab 6.10 brauchen die Binaries macOS 15).

## Aufbau

| Datei | Zweck |
|---|---|
| `uipreset.py` | Format von `UI.preset` und Workspace-Exporten |
| `launcher.py` | Kernlogik und Kommandozeile |
| `launcher_gui.py` | Oberfläche (PySide6) |
| `resolve_snap.py` | Testwerkzeug: Schnappschüsse der Resolve-Einstellungen vergleichen |
| `packaging/` | PyInstaller-Spec, Build-Skript, Icon |
| `docs/` | Konzept, Handtest-Anleitungen |
