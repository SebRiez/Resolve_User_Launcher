# Änderungen

## Unveröffentlicht
- Windows-Testanleitung `docs/handtests/TEST_WINDOWS.md` für Version 0.3: Teil A (Speicherorte mit `resolve_snap.py`),
  Teil B (Launcher-App: Profilwechsel, Sicherungen, Warnung bei fehlendem Tastatur-Preset).

## 0.3 – 2026-11-30
- Tastatur-Presets werden exakt gelesen (`keyboardpreset.py`, übernommen aus OpenGate, MIT – siehe
  THIRD_PARTY_NOTICES.md). Teilnamen gelten nicht mehr als vorhandenes Preset; bei unbekanntem Format Rückfall
  auf die bisherige einfache Prüfung. `status` listet die Presets in Resolve, Oberfläche und `status` warnen,
  wenn das Preset eines Profils fehlt.
- **Fehler behoben:** Das Aufräumen der Sicherungen zählte entfernte Profile und `archiv_entfernt` mit und konnte
  sie – und die gerade angelegte Sicherung – löschen. Jetzt werden nur alte Start-Sicherungen aufgeräumt.
- Vor jedem Überschreiben eines Profils wird dessen bisheriger Stand gesichert (`sicherung/profile/<User>/`, 20 je User).
- Zusammenfassung mit Vor-/Nachteilen und Datensicherheit: `docs/ZUSAMMENFASSUNG.pdf` (deutsch), `docs/SUMMARY.pdf` (englisch).
- `resolve_snap.py` für Windows: Ordner unter `%APPDATA%`, `%LOCALAPPDATA%`, `%PROGRAMDATA%`, Registry-Export,
  Windows-Pfade in `dblist.conf`, Zeilenenden bleiben erhalten; `list` zeigt, ob die Orte existieren.
- Handtest `docs/handtests/TEST_WINDOWS.md`, Tests `tests/test_snap.py` (auch in GitHub Actions unter Windows).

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
