"""Tests für resolve_snap.py mit künstlichen Resolve-Ordnern (läuft auf macOS und Windows, Resolve bleibt unberührt)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import resolve_snap as rs  # noqa: E402

FIX = HERE / "tests" / "fixtures"


class TestSnap(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.prefs = self.tmp / "prefs"
        self.sup = self.tmp / "support"
        (self.sup / "Resolve Disk Database").mkdir(parents=True)
        (self.sup / "Resolve Disk Database" / "riesig.db").write_bytes(b"x")
        (self.sup / "logs").mkdir()
        (self.sup / "logs" / "a.txt").write_text("log")
        self.prefs.mkdir()
        # config.user.xml mit Windows-Zeilenenden und eingebautem Tastatur-Preset
        (self.prefs / "config.user.xml").write_bytes(
            b"<SyncUserConfig>\r\n <KeyboardMappings>0</KeyboardMappings>\r\n <CustomKeyboardPreset/>\r\n</SyncUserConfig>\r\n")
        (self.prefs / "UI.preset").write_bytes((FIX / "V2/prefs/UI.preset").read_bytes())
        (self.prefs / "user.data.xml").write_bytes((FIX / "X0/prefs/user.data.xml").read_bytes())
        (self.prefs / "keyboard.preset.xml").write_bytes((FIX / "K2/prefs/keyboard.preset.xml").read_bytes())
        (self.sup / "einst.reg").write_bytes("Windows Registry Editor 5.00\r\n\"Wert\"=\"alt\"\r\n".encode("utf-16"))
        self.old = rs.PREFS, rs.SNAPS, rs.sources, rs.resolve_running, rs.HERE
        rs.PREFS, rs.SNAPS, rs.HERE = self.prefs, self.tmp / "snapshots", self.tmp
        rs.sources = lambda: {"prefs": self.prefs, "appsupport": self.sup}
        rs.resolve_running = lambda: False

    def tearDown(self):
        rs.PREFS, rs.SNAPS, rs.sources, rs.resolve_running, rs.HERE = self.old

    def quiet(self, fn, *a):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            fn(*a)
        return out.getvalue()

    def test_snap_diff_put(self):
        self.quiet(rs.snap, "A", False)
        a = self.tmp / "snapshots" / "A"
        self.assertTrue((a / "prefs" / "UI.preset").exists())
        self.assertFalse((a / "appsupport" / "Resolve Disk Database").exists())
        self.assertFalse((a / "appsupport" / "logs").exists())
        q = json.loads((a / "_quellen.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(q["prefs"]), self.prefs)
        # Änderung: user.data.xml und UTF-16-Datei
        (self.prefs / "user.data.xml").write_bytes((FIX / "X1/prefs/user.data.xml").read_bytes())
        (self.sup / "einst.reg").write_bytes("Windows Registry Editor 5.00\r\n\"Wert\"=\"neu\"\r\n".encode("utf-16"))
        self.quiet(rs.snap, "B", False)
        self.quiet(rs.diff, "A", "B", 60)
        rep = (self.tmp / "bericht_A_B.txt").read_text(encoding="utf-8")
        self.assertIn("== prefs/user.data.xml", rep)
        self.assertIn('+"Wert"="neu"', rep)            # UTF-16 als Text verglichen
        self.assertNotIn("UI.preset", rep)
        # zurückspielen, auch mit Backslash-Pfad wie unter Windows getippt
        self.quiet(rs.put, "A", ["prefs\\user.data.xml"])
        self.assertEqual((self.prefs / "user.data.xml").read_bytes(), (FIX / "X0/prefs/user.data.xml").read_bytes())
        with self.assertRaises(SystemExit):
            rs.put("A", ["registry/HKCU_Blackmagic.reg"])

    def test_kbd_keeps_crlf(self):
        self.quiet(rs.set_keyboard, "Test_K1")
        b = (self.prefs / "config.user.xml").read_bytes()
        self.assertIn(b"<CustomKeyboardPreset>Test_K1</CustomKeyboardPreset>\r\n", b)
        self.assertEqual(b.count(b"\r\n"), 4)
        self.assertNotIn(b"\r\r", b)

    def test_ui_roundtrip_exact(self):
        cur = self.tmp / "cur.preset"
        import uipreset as up
        up.write_ui(cur, up.read_ui(FIX / "V2/prefs/UI.preset")[:1])
        self.quiet(rs.build_ui, cur, [FIX / "export" / "Test_V1 Workspace.preset"])
        entries = up.read_ui(self.prefs / "UI.preset")
        self.assertEqual([e.name for e in entries], ["__CurrentPreset", "Test_V1"])
        self.assertNotIn(b"\r", (self.prefs / "UI.preset").read_bytes())

    def test_db_path(self):
        self.assertEqual(rs.db_path(r"C:\Users\seb\Resolve Library:1:x"), r"C:\Users\seb\Resolve Library")
        self.assertEqual(rs.db_path(r"D:/Projekte/Lib"), r"D:/Projekte/Lib")
        self.assertEqual(rs.db_path("/Users/seb/Documents/Resolve Project Library:1"), "/Users/seb/Documents/Resolve Project Library")


if __name__ == "__main__":
    unittest.main(verbosity=1)
