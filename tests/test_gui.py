"""Oberfläche offscreen testen – mit Kopien echter Resolve-Dateien, Resolve wird nicht gestartet.

    QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_gui.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import launcher as L  # noqa: E402
import launcher_gui as G  # noqa: E402
import uipreset as up  # noqa: E402
from test_launcher import EXPORT, SNAP, renamed  # noqa: E402

app = QApplication.instance() or QApplication([])


class TestGui(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rplgui_"))
        self.prefs = self.tmp / "prefs"
        self.prefs.mkdir()
        shutil.copy2(SNAP / "V2/prefs/UI.preset", self.prefs / "UI.preset")
        shutil.copy2(SNAP / "X0/prefs/user.data.xml", self.prefs / "user.data.xml")
        shutil.copy2(SNAP / "K3/prefs/config.user.xml", self.prefs / "config.user.xml")
        shutil.copy2(SNAP / "K2/prefs/keyboard.preset.xml", self.prefs / "keyboard.preset.xml")
        (self.prefs / ".version").write_text("Resolve.Version=21.2.0\n")
        os.environ["RESOLVE_PREFS"] = str(self.prefs)
        os.environ["RESOLVE_PROFILE_DIR"] = str(self.tmp / "profile")
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(self.tmp / "qs"))
        self.running = False
        L.resolve_running = lambda: self.running
        self.launched = 0

        def fake_launch():
            self.launched += 1
            self.running = True
        L.launch_resolve = fake_launch
        # Meldungen nicht modal öffnen
        self.questions = []
        QMessageBox.question = lambda *a, **k: (self.questions.append(a[2]), QMessageBox.Yes)[1]
        QMessageBox.information = lambda *a, **k: self.questions.append(a[2])
        QMessageBox.warning = lambda *a, **k: self.questions.append("WARN " + a[2])
        self.w = G.MainWindow()
        self.answers = []
        self.w.ask = lambda frage, werte: self.answers.pop(0)
        L.ASK_HOOK = lambda frage, werte: self.w.ask(frage, werte)
        self.o = self.w.o

    def tearDown(self):
        self.w.timer.stop()
        self.w.close()
        L.ASK_HOOK = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def users(self):
        return [self.w.users.item(i).data(0x0100) for i in range(self.w.users.count())]

    def test_profiles_start_finish(self):
        self.assertFalse(self.w.btn_start.isEnabled())
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.run(L.create_profile, self.o, "Anna", "Seb")
        self.w.refresh()
        self.assertEqual(self.users(), ["Anna", "Seb"])
        self.w.run(lambda: L.archiv_store(self.o, up.read_export(EXPORT)))
        self.assertEqual(self.w.archive.count(), 1)

        # Anna starten: Profil eingesetzt, Resolve "gestartet", Liste gesperrt
        self.w.users.setCurrentRow(0)
        self.assertEqual(self.w.btn_start.text(), "Resolve starten als Anna")
        self.w.start_selected()
        self.assertEqual(self.launched, 1)
        self.w.poll()
        self.assertFalse(self.w.btn_start.isEnabled())
        self.assertFalse(self.w.users.isEnabled())
        self.assertIn("Resolve läuft mit Profil Anna", self.w.banner_text.text())

        # "Resolve" legt neues Preset an und wird beendet -> nach Karenz automatisch gesichert
        ui = up.read_ui(self.prefs / "UI.preset")
        up.write_ui(self.prefs / "UI.preset", [ui[0], ui[1], renamed(ui[1], "Anna_Color")])
        self.running = False
        self.answers = ["parken"]
        for _ in range(G.GRACE_TICKS):
            self.w.poll()
        self.assertIsNone(L.zustand(self.o)["sitzung"])
        self.assertTrue(self.w.btn_start.isEnabled())
        self.assertIn("Profil 'Anna' gesichert", self.w.log.toPlainText())
        self.assertTrue(self.w.parked_box.isVisibleTo(self.w))
        self.assertEqual(self.w.parked.item(0).text(), "Anna_Color")

        # geparktes Preset ins Archiv
        self.w.parked.setCurrentRow(0)
        self.w.parked_to_archive()
        self.assertEqual(sorted(L.archiv_entries(self.o)), ["Anna_Color", "Test_V1"])
        self.assertFalse(L.parked_presets(self.o, "Anna"))

    def test_open_session_banner_and_take(self):
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.run(L.prepare_start, self.o, "Seb")      # Sitzung offen, Resolve nie gelaufen (Absturz)
        self.w.watching = False
        self.w.refresh()
        self.assertIn("nicht abgeschlossen", self.w.banner_text.text())
        self.assertFalse(self.w.btn_take.isHidden())
        self.assertFalse(self.w.btn_start.isEnabled())
        self.w.close_open_session("uebernehmen")
        self.assertIsNone(L.zustand(self.o)["sitzung"])
        self.assertTrue(self.w.btn_start.isEnabled())

    def test_missing_keyboard_preset_warning(self):
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.refresh()
        self.assertNotIn("gibt es in Resolve nicht", self.w.detail_info.text())
        prof = L.load_json(self.o.user("Seb") / "profil.json", {})
        prof["tastatur"]["CustomKeyboardPreset"] = "Geloescht"
        L.save_json(self.o.user("Seb") / "profil.json", prof)
        self.w.refresh()
        self.assertIn("gibt es in Resolve nicht", self.w.detail_info.text())

    def test_resolve_running_without_launcher(self):
        self.w.run(L.create_profile, self.o, "Seb")
        self.running = True
        self.w.poll()
        self.assertIn("ohne Launcher", self.w.banner_text.text())
        self.assertFalse(self.w.btn_start.isEnabled())
        self.assertFalse(self.w.btn_from_resolve.isEnabled())

    def test_window_opened_during_session_finishes(self):
        # Sitzung aus der Kommandozeile gestartet, Fenster erst danach geöffnet
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.run(L.prepare_start, self.o, "Seb")
        self.w.watching = False
        self.running = True
        self.w.poll()
        self.assertTrue(self.w.watching)
        self.running = False
        for _ in range(G.GRACE_TICKS):
            self.w.poll()
        self.assertIsNone(L.zustand(self.o)["sitzung"])

    def test_errors_show_message(self):
        self.w.run(L.create_profile, self.o, "../x")
        self.assertTrue(any(q.startswith("WARN Ungültiger Name") for q in self.questions))
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.run(L.create_profile, self.o, "Seb")
        self.assertTrue(any("gibt es schon" in q for q in self.questions))

    def test_remove_profile_moves_to_backup(self):
        self.w.run(L.create_profile, self.o, "Seb")
        self.w.refresh()
        self.w.users.setCurrentRow(0)
        self.w.remove_profile()
        self.assertEqual(self.users(), [])
        self.assertTrue(any(p.name.startswith("entfernt_Seb_") for p in self.o.sicherung.iterdir()))

    def test_archive_from_resolve_and_remove(self):
        self.w.archive_from_resolve()
        self.assertEqual(list(L.archiv_entries(self.o)), ["Test_V1"])
        self.w.archive.setCurrentRow(0)
        self.w.archive_remove()
        self.assertEqual(list(L.archiv_entries(self.o)), [])
        self.assertTrue(any((self.o.sicherung / "archiv_entfernt").iterdir()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
