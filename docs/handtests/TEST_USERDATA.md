# Test: user.data.xml tauschen (gespeicherte Spalten-Layouts, Resolve 21.2)

Ziel: Zwei Stände mit unterschiedlichen gespeicherten Spalten-Layouts. Nach dem Tausch der Datei
(Resolve beendet) zeigt Resolve genau die Layouts des jeweiligen Stands. Am Ende wie vorher (X0).

Befehle aus `~/PycharmProjects/resolve-profile`. **Vor jedem `snap`/`put` Resolve beenden.**

## 0 – Ausgangsstand „Seb“
Schon erledigt: `snap X0` (Claude). Enthält das Spalten-Layout `Test_Seb`.

## 1 – Stand „User2“ anlegen
1. Resolve starten, R20_EditorsGuide, Media Pool in Listenansicht.
2. Rechtsklick auf den Spaltenkopf: Layout **`Test_Seb` löschen** (Delete Column Layout Preset).
3. Spalten deutlich anders anordnen (z. B. nur Clip Name, Duration, FPS sichtbar).
4. Rechtsklick Spaltenkopf → **Create Column Layout** → Name `Test_User2`.
5. Resolve beenden. `python3 resolve_snap.py snap X1`

## 2 – Zurück auf „Seb“
1. `python3 resolve_snap.py put X0 prefs/user.data.xml`
2. Resolve starten, Rechtsklick Spaltenkopf. Prüfen:
   - a) `Test_Seb` vorhanden?  b) `Test_User2` **nicht** vorhanden?
   - c) `Test_Seb` anwenden – stellt es die Spalten um?  d) Fehler / langsamer Start?
3. Resolve beenden. `python3 resolve_snap.py snap X2`

## 3 – Wieder auf „User2“
1. `python3 resolve_snap.py put X1 prefs/user.data.xml`
2. Resolve starten. Prüfen: a) `Test_User2` da? b) `Test_Seb` weg? c) `Test_User2` anwenden wirkt? d) Fehler?
3. Resolve beenden. `python3 resolve_snap.py snap X3`

## 4 – Aufräumen
`python3 resolve_snap.py put X0 prefs/user.data.xml` → `Test_Seb` wieder da, `Test_User2` weg.
Hinweis: Die gerade sichtbare Spaltenanordnung steht in UI.preset, nicht in dieser Datei – sie wird hier nicht getauscht.
