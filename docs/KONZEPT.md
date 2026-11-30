# Konzept: Profil-Launcher für DaVinci Resolve

Stand 2026-11-28 · Grundlage: Tests mit DaVinci Resolve Studio 21.2 auf macOS (Einzelbetrieb).
Testwerkzeug und Protokolle: `resolve_snap.py`, `docs/handtests/TEST_*.md`, `snapshots/` (lokal, nicht im Repo).

## Ziel

Mehrere User arbeiten an einem Rechner (oder an mehreren) mit Resolve. Jeder bekommt beim Start seine
eigene Oberfläche: Fensterlayout, Spaltenansicht im Media Pool, gespeicherte Spalten-Layouts, aktive
Tastaturbelegung. Layout-Presets und Tastatur-Presets liegen in einem **gemeinsamen Archiv**.

## Grundsatz

Resolve hat keine API für diese Einstellungen und keinen Einstiegspunkt im Projektmanager. Die Einstellungen
liegen aber in wenigen Dateien, die Resolve beim Start liest und beim Beenden schreibt. Ein kleines Programm
**vor** Resolve setzt diese Dateien pro User zusammen, startet Resolve und sichert nach dem Beenden zurück.

## Was wohin gehört (alle Befunde getestet)

Ordner macOS: `~/Library/Preferences/Blackmagic Design/DaVinci Resolve/`

| Einstellung | Datei | Pro User / gemeinsam | Verfahren |
|---|---|---|---|
| Fensterlayout, aktuelle Spaltenansicht der Bins | `UI.preset`, Eintrag `__CurrentPreset` | pro User | Eintrag herauslösen / einsetzen |
| Layout-Presets (Workspace → Layout Presets) | `UI.preset`, weitere Einträge | gemeinsam | Export-Dateien `*.preset` anhängen |
| Gespeicherte Spalten-Layouts (Load Custom Layout) | `user.data.xml` | pro User | ganze Datei tauschen |
| Tastatur-Presets | `keyboard.preset.xml` | gemeinsam | nicht anfassen |
| Aktives Tastatur-Preset | `config.user.xml`, Zeile `<CustomKeyboardPreset>` | pro User | nur diese Zeile setzen |

**Nie anfassen:** `dblist.conf`, `activedb.conf` (Projektbibliotheken), Lizenzdateien, Projektdatenbanken.
Projektinhalte (Timelines, Bins, Clips) sind nicht Teil eines Profils.

### Dateiformat UI.preset (geprüft)

```
UI_Persistence
<Hex>  = uint32 Version (2) · uint32 Anzahl · Einträge
Eintrag = uint32 Namenslänge · Name (UTF-16BE) · Layoutdaten
```
Erster Eintrag ist immer `__CurrentPreset`. Ein Export (`<Name> Workspace.preset`) hat die Kopfzeile
`PresetType: UIPreset`, Version 2 und genau einen Eintrag – byte-gleich mit dem Eintrag in `UI.preset`.
Eine zusammengesetzte Datei hat Resolve angenommen und die gemeinsamen Einträge unverändert zurückgeschrieben.

## Ablauf

```
Launcher starten
  └─ User wählen (Liste der Profile, zuletzt benutzter vorausgewählt)
  └─ prüfen: Resolve läuft nicht
  └─ Sicherung der aktuellen Dateien (rotierend, z. B. 10 Stände)
  └─ UI.preset      = Kopf + __CurrentPreset(User) + alle *.preset aus dem Archiv
     user.data.xml  = Datei des Users
     config.user.xml: <CustomKeyboardPreset> = Preset des Users
  └─ Resolve starten, auf Prozessende warten
Resolve beendet
  └─ __CurrentPreset aus UI.preset herauslösen → Profil des Users
     (Einträge werden exakt geparst: Name + Qt-Map mit Text-/Byte-Werten, siehe uipreset.py)
  └─ user.data.xml → Profil des Users
  └─ aktives Tastatur-Preset aus config.user.xml → Profil des Users
  └─ neue/geänderte Layout-Presets erkennen (Einträge, die nicht byte-gleich im Archiv sind)
     → Nachfrage: ins Archiv übernehmen / nur verwerfen
```

## Ablage

```
<Profil-Ordner>/                      lokal oder auf dem NAS
  archiv/layouts/*.preset             gemeinsame Layout-Presets (Resolve-Export)
  user/<Name>/current.preset          __CurrentPreset (UI.preset mit 1 Eintrag)
  user/<Name>/user.data.xml
  user/<Name>/profil.json             Tastatur-Preset, Anzeigename, zuletzt benutzt
  sicherung/<Zeit>/                   Stände vor jedem Start
```
Neuer User: Kopie eines vorhandenen Profils oder Resolve-Standard (Reset UI Layout).

