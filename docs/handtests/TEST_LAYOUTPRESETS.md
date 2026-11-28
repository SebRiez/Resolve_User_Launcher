# Test: Wo speichert Resolve Layout-Presets? (Resolve 21.2)

Ziel: (1) Bleibt ein Layout-Preset über einen Neustart erhalten? (2) In welcher Datei liegt es?
(3) Wie sieht eine exportierte Preset-Datei aus (Grundlage für den API-Weg Export/Import)?
Kein Dateitausch – Resolve-Dateien werden nur gelesen.

Befehle immer aus `~/PycharmProjects/resolve-profile`. **Vor jedem `snap` Resolve beenden.**

## 0 – Ausgangsstand
Schon erledigt: `snap V0` (Claude, 2026-11-28), Ordner `export/` angelegt.

## 1 – Preset anlegen und exportieren
1. Resolve starten, R20_EditorsGuide öffnen, Edit-Seite.
2. Eine Sache sichtbar ändern (z. B. Inspector aus-/einblenden).
3. Workspace → Layout Presets → **Save Layout as Preset…** → Name `Test_V1`.
4. **Sofort prüfen:** Workspace → Layout Presets – steht `Test_V1` jetzt im Untermenü? (ja/nein)
5. Falls ja: Maus auf `Test_V1` – welche Einträge zeigt das Untermenü (Load, Update, Export, Delete …)? Notieren.
6. Falls es **Export** gibt: exportieren nach `~/PycharmProjects/resolve-profile/export/`.
7. Resolve normal beenden (Cmd+Q).
8. `python3 resolve_snap.py snap V1`

## 2 – Neustart ohne Änderung
1. Resolve starten, R20_EditorsGuide öffnen.
2. Workspace → Layout Presets – ist `Test_V1` noch da? (ja/nein)
3. Resolve beenden. `python3 resolve_snap.py snap V2`

## 3 – Ergebnis an Claude
Antworten zu 1.4, 1.5, 2.2. Claude wertet V0→V1→V2 und die Export-Datei aus und sucht – falls nötig –
nach geänderten Dateien außerhalb der Resolve-Ordner.

## Aufräumen
`Test_V1` in Resolve löschen (falls Delete im Untermenü), Inspector zurückstellen.
