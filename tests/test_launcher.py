"""Tests für uipreset.py und launcher.py – mit Kopien echter Resolve-Dateien (snapshots/), Resolve bleibt unberührt.

    python3 tests/test_launcher.py
"""
from __future__ import annotations

import contextlib
import glob
import io
import os
import shutil
import socket
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import launcher as L  # noqa: E402
import uipreset as up  # noqa: E402

SNAP = HERE / "tests" / "fixtures"   # Auszüge echter Resolve-Dateien (aus snapshots/)
EXPORT = SNAP / "export" / "Test_V1 Workspace.preset"


def renamed(entry: up.Entry, name: str) -> up.Entry:
    """Gleicher Inhalt unter anderem Namen (für 'neue Presets')."""
    old_len = struct.unpack_from(">I", entry.raw, 0)[0]
    n = name.encode("utf-16-be")
    return up.Entry(name, struct.pack(">I", len(n)) + n + entry.raw[4 + old_len:])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rpl_"))
        self.prefs = self.tmp / "prefs"
        self.root = self.tmp / "profile"
        self.prefs.mkdir()
        # Ausgangslage: Resolve-Stand mit Preset Test_V1, Tastatur mit aufSchnitt_01 + Test_User2
        shutil.copy2(SNAP / "V2/prefs/UI.preset", self.prefs / "UI.preset")
        shutil.copy2(SNAP / "X0/prefs/user.data.xml", self.prefs / "user.data.xml")
        shutil.copy2(SNAP / "K3/prefs/config.user.xml", self.prefs / "config.user.xml")
        shutil.copy2(SNAP / "K2/prefs/keyboard.preset.xml", self.prefs / "keyboard.preset.xml")
        (self.prefs / ".version").write_text("Resolve.Version=21.2.0\n")
        os.environ["RESOLVE_PREFS"] = str(self.prefs)
        os.environ["RESOLVE_PROFILE_DIR"] = str(self.root)
        self.running = False
        L.resolve_running = lambda: self.running

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *argv, rc=0) -> str:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(out):
            got = L.main(list(argv))
        text = out.getvalue() + err.getvalue()
        self.assertEqual(got, rc, f"Rückgabe {got} statt {rc} für {argv}:\n{text}")
        return text

    def ui(self) -> list[up.Entry]:
        return up.read_ui(self.prefs / "UI.preset")

    def keyboard(self) -> str:
        return L.keyboard_get(self.prefs / "config.user.xml")["CustomKeyboardPreset"]

    def current_of(self, snap: str) -> up.Entry:
        return up.read_ui(SNAP / snap / "prefs/UI.preset")[0]


