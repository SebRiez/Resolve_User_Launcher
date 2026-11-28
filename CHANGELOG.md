# Änderungen

## 0.2 – 2026-11-28
- Windows-Build (GitHub Actions, `packaging/build_win.bat`), Starter `Resolve Profile.bat`.
- Windows: Resolve.exe starten (Standard `C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe`,
  sonst `RESOLVE_APP`), laufendes Resolve per `tasklist` erkennen, Ordner im Explorer zeigen.
- Zeilenenden von `UI.preset` und `config.user.xml` bleiben beim Schreiben exakt erhalten.
- Nicht mit echtem Resolve unter Windows geprüft.

## 0.1 – 2026-11-28
Erster Stand, getestet mit DaVinci Resolve Studio 21.2 auf macOS (Einzelbetrieb).
- `uipreset.py`: UI.preset und Workspace-Exporte exakt lesen/schreiben (byte-genauer Roundtrip).
- `launcher.py`: Kommandozeile – Profile anlegen, Resolve als User starten, nach dem Beenden sichern,
  Layout-Archiv, Erkennung von Absturz / Start ohne Launcher, Sperre gegen anderen Rechner.
- `launcher_gui.py`: Oberfläche (PySide6) mit Profilliste, Startknopf, Layout-Archiv, geparkten Presets.
- `resolve_snap.py`: Testwerkzeug (Schnappschüsse, Vergleich, Dateien zurückspielen).
- macOS-App `Resolve Profile.app` per PyInstaller (`packaging/build_mac.command`), eigenes Icon.
