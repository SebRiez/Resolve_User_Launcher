# Handtest Windows (Version 0.3)

Zwei Teile, nacheinander:

- **Teil A – Wo speichert Resolve?** Mit `resolve_snap.py` prüfen, ob Resolve unter Windows dieselben Dateien wie am Mac
  nutzt (`UI.preset`, `user.data.xml`, `config.user.xml`, `keyboard.preset.xml`) und wo sie liegen.
- **Teil B – Launcher-App 0.3.** Nur wenn Teil A die erwarteten Dateien gezeigt hat: zwei Profile im Wechsel mit echtem Resolve.

Nach jedem Abschnitt mit **„Schicken“** die genannte Ausgabe oder Datei an Claude schicken und erst nach Rückmeldung weitermachen.

## Vorbereitung

1. Python 3.13 von python.org installieren, dabei **„Add python.exe to PATH“** ankreuzen.
2. Release **v0.3** öffnen: https://github.com/SebRiez/Resolve_User_Launcher/releases/tag/v0.3
   - **Source code (zip)** laden und entpacken (für `resolve_snap.py`, Teil A).
   - **Resolve_Profile_v0.3_Windows.zip** laden und entpacken, den ganzen Ordner `Resolve Profile` behalten (Teil B).
3. Eingabeaufforderung im entpackten Quellcode-Ordner öffnen: im Explorer in die Adresszeile `cmd` tippen, Enter.
   `resolve_snap.py` braucht keine weiteren Pakete.
4. In Resolve alles speichern. Resolve muss bei jedem `snap` und `put` **beendet** sein.

---

# Teil A – Wo speichert Resolve?

## A1. Orte prüfen (Resolve beendet)

```
py resolve_snap.py list
```
Erwartet: `prefs ok`, Resolve-Version 21.x, „Resolve läuft nicht.“ Steht bei `prefs` **FEHLT**: den Ordner suchen, in dem
`config.user.xml` liegt (Windows-Suche), und den Pfad melden. Vorübergehend lässt er sich setzen mit
`set RESOLVE_PREFS=C:\…\Preferences` (gilt nur in diesem Fenster).

**Schicken:** Ausgabe von `list`.

## A2. Grundzustand

```
py resolve_snap.py snap W0
```
Das ist zugleich die Sicherung, mit der am Ende alles zurückgesetzt wird.

## A3. Spaltenansicht ändern

1. Resolve starten, ein Projekt öffnen, Media Pool auf Listenansicht.
2. Eine Spalte ausblenden (z. B. *Date Modified*), eine Spalte verschieben.
3. Resolve **beenden** (nicht nur das Projekt schließen).

```
py resolve_snap.py snap W1
py resolve_snap.py diff W0 W1
```
Erwartet wie am Mac: Änderung in `prefs/UI.preset`. **Schicken:** `bericht_W0_W1.txt`.

## A4. Spalten-Layout speichern

Resolve starten, im Media Pool *… → Save Custom Layout* (Name `Test_W`), Resolve beenden.

```
py resolve_snap.py snap W2
py resolve_snap.py diff W1 W2
```
Erwartet: Änderung in `prefs/user.data.xml`. **Schicken:** `bericht_W1_W2.txt`.

## A5. Tastatur-Preset

Resolve starten, *DaVinci Resolve → Keyboard Customization*, Preset als Kopie unter dem Namen `Test_W` speichern,
eine freie Taste belegen (z. B. F12 = *Add Marker*), Resolve beenden.

```
py resolve_snap.py snap W3
py resolve_snap.py diff W2 W3
```
Erwartet: `prefs/keyboard.preset.xml` und `prefs/config.user.xml` (`KeyboardMappings`, `CustomKeyboardPreset`).
**Schicken:** `bericht_W2_W3.txt`.

## A6. Zurück zum Grundzustand