class TestFormat(unittest.TestCase):
    def test_all_snapshots_roundtrip(self):
        files = sorted(glob.glob(str(SNAP / "*/prefs/UI.preset")))
        self.assertGreater(len(files), 10)
        with tempfile.TemporaryDirectory() as t:
            for f in files:
                entries = up.read_ui(Path(f))
                out = Path(t) / "UI.preset"
                up.write_ui(out, entries)
                self.assertEqual(out.read_text(), Path(f).read_text(), f)

    def test_export_roundtrip_and_identity(self):
        e = up.read_export(EXPORT)
        self.assertEqual(e.name, "Test_V1")
        self.assertEqual(up.read_ui(SNAP / "V2/prefs/UI.preset")[1].raw, e.raw)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / up.export_filename(e.name)
            up.write_export(out, e)
            self.assertEqual(out.read_text(), EXPORT.read_text())

    def test_broken_files(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "UI.preset"
            good = (SNAP / "V2/prefs/UI.preset").read_text()
            for bad in ("Falsch\n00", good[:-10], good.replace("UI_Persistence", "UI_Persistence\nzz", 1)):
                p.write_text(bad)
                with self.assertRaises(up.FormatError):
                    up.read_ui(p)


class TestLauncher(Base):
    def test_full_cycle(self):
        # Profil Seb aus aktuellem Stand, Test_V1 ins Archiv
        out = self.run_cli("neu", "Seb")
        self.assertIn("nicht im Archiv: Test_V1", out)
        self.run_cli("archiv", "aus-aktuell")
        self.assertEqual(list(L.archiv_entries(L.Orte(self.root, self.prefs))), ["Test_V1"])

        # Anna = Kopie, dann eigenes Layout (User2) und eigene Tastatur
        self.run_cli("neu", "Anna", "--kopie-von", "Seb")
        anna = self.root / "user/Anna"
        up.write_ui(anna / "current.preset", [self.current_of("U1")])
        shutil.copy2(SNAP / "X1/prefs/user.data.xml", anna / "user.data.xml")
        prof = L.load_json(anna / "profil.json", {})
        prof["tastatur"]["CustomKeyboardPreset"] = "Test_User2"
        L.save_json(anna / "profil.json", prof)

        # Start Anna (ohne Resolve): Dateien müssen Annas Stand + Archiv enthalten
        self.run_cli("start", "Anna", "--ohne-resolve")
        ui = self.ui()
        self.assertEqual([e.name for e in ui], ["__CurrentPreset", "Test_V1"])
        self.assertEqual(ui[0].raw, self.current_of("U1").raw)
        self.assertEqual((self.prefs / "user.data.xml").read_bytes(), (SNAP / "X1/prefs/user.data.xml").read_bytes())
        self.assertEqual(self.keyboard(), "Test_User2")
        self.assertTrue((anna / ".sperre.json").exists())

        # "Resolve" ändert Oberfläche und legt ein neues Preset an
        up.write_ui(self.prefs / "UI.preset", [self.current_of("U3"), ui[1], renamed(ui[1], "Anna_Color")])
        self.running = True
        self.run_cli("ende", rc=1)                       # Resolve läuft noch -> Abbruch
        self.running = False
        self.run_cli("ende", "--neue", "parken")
        self.assertEqual(up.read_ui(anna / "current.preset")[0].raw, self.current_of("U3").raw)
        self.assertTrue((anna / "neue_presets/Anna_Color Workspace.preset").exists())
        self.assertFalse((anna / ".sperre.json").exists())
        self.assertEqual(L.load_json(anna / "profil.json", {})["tastatur"]["CustomKeyboardPreset"], "Test_User2")

        # Start Seb: Seb-Stand, Archiv ohne das geparkte Preset, Tastatur aufSchnitt_01
        self.run_cli("start", "Seb", "--ohne-resolve")
        ui = self.ui()
        self.assertEqual(ui[0].raw, self.current_of("V2").raw)
        self.assertEqual([e.name for e in ui], ["__CurrentPreset", "Test_V1"])
        self.assertEqual(self.keyboard(), "aufSchnitt_01")
        self.assertEqual((self.prefs / "user.data.xml").read_bytes(), (SNAP / "X0/prefs/user.data.xml").read_bytes())
        self.run_cli("ende")
        self.assertIn("Anna", self.run_cli("status"))

    def test_new_preset_to_archive_and_deleted_hint(self):
        self.run_cli("neu", "Seb")
        self.run_cli("archiv", "hinzu", str(EXPORT))
        self.run_cli("start", "Seb", "--ohne-resolve")
        cur = self.ui()[0]
        up.write_ui(self.prefs / "UI.preset", [cur, renamed(cur, "Grading")])   # Test_V1 gelöscht, Grading neu
        out = self.run_cli("ende", "--neue", "archiv")
        self.assertIn("in Resolve gelöscht", out)
        self.assertEqual(sorted(L.archiv_entries(L.Orte(self.root, self.prefs))), ["Grading", "Test_V1"])

    def test_crash_needs_decision(self):
        self.run_cli("neu", "Seb")
        self.run_cli("start", "Seb", "--ohne-resolve")
        # kein 'ende' (Absturz): neuer Start ohne Entscheidung bricht ab, Dateien unverändert
        before = (self.prefs / "UI.preset").read_bytes()
        out = self.run_cli("start", "Seb", "--ohne-resolve", rc=1)
        self.assertIn("--offene", out)
        self.assertEqual((self.prefs / "UI.preset").read_bytes(), before)
        self.run_cli("start", "Seb", "--ohne-resolve", "--offene", "verwerfen")

    def test_foreign_use_detected(self):
        self.run_cli("neu", "Seb")
        self.run_cli("neu", "Anna", "--kopie-von", "Seb")
        self.run_cli("start", "Seb", "--ohne-resolve")
        self.run_cli("ende")
        up.write_ui(self.prefs / "UI.preset", [self.current_of("U1")])      # Resolve ohne Launcher benutzt
        out = self.run_cli("start", "Anna", "--ohne-resolve", rc=1)
        self.assertIn("ohne Launcher", out)
        self.run_cli("start", "Anna", "--ohne-resolve", "--fremd", "uebernehmen")
        seb = up.read_ui(self.root / "user/Seb/current.preset")[0]
        self.assertEqual(seb.raw, self.current_of("U1").raw)              # gehört Seb

    def test_lock_other_host(self):
        self.run_cli("neu", "Seb")
        L.save_json(self.root / "user/Seb/.sperre.json", {"rechner": "anderer-mac", "seit": "x"})
        self.assertIn("anderer-mac", self.run_cli("start", "Seb", "--ohne-resolve", rc=1))

    def test_resolve_running_blocks(self):
        self.run_cli("neu", "Seb")
        self.running = True
        before = (self.prefs / "UI.preset").read_bytes()
        self.run_cli("start", "Seb", "--ohne-resolve", rc=1)
        self.run_cli("neu", "Anna", rc=1)
        self.assertEqual((self.prefs / "UI.preset").read_bytes(), before)

    def test_unknown_keyboard_keeps_config(self):
        self.run_cli("neu", "Seb")
        prof = L.load_json(self.root / "user/Seb/profil.json", {})
        prof["tastatur"]["CustomKeyboardPreset"] = "Gibt_es_nicht"
        L.save_json(self.root / "user/Seb/profil.json", prof)
        out = self.run_cli("start", "Seb", "--ohne-resolve")
        self.assertIn("Gibt_es_nicht", out)
        self.assertEqual(self.keyboard(), "aufSchnitt_01")

    def test_keyboard_presets_exact(self):
        """Preset-Namen werden exakt gelesen – Teilnamen gelten nicht als vorhanden."""
        import keyboardpreset as kp
        p = kp.read_presets(SNAP / "K2/prefs/keyboard.preset.xml")
        self.assertEqual(list(p), ["aufSchnitt_01", "Test_User2"])
        self.assertEqual(p["Test_User2"].base, "DaVinci Resolve")
        self.assertGreater(len(p["Test_User2"].commands), 1000)
        o = L.Orte(self.root, self.prefs)
        self.assertTrue(L.keyboard_known(o, "Test_User2"))
        self.assertFalse(L.keyboard_known(o, "Test_User"))          # früher: Treffer per Teilstring
        self.assertFalse(L.keyboard_known(o, "Add Marker"))         # Befehlsname, kein Preset
        self.assertEqual(L.keyboard_presets(o), ["aufSchnitt_01", "Test_User2"])
        self.assertTrue(L.keyboard_missing(o, {"tastatur": {"CustomKeyboardPreset": "Weg"}}))
        self.assertFalse(L.keyboard_missing(o, {"tastatur": {"KeyboardMappings": "0", "CustomKeyboardPreset": ""}}))
        self.assertIn("Tastatur-Presets in Resolve: aufSchnitt_01, Test_User2", self.run_cli("status"))

    def test_keyboard_unknown_format_falls_back(self):
        """Unbekanntes Format (z. B. nach Update): Rückfall auf einfache Suche, Hinweis, kein Absturz."""
        import keyboardpreset as kp
        f = self.prefs / "keyboard.preset.xml"
        hexdata = "00000002" + "Test_User2".encode("utf-16-be").hex()      # Version 2 = unbekannt
        f.write_text(f"<SmKeyboardPresetList><PresetListBA>{hexdata}</PresetListBA></SmKeyboardPresetList>")
        with self.assertRaises(kp.InvalidPreset):
            kp.read_presets(f)
        o = L.Orte(self.root, self.prefs)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(L.keyboard_known(o, "Test_User2"))
        self.assertIn("vereinfachte Prüfung", out.getvalue())
        self.assertIsNone(L.keyboard_presets(o))
        self.assertFalse(L.keyboard_missing(o, {"tastatur": {"CustomKeyboardPreset": "Weg"}}))   # unbekannt ≠ fehlt
        for bad in ("kein xml", "<Falsch/>", "<SmKeyboardPresetList><PresetListBA>0000000</PresetListBA></SmKeyboardPresetList>"):
            f.write_text(bad)
            with self.assertRaises(kp.InvalidPreset):
                kp.read_presets(f)

    def test_builtin_keyboard_roundtrip(self):
        # Resolve schreibt beim eingebauten Preset KeyboardMappings=0 und <CustomKeyboardPreset/>
        self.run_cli("neu", "Seb")
        self.run_cli("neu", "User2", "--kopie-von", "Seb")
        self.run_cli("start", "User2", "--ohne-resolve")
        cfg = self.prefs / "config.user.xml"
        txt = cfg.read_text()
        txt = txt.replace("<KeyboardMappings>-1</KeyboardMappings>", "<KeyboardMappings>0</KeyboardMappings>")
        txt = txt.replace("<CustomKeyboardPreset>aufSchnitt_01</CustomKeyboardPreset>", "<CustomKeyboardPreset/>")
        cfg.write_text(txt)
        self.run_cli("ende")
        self.assertEqual(L.load_json(self.root / "user/User2/profil.json", {})["tastatur"],
                         {"KeyboardMappings": "0", "CustomKeyboardPreset": ""})
        self.assertIn("DaVinci Resolve (eingebaut)", self.run_cli("status"))
        self.run_cli("start", "Seb", "--ohne-resolve")
        self.assertIn("<KeyboardMappings>-1</KeyboardMappings>", cfg.read_text())
        self.assertEqual(self.keyboard(), "aufSchnitt_01")
        self.run_cli("ende")
        self.run_cli("start", "User2", "--ohne-resolve")
        self.assertIn("<KeyboardMappings>0</KeyboardMappings>", cfg.read_text())
        self.assertIn("<CustomKeyboardPreset/>", cfg.read_text())
        # sonst nichts an config.user.xml verändert
        other = [l for l in cfg.read_text().splitlines() if "Keyboard" not in l]
        self.assertEqual(other, [l for l in txt.splitlines() if "Keyboard" not in l])

    def test_backups_rotate(self):
        self.run_cli("neu", "Seb")
        o = L.Orte(self.root, self.prefs)
        for _ in range(L.KEEP_BACKUPS + 5):
            L.backup(o, "t")
        self.assertEqual(len(list(o.sicherung.iterdir())), L.KEEP_BACKUPS)

    def test_rotation_keeps_removed_and_newest(self):
        """Aufräumen löscht nie entfernte Profile, entfernte Presets oder die neue Sicherung."""
        o = L.Orte(self.root, self.prefs)
        (o.sicherung / "archiv_entfernt").mkdir(parents=True)
        (o.sicherung / "archiv_entfernt" / "x Workspace.preset").write_text("x")
        for i in range(L.KEEP_BACKUPS + 3):
            (o.sicherung / f"entfernt_User{i:02}_20261130_100000").mkdir()
        (o.sicherung / "profile" / "Seb" / "20261130_100000").mkdir(parents=True)
        for _ in range(L.KEEP_BACKUPS + 2):
            newest = L.backup(o, "vor_start")
        names = [p.name for p in o.sicherung.iterdir()]
        self.assertIn("archiv_entfernt", names)
        self.assertIn("profile", names)
        self.assertEqual(sum(n.startswith("entfernt_") for n in names), L.KEEP_BACKUPS + 3)
        self.assertEqual(sum(bool(L.BACKUP_RE.match(n)) for n in names), L.KEEP_BACKUPS)
        self.assertTrue(newest.is_dir())

    def test_profile_versions_kept(self):
        """Vor dem Überschreiben eines Profils wird der alte Stand gesichert (begrenzt je User)."""
        self.run_cli("neu", "Seb")
        o = L.Orte(self.root, self.prefs)
        first = (o.user("Seb") / "user.data.xml").read_bytes()
        self.run_cli("start", "Seb", "--ohne-resolve")
        shutil.copy2(SNAP / "X1/prefs/user.data.xml", self.prefs / "user.data.xml")
        self.run_cli("ende")
        hist = o.sicherung / "profile" / "Seb"
        stands = sorted(hist.iterdir())
        self.assertEqual(len(stands), 1)
        self.assertEqual((stands[0] / "user.data.xml").read_bytes(), first)
        self.assertTrue((stands[0] / "current.preset").exists())
        self.assertTrue((stands[0] / "profil.json").exists())
        self.assertNotEqual((o.user("Seb") / "user.data.xml").read_bytes(), first)
        for _ in range(L.KEEP_PROFILE_VERSIONS + 3):
            L.backup_profile(o, "Seb")
        self.assertEqual(len(list(hist.iterdir())), L.KEEP_PROFILE_VERSIONS)
        # kaputte UI.preset beim Sichern: Profil und Verlauf bleiben unangetastet
        self.run_cli("start", "Seb", "--ohne-resolve")
        (self.prefs / "UI.preset").write_text("UI_Persistence\n0000000300000001")
        before = (o.user("Seb") / "current.preset").read_bytes()
        self.run_cli("ende", rc=1)
        self.assertEqual((o.user("Seb") / "current.preset").read_bytes(), before)
        self.assertEqual(len(list(hist.iterdir())), L.KEEP_PROFILE_VERSIONS)

    def test_broken_ui_preset_aborts(self):
        self.run_cli("neu", "Seb")
        (self.prefs / "UI.preset").write_text("UI_Persistence\n0000000300000001")
        self.run_cli("ende", rc=1)                                 # keine Sitzung
        self.run_cli("start", "Seb", "--ohne-resolve", "--fremd", "uebernehmen", rc=1)
        self.assertTrue((self.root / "user/Seb/current.preset").exists())

    def test_bad_names(self):
        for bad in ("../x", "", "a/b", ".versteckt"):
            self.run_cli("neu", bad, rc=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
