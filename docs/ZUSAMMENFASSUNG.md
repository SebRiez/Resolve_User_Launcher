# Resolve User Launcher – Zusammenfassung

Stand 30.11.2026 · Version 0.2 (+ Sicherungs-Korrekturen) · getestet mit DaVinci Resolve Studio 21.2 auf macOS

## Worum es geht

Mehrere Leute arbeiten am selben Rechner mit DaVinci Resolve. Jeder soll beim Start seine eigene Oberfläche
bekommen: Fensterlayout, Spaltenansicht im Media Pool, gespeicherte Spalten-Layouts und Tastaturbelegung.
Layout-Presets werden in einem gemeinsamen Archiv geteilt.

Resolve bietet dafür weder eine Programmierschnittstelle noch einen Einstiegspunkt im Projektmanager.
Die Einstellungen liegen aber in wenigen Dateien, die Resolve beim Start liest und beim Beenden schreibt.
Der Launcher wird **statt** Resolve gestartet: Er setzt die Dateien des gewählten Users ein, startet Resolve
und sichert nach dem Beenden den neuen Stand ins Profil zurück.

## So funktioniert es

- **Profil wählen → „Resolve starten als …“.** Der Launcher prüft, dass Resolve geschlossen ist, sichert die
  aktuellen Einstellungsdateien und setzt das Profil ein.
- **Nach dem Beenden von Resolve** übernimmt er Fensterlayout, Spalten-Layouts und Tastaturwahl ins Profil.
  Neue oder geänderte Layout-Presets: ins Archiv übernehmen, beim User parken oder verwerfen.
- **Betroffene Dateien:** `UI.preset` (Fensterlayout und Layout-Presets), `user.data.xml` (Spalten-Layouts) und
  zwei Zeilen in `config.user.xml` (aktive Tastaturbelegung). Sonst nichts.
- **Ablage** der Profile lokal oder auf einem NAS; als App für macOS und Windows, zusätzlich Kommandozeile.

## Vorteile

- Jeder User findet seine gewohnte Oberfläche vor, ohne Layouts von Hand zu laden.
- Layout-Presets werden zentral gepflegt und stehen allen zur Verfügung.
- Kein Eingriff in Resolve: keine Plugins, keine Skripte in Resolve, braucht keine Studio-Funktionen.
- Projekte, Datenbanken und Medien werden nie angefasst.
- Absturz oder Start von Resolve ohne Launcher werden erkannt; der Launcher fragt nach, statt still zu überschreiben.
- Mit echtem Resolve am Mac von Hand getestet (Kommandozeile und Oberfläche), dazu 27 automatische Tests,
  die auch unter Windows laufen.

## Nachteile und Grenzen

- **Wechsel nur bei geschlossenem Resolve.** Ein User-Wechsel im laufenden Programm oder im Projektmanager ist
  mit Resolve-Mitteln nicht möglich.
- **Disziplin nötig:** Resolve immer über den Launcher starten. Sonst landen Änderungen beim zuletzt aktiven
  User (der Launcher erkennt das und fragt nach).
- **Inoffizielles Dateiformat.** Ein Resolve-Update kann es ändern. Der Launcher bricht bei unbekanntem Aufbau ab,
  statt zu schreiben, und warnt bei einer anderen Resolve-Version. Nach Updates die Handtests wiederholen.
- `UI.preset` enthält auch einige Bedienoptionen (z. B. Audio-Scrubbing); diese wandern mit dem User.
- Tastatur-Presets selbst liegen pro Rechner. Fehlt das Preset eines Users auf einem Rechner, bleibt die
  Tastatur unverändert und der Launcher warnt.
- Nicht signiert: macOS und Windows warnen beim ersten Start.

## Schutz vor Datenverlust

**Abgesichert:**

- Projektbibliotheken, Datenbanken, `dblist.conf`, `activedb.conf` und Lizenzdateien werden nie geschrieben.
- Geschrieben wird nur, wenn Resolve nicht läuft (wird vorher geprüft).
- **Vor jedem Start** werden `UI.preset`, `user.data.xml` und `config.user.xml` gesichert
  (`sicherung/<Datum>_<Zeit>_vor_start`, die letzten 20).
- **Vor jedem Überschreiben eines Profils** wird dessen bisheriger Stand gesichert
  (`sicherung/profile/<User>/<Datum>_<Zeit>`, die letzten 20 je User). *Neu.*
- **Aufräumen löscht nur alte Start-Sicherungen** – nie entfernte Profile, entfernte Archiv-Presets, Profilstände
  oder die gerade angelegte Sicherung. *Korrigiert: Vorher zählten entfernte Profile mit und konnten gelöscht werden.*
- Profile und Archiv-Presets werden beim Entfernen in die Sicherung verschoben, nicht gelöscht.
- `UI.preset` und `config.user.xml` werden über eine Zwischendatei geschrieben – ein Abbruch hinterlässt die alte Datei.
- `UI.preset` wird streng geprüft; eine unbekannte oder beschädigte Datei führt zum Abbruch, bevor etwas
  überschrieben wird. Das Profil bleibt dann unverändert.

**Verbleibende Risiken (gering):**

- Zurückholen eines älteren Stands geht nur von Hand: Dateien aus `sicherung/` zurückkopieren.
- `user.data.xml` wird direkt kopiert; ein Abbruch genau in diesem Moment hinterlässt eine unvollständige Datei
  (die Sicherung vom Start enthält sie noch).
- NAS: Die Sperre gegen gleichzeitiges Öffnen auf zwei Rechnern ist nicht wasserdicht, wenn beide im selben
  Augenblick starten. Nach einem Absturz bleibt die Sperre stehen und muss von Hand gelöscht werden.
- „Verwerfen“ bei einer offenen Sitzung oder einem neuen Layout-Preset verwirft wirklich (nach Rückfrage).

## Stand und offene Punkte

- Getestet: macOS mit Resolve Studio 21.2 (Einzelbetrieb).
- Nicht geprüft: Windows mit echtem Resolve (Anleitung `docs/handtests/TEST_WINDOWS.md`), NAS mit mehreren
  Rechnern, Zusammenarbeit (Project Server / Blackmagic Cloud), Verhalten nach einem Resolve-Update.
- Empfehlung vor dem Einsatz: Windows-Handtest durchführen, Ablage festlegen (lokal oder NAS), nach jedem
  Resolve-Update die Handtests wiederholen.