```
py resolve_snap.py put W0 prefs/UI.preset prefs/user.data.xml prefs/config.user.xml
```
Resolve starten: Spalten und Tastatur wie zu Beginn? Das Preset `Test_W` bleibt in der Liste – es wird in Teil B gebraucht.
Resolve beenden. Jedes `put` sichert die überschriebenen Dateien vorher in `snapshots\_vor_put_<Zeit>\`.

**Schicken:** ja/nein.

---

# Teil B – Launcher-App 0.3

Ab jetzt Resolve **nur** über den Launcher starten (nicht über Startmenü oder Taskleiste). Die Profile liegen in
`%APPDATA%\Resolve Profile Launcher\` (Menü *Ablage → Ablage im Explorer zeigen*).

## B1. App starten

1. Im Ordner `Resolve Profile` **`Resolve Profile.exe`** doppelklicken.
   SmartScreen warnt, weil die App nicht signiert ist: *Weitere Informationen → Trotzdem ausführen*.
2. Erwartet: Fenster „Resolve Profile“, unten in der Statusleiste „Resolve 21.x · beendet · Ablage: … · Launcher 0.3“.
   Kommt stattdessen „Resolve-Einstellungsordner fehlt“: den Pfad aus der Meldung notieren.

**Schicken:** Screenshot des Fensters (oder der Meldung).

## B2. Profile anlegen (Resolve beendet)

1. **Neu …** → Name `Seb`, **Aktuelle Resolve-Einstellungen** → OK.
2. Falls es in Resolve Layout-Presets gibt: **Layout-Archiv → Aus Resolve übernehmen**.
3. **Neu …** → Name `User2`, **Kopie von** `Seb` → OK.

Erwartet: beide Profile links, Tastatur bei beiden wie aktuell in Resolve.

## B3. User2 einrichten

1. `User2` wählen → **Resolve starten als User2**. Resolve öffnet sich, oben im Launcher steht
   „Resolve läuft mit Profil User2“.
2. In Resolve auffällig umbauen: Inspector aus/an, Media Pool Listenansicht mit anderen Spalten.
3. *Keyboard Customization*: Preset **`Test_W`** wählen (aus A5).
4. Resolve beenden. Der Launcher sichert automatisch; im Protokoll steht „Profil 'User2' gesichert.“
   Fragt er nach neuen Layout-Presets: **Verwerfen**.

Erwartet: Bei `User2` steht „Tastatur: Test_W“.

## B4. Seb

`Seb` wählen → **Resolve starten als Seb**.
- a) Dein Layout wie vor dem Test (nicht der Umbau aus B3)?
- b) Tastatur wie vor dem Test (nicht `Test_W`; F12 setzt **keinen** Marker)?
- c) Layout-Presets aus dem Archiv da (*Workspace → Layout Presets*)?
- d) Fehler, Warnungen, langsamer Start?

Resolve beenden.

## B5. Wieder User2

`User2` → **Resolve starten als User2**.
- a) Umbau aus B3 da?
- b) Tastatur `Test_W` (F12 setzt einen Marker)?
- c) Layout-Presets da?
- d) Fehler, Warnungen, langsamer Start?

Resolve beenden.

**Schicken:** Antworten a–d aus B4 und B5.

## B6. Sicherungen ansehen

Menü *Ablage → Sicherungen im Explorer zeigen*. Erwartet:
- drei Ordner `<Datum>_<Zeit>_vor_start` (einer je Start aus B3–B5),
- Ordner `profile\Seb\` und `profile\User2\` mit je einem oder mehreren `<Datum>_<Zeit>`-Ordnern
  (früherer Profilstand, angelegt beim Sichern nach dem Beenden).

**Schicken:** Screenshot des Explorer-Fensters (oder die Ordnernamen).

## B7. Warnung bei fehlendem Tastatur-Preset

1. Über den Launcher **als Seb** starten, in *Keyboard Customization* das Preset `Test_W` **löschen**, Resolve beenden.
2. Im Launcher `User2` wählen. Erwartet: orangefarbener Hinweis „Dieses Tastatur-Preset gibt es in Resolve nicht (mehr) …“.
3. **Resolve starten als User2**: Resolve startet normal, die Tastatur bleibt die von Seb. Resolve beenden.

**Schicken:** Screenshot des Hinweises, Antwort zu 3.

## B8. Aufräumen

1. Launcher schließen.
2. Ausgangszustand von Resolve wiederherstellen (Eingabeaufforderung im Quellcode-Ordner):
   ```
   py resolve_snap.py put W0 prefs/UI.preset prefs/user.data.xml prefs/config.user.xml
   ```
3. Profile behalten oder `%APPDATA%\Resolve Profile Launcher\` löschen.

---

## Hinweise

- Liegt der Einstellungsordner woanders, gilt für beide Teile `RESOLVE_PREFS`. Liegt Resolve nicht unter
  `C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe`, für die App die Umgebungsvariable `RESOLVE_APP` auf den
  Pfad zur `Resolve.exe` setzen (Windows-Einstellungen → „Umgebungsvariablen für dieses Konto bearbeiten“), App neu starten.
- Die Registry (`HKCU\Software\Blackmagic Design`) wird bei jedem `snap` als `registry\HKCU_Blackmagic.reg`
  mitgesichert und im `diff` als Text verglichen, aber nie zurückgespielt.
- `snapshots\` und `bericht_*.txt` enthalten echte Einstellungen und gehören nicht ins Repo (`.gitignore`).
