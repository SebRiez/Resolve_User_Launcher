# Test Tastaturbelegung (Resolve 21.2)

Ziel: herausfinden, wo Resolve (1) geänderte Tasten, (2) neue Presets und (3) das aktive Preset speichert,
und beweisen, dass sich das aktive Preset bei beendetem Resolve per Datei umschalten lässt.
Am Ende wird alles wie vorher (Stand K0).

Befehle im Terminal immer aus `~/PycharmProjects/resolve-profile`. **Vor jedem `snap` Resolve beenden.**

## 0 – Ausgangsstand
1. Resolve ist beendet.
2. `python3 resolve_snap.py snap K0`   (gleichzeitig Sicherung für das Aufräumen)

## 1 – Taste in aufSchnitt_01 belegen
1. Resolve starten, ein beliebiges Projekt öffnen.
2. DaVinci Resolve → Keyboard Customization (Opt+Cmd+K). Oben rechts steht „aufSchnitt_01“.
3. Im Suchfeld „Add Marker“ suchen, als zusätzliche Taste **Ctrl+Opt+Shift+F12** eintragen.
   Falls Resolve meldet, dass die Kombination belegt ist: abbrechen und Ctrl+Opt+Shift+F11 nehmen (notieren).
4. **Save** klicken, Fenster schließen, Resolve beenden.
5. `python3 resolve_snap.py snap K1`

## 2 – Neues Preset „Test_User2“
1. Resolve starten, Keyboard Customization öffnen.
2. Über das Menü oben rechts (…) **Save As…** → Name `Test_User2`.
3. In Test_User2 bei „Add Marker“ die Testtaste wieder **entfernen** (damit sich beide Presets unterscheiden). Save.
4. Prüfen: oben rechts steht jetzt „Test_User2“. Resolve beenden.
5. `python3 resolve_snap.py snap K2`

## 3 – Zurück auf aufSchnitt_01
1. Resolve starten, Keyboard Customization: Preset-Auswahl oben rechts → **aufSchnitt_01**. Fenster schließen.
2. Resolve beenden.
3. `python3 resolve_snap.py snap K3`
4. **Claude Bescheid geben.** Claude wertet K0→K1, K1→K2, K2→K3 aus und sagt, welche Datei(en) für die Gegenprobe
   aus K2 zurückkopiert werden (Befehl `python3 resolve_snap.py put K2 …`).

## 4 – Gegenprobe (Umschalten per Datei)
1. `python3 resolve_snap.py kbd Test_User2` (Resolve beendet) – setzt nur die Zeile
   `<CustomKeyboardPreset>` in `config.user.xml`, wie es später der Launcher tut.
2. Resolve starten, Keyboard Customization öffnen.
   - Steht oben „Test_User2“? (ja/nein)
   - Im Projekt Ctrl+Opt+Shift+F12 drücken: Es darf **kein** Marker entstehen. (ja/nein)
3. Resolve beenden. `python3 resolve_snap.py snap K4`. Ergebnis an Claude.

## 5 – Aufräumen
Claude nennt den Befehl `python3 resolve_snap.py put K0 …` für genau die Dateien, die sich im Test geändert haben.
Danach ist Resolve wie vor dem Test (aufSchnitt_01 aktiv, ohne Testtaste, ohne Test_User2).
Jede `put`-Aktion sichert die überschriebenen Dateien vorher in `snapshots/_vor_put_<Zeit>/`.
