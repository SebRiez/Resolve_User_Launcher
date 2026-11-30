# CLAUDE.md – Resolve User Launcher

Projektkontext für Claude Code. Kommunikation mit Seb: **Deutsch**, knapp und direkt. Texte für Nutzer auf Deutsch.

## Was ist das?
Profil-Launcher für DaVinci Resolve: pro User eigenes Fensterlayout, Spaltenansicht, Spalten-Layouts und aktive
Tastaturbelegung. Konzept und alle Befunde: `docs/KONZEPT.md`. Bedienung/Aufbau: `README.md`.

## Regeln
- Nie anfassen: `dblist.conf`, `activedb.conf`, Lizenzdateien, Projektdatenbanken. Tausch nur bei geschlossenem Resolve.
- Tastatur: aktiv = `KeyboardMappings` (-1 eigenes Preset, 0 eingebautes) + `CustomKeyboardPreset`
  (bei eingebautem leer als `<CustomKeyboardPreset/>`). `DefaultPreset` gehört zu HDR, **nicht** zur Tastatur.
  Preset-Namen exakt über `keyboardpreset.py` (aus OpenGate, MIT – Hinweis in THIRD_PARTY_NOTICES.md erhalten).
  OpenGate selbst: Plugin in Resolve, hat keinen Profilwechsel (`Profile.json` kennt nur `first-install-preview`);
  seine Dateien liegen in `~/Library/Application Support/Unbound/` – bei Bedarf je User mittauschen (nicht umgesetzt).
- `UI.preset`: erster Eintrag `__CurrentPreset` (pro User), weitere = Layout-Presets (gemeinsam, Archiv als `*.preset`).
- Version in `launcher.py` (`__version__`). Builds nach `dist/v<Version>/`, nie überschreiben, vor jedem Build Version erhöhen.
- Windows-Build nur über GitHub Actions (Tag `v<Version>` = Release-ZIP) oder `packaging\build_win.bat`.
  Windows-Pfade (Preferences, Resolve.exe) sind Annahmen – erst mit echtem Resolve prüfen (Handtest `docs/handtests/TEST_WINDOWS.md` mit `resolve_snap.py`).
- PySide6 `<6.10`. Nach dem Build alle Mach-O mit `vtool -show-build` prüfen (≤ 14.0).
- Commits direkt auf `main`, klare deutsche Meldung, nur auf Sebs Wunsch. Versionen als Tag `v<Version>`.
- `snapshots/`, `bericht_*.txt`, `export/` sind lokale Testdaten mit echten Einstellungen – nicht ins Repo.
  Tests nutzen `tests/fixtures/`.

- Sicherungen: Aufräumen nur für Ordner `<Datum>_<Zeit>_<Anlass>` (`BACKUP_RE`) und je Profil in `sicherung/profile/<User>/`.
  Nie `entfernt_*` oder `archiv_entfernt` aufräumen.
- Zusammenfassung `docs/ZUSAMMENFASSUNG.md` + `docs/SUMMARY.md` bei Änderungen beide pflegen, PDFs mit `docs/make_pdf.py` neu erzeugen.

## Testen
```
.venv/bin/python tests/test_launcher.py
.venv/bin/python tests/test_snap.py
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_gui.py
```

## Nicht geprüft
Windows, NAS mit mehreren Rechnern, andere eingebaute Tastatur-Presets (Avid/Premiere), Zusammenarbeit,
Verhalten nach Resolve-Update, Doppelklick auf `.command`/.app auf fremdem Mac (unsigniert).
