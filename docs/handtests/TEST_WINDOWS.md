# Handtest Windows: Wo speichert Resolve die Einstellungen?

Ziel: prüfen, ob Resolve unter Windows dieselben Dateien wie am Mac nutzt (`UI.preset`, `user.data.xml`,
`config.user.xml`, `keyboard.preset.xml`) und wo sie liegen. Erst danach den Launcher unter Windows ausprobieren.

Voraussetzung: Python 3.13 von python.org (beim Installieren „Add python.exe to PATH“ ankreuzen),
Repo als ZIP von GitHub geladen und entpackt. `resolve_snap.py` braucht keine weiteren Pakete.
Alle Befehle in einer Eingabeaufforderung im entpackten Ordner (im Explorer in die Adresszeile `cmd` tippen).

## 1. Orte prüfen (Resolve beendet)

```
py resolve_snap.py list
```
Erwartet: `prefs ok`, Resolve-Version 21.2, „Resolve läuft nicht“. Steht bei `prefs` **FEHLT**: in Resolve
*Help → Open Log Folder* (bzw. den Ordner mit `config.user.xml` suchen) und den Pfad melden.
Ein anderer Ordner lässt sich vorübergehend setzen: `set RESOLVE_PREFS=C:\…\Preferences`.

**Ausgabe von `list` an Claude schicken.**

## 2. Grundzustand

```
py resolve_snap.py snap W0
```

## 3. Eine Spaltenansicht ändern

1. Resolve starten, ein Projekt öffnen, Media Pool auf Listenansicht.
2. Eine Spalte ausblenden (z. B. *Date Modified*), eine Spalte verschieben.
3. Resolve **beenden** (nicht nur das Projekt schließen).

```
py resolve_snap.py snap W1
py resolve_snap.py diff W0 W1
```
**`bericht_W0_W1.txt` an Claude schicken.** Erwartet wie am Mac: Änderung in `prefs/UI.preset`.

## 4. Spalten-Layout speichern

1. Resolve starten, im Media Pool *… → Save Custom Layout* (Name `Test_W`), Resolve beenden.

```
py resolve_snap.py snap W2
py resolve_snap.py diff W1 W2
```
Erwartet: Änderung in `prefs/user.data.xml`. **Bericht schicken.**

## 5. Tastatur-Preset

1. Resolve starten, *DaVinci Resolve → Keyboard Customization*, Preset „Test_W“ als Kopie speichern
   (eine freie Taste belegen, z. B. F12 = Add Marker), Resolve beenden.

```
py resolve_snap.py snap W3
py resolve_snap.py diff W2 W3
```
Erwartet: `prefs/keyboard.preset.xml` und `prefs/config.user.xml` (`KeyboardMappings`, `CustomKeyboardPreset`).
**Bericht schicken.**

## 6. Zurück zum Grundzustand

```
py resolve_snap.py put W0 prefs/UI.preset prefs/user.data.xml prefs/config.user.xml
```
Resolve starten: Spalten wie zu Beginn, Tastatur wie zu Beginn? (Preset „Test_W“ bleibt in der Liste.)
Jedes `put` sichert die überschriebenen Dateien vorher in `snapshots\_vor_put_<Zeit>\`.

## Hinweise

- Die Registry (`HKCU\Software\Blackmagic Design`) wird bei jedem `snap` als `registry\HKCU_Blackmagic.reg`
  mitgesichert und im `diff` als Text verglichen, aber nie zurückgespielt.
- `snapshots\` und `bericht_*.txt` enthalten echte Einstellungen und gehören nicht ins Repo (`.gitignore`).
