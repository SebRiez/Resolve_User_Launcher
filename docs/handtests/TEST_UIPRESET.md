# Test: ganze UI.preset tauschen (Resolve 21.2)

Ziel: Zwei Oberflächen-Stände („Seb“ und „User2“) liegen als komplette `UI.preset` vor. Tauscht man die Datei
bei beendetem Resolve, startet Resolve mit genau diesem Stand – ohne Fehler, ohne Nebenwirkungen.
Am Ende ist alles wie vorher (Stand U0).

Befehle immer aus `~/PycharmProjects/resolve-profile`. **Vor jedem `snap`/`put` Resolve beenden.**

## 0 – Ausgangsstand „Seb“
Schon erledigt: `snap U0` (Claude, 2026-11-28).

## 1 – Oberfläche „User2“ einrichten
1. Resolve starten, Projekt R20_EditorsGuide öffnen, **Edit-Seite**.
2. Auffällig umbauen (notieren, was du änderst):
   - Media Pool auf **Listenansicht**, Spalte „Reel Name“ ganz nach links.
   - **Inspector** einblenden (falls aus) bzw. ausblenden (falls an).
   - Timeline-Ansicht: Spurhöhe deutlich größer.
   - Workspace → Layout Presets → **Save Layout as Preset…** → Name `Test_U2`.
3. Resolve auf der **Edit-Seite** beenden.
4. `python3 resolve_snap.py snap U1`

## 2 – Zurück auf „Seb“ per Dateitausch
1. `python3 resolve_snap.py put U0 prefs/UI.preset`
2. Resolve starten, R20_EditorsGuide öffnen. Prüfen:
   - a) Sieht die Edit-Seite wieder aus wie vor Schritt 1 (Media Pool, Inspector, Spurhöhe)?
   - b) Gibt es unter Workspace → Layout Presets noch `Test_U2`?
   - c) Standardübergang: Clip in der Timeline wählen, **Cmd+T** → entsteht die gewohnte Blende? (danach Cmd+Z)
   - d) Fehlermeldungen, Warnungen, ungewöhnlich langer Start?
3. Resolve beenden. `python3 resolve_snap.py snap U2`

## 3 – Wieder auf „User2“ per Dateitausch
1. `python3 resolve_snap.py put U1 prefs/UI.preset`
2. Resolve starten, R20_EditorsGuide öffnen. Prüfen wie oben a–d, nur umgekehrt:
   Ist der User2-Umbau aus Schritt 1 wieder da?
3. Resolve beenden. `python3 resolve_snap.py snap U3`

## 4 – Ergebnis an Claude, dann aufräumen
Antworten a–d für Schritt 2 und 3 an Claude. Aufräumen:
`python3 resolve_snap.py put U0 prefs/UI.preset` – danach ist die Oberfläche wie vor dem Test.
Liegt `Test_U2` woanders als in UI.preset, nennt Claude den passenden Befehl (oder Preset in Resolve löschen).
