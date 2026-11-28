# Handtest Launcher-Prototyp (Resolve Studio 21.2, Mac)

Ziel: zwei Profile (Seb, User2) mit echtem Resolve im Wechsel, gemeinsames Layout-Preset `Test_V1`.
Sicherung vorher: Schnappschuss `Y0` (Claude, 2026-11-28). Befehle aus `~/PycharmProjects/resolve-profile`.
Resolve startet der Launcher selbst – **nicht** übers Dock starten. Das Terminal wartet, bis Resolve beendet ist.

## 1 – Einrichten (Resolve beendet)
```
python3 launcher.py neu Seb
python3 launcher.py archiv hinzu "export/Test_V1 Workspace.preset"
python3 launcher.py neu User2 --kopie-von Seb
python3 launcher.py status
```

## 2 – User2 einrichten
`python3 launcher.py start User2` → Resolve öffnet sich.
1. Workspace → Layout Presets: steht `Test_V1` da? (ja/nein)
2. Auffällig umbauen: Inspector aus/an, Media Pool Listenansicht mit anderen Spalten.
3. Keyboard Customization: auf das eingebaute Preset **DaVinci Resolve** umstellen.
4. Resolve beenden (Cmd+Q). Terminal meldet „Profil 'User2' gesichert.“

## 3 – Seb
`python3 launcher.py start Seb`
- a) Dein gewohntes Layout? b) Tastatur = aufSchnitt_01? c) `Test_V1` da? d) Fehler/langsam?
- Beenden.

## 4 – Wieder User2
`python3 launcher.py start User2`
- a) Umbau aus Schritt 2 da? b) Tastatur = DaVinci Resolve? c) `Test_V1` da? d) Fehler/langsam?
- Beenden.

## 5 – Ergebnis an Claude
Antworten aus 2–4 und die Ausgabe von `python3 launcher.py status`.

## Aufräumen (wenn gewünscht)
`python3 resolve_snap.py put Y0 prefs/UI.preset prefs/user.data.xml prefs/config.user.xml`
Profile liegen in `~/Library/Application Support/Resolve Profile Launcher/` (löschen oder behalten).