## Randfälle

- **Resolve stürzt ab:** Die Dateien enthalten dann den Stand vom Start. Beim nächsten Launcher-Start erkennen
  (Merker „Sitzung offen“) und fragen, ob der letzte Stand übernommen werden soll.
- **Resolve ohne Launcher gestartet:** Dateien gehören dem zuletzt aktiven User; beim nächsten Launcher-Start
  dem richtigen User zuordnen (Merker) statt stillschweigend zu überschreiben.
- **Gleiches Profil auf zwei Rechnern gleichzeitig (NAS):** Sperrdatei je Profil; zweiter Start nur lesend.
- **Resolve-Update:** Version aus `UI.preset`-Kopf und `.version` prüfen; bei unbekannter Version nicht
  zusammensetzen, sondern warnen. Nach jedem Update die Tests aus `docs/handtests/TEST_*.md` wiederholen.
- **Tastatur-Preset gelöscht:** Steht der Name nicht mehr in `keyboard.preset.xml`, auf Standard zurückfallen
  und melden.

## Stand der Umsetzung (2026-11-28)

- `launcher.py` (Kommandozeile) und `launcher_gui.py` (Oberfläche, PySide6, Start per `Resolve Profile.command`).
- Oberfläche: Profile links (Neu, Entfernen = in Sicherung verschieben), Details mit Tastatur und geparkten Presets,
  „Resolve starten als …“, Layout-Archiv (Hinzufügen, Aus Resolve übernehmen, Entfernen). Während Resolve läuft:
  Hinweis oben, Profile gesperrt; nach dem Beenden automatisches Sichern, Rückfragen als Dialog.
- Sicherungen: vor jedem Start (letzte 20), vor jedem Überschreiben eines Profils (`sicherung/profile/<User>/`,
  letzte 20 je User); entfernte Profile/Presets werden nie aufgeräumt.
- Tastatur-Presets werden exakt gelesen (`keyboardpreset.py`, aus OpenGate übernommen).
- Tests: `tests/test_launcher.py` (18), `tests/test_snap.py` (4), `tests/test_gui.py` (8, offscreen). Handtests mit echtem
  Resolve bestanden (Kommandozeile: Wechsel Seb/User2; Oberfläche: Start, Beenden, automatisches Sichern).
- macOS-App: `dist/v0.1/Resolve Profile.app` (74 MB, unsigniert, ab macOS 14), gebaut mit `packaging/build_mac.command`.

## Bedienung

- **Primär:** eigenes kleines Startprogramm (Python/PySide6 wie TextScout) statt des Resolve-Symbols im Dock.
- **Optional in Resolve:** Skript unter Workspace → Scripts „Benutzer wechseln“, das Resolve beendet und den
  Launcher öffnet (Studio erlaubt Scripting; ob `resolve.Quit()` sauber speichert, ist zu prüfen).
- Ein Knopf direkt im Projektmanager ist mit Resolve-Mitteln nicht möglich.

## Offen / nicht geprüft

- **Windows:** Build vorhanden (v0.2), aber Pfade (`%APPDATA%\Blackmagic Design\DaVinci Resolve\Preferences\`, Resolve.exe),
  Dateiformate und Zeilenenden nicht mit echtem Resolve geprüft.
- **Zusammenarbeit** (Project Server / Blackmagic Cloud): gesperrte Bins haben eigene Spaltenlayouts, Ablage unbekannt.
- `UI.preset` enthält neben dem Layout auch Bedienoptionen (z. B. Audio-Scrubbing, Standardübergang). Diese
  wandern mit dem User – gewollt? Standardübergang funktionierte nach jedem Tausch.
- Weitere Kandidaten pro User, noch nicht getestet: Smart Bins/Filter (`usersmartfolder.xml`,
  `usersmartfilter.xml`), Metadaten-Ansichten (`mediametadata.preset.xml`), allgemeine Voreinstellungen
  (`config.user.xml` übrige Werte).
- Verhalten mit mehreren macOS-Benutzerkonten (dann wäre das Problem schon durch das Betriebssystem gelöst).

## Nächste Schritte (Vorschlag)

1. Entscheiden: nur Mac oder auch Windows; Profil-Ordner lokal oder NAS.
2. Windows-Test mit `resolve_snap.py` – Anleitung `docs/handtests/TEST_WINDOWS.md`.
3. ~~Launcher als Prototyp: Kommandozeile, danach Oberfläche~~ – erledigt (v0.1).
