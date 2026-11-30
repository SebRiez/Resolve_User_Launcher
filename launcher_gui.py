#!/usr/bin/env python3
"""Oberfläche für den Resolve Profil-Launcher (PySide6). Logik: launcher.py.

    .venv/bin/python launcher_gui.py
"""
from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QFont, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSplitter, QVBoxLayout, QWidget,
)

import launcher as L
import uipreset as up

POLL_MS = 1500
GRACE_TICKS = 2          # nach dem Beenden kurz warten, bis Resolve fertig geschrieben hat
START_TIMEOUT_TICKS = 60  # ~90 s: so lange darf Resolve zum Starten brauchen

LABELS = {"uebernehmen": "Übernehmen", "verwerfen": "Verwerfen", "abbrechen": "Abbrechen",
          "archiv": "Ins Archiv", "parken": "Parken"}


class NewProfileDialog(QDialog):
    def __init__(self, parent, users: list[str], resolve_running: bool):
        super().__init__(parent)
        self.setWindowTitle("Neues Profil")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Name:"))
        self.name = QLineEdit()
        self.name.setObjectName("neu_name")
        self.name.setPlaceholderText("z. B. Anna")
        lay.addWidget(self.name)
        lay.addSpacing(6)
        lay.addWidget(QLabel("Startpunkt:"))
        self.from_current = QRadioButton("Aktuelle Resolve-Einstellungen")
        self.from_copy = QRadioButton("Kopie von")
        grp = QButtonGroup(self)
        grp.addButton(self.from_current)
        grp.addButton(self.from_copy)
        self.copy_of = QComboBox()
        self.copy_of.addItems(users)
        row = QHBoxLayout()
        row.addWidget(self.from_copy)
        row.addWidget(self.copy_of, 1)
        lay.addWidget(self.from_current)
        lay.addLayout(row)
        hint = QLabel()
        hint.setWordWrap(True)
        hint.setStyleSheet("color: palette(placeholder-text);")
        lay.addWidget(hint)
        if resolve_running:
            self.from_current.setEnabled(False)
            hint.setText("Aktuelle Einstellungen erst, wenn Resolve beendet ist.")
        if not users:
            self.from_copy.setEnabled(False)
            self.copy_of.setEnabled(False)
        (self.from_copy if resolve_running and users else self.from_current).setChecked(True)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Anlegen")
        bb.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def result_values(self) -> tuple[str, str | None]:
        return self.name.text().strip(), (self.copy_of.currentText() if self.from_copy.isChecked() else None)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Resolve Profile")
        self.resize(820, 560)
        self.settings = QSettings("aufSchnitt", "ResolveProfileLauncher")
        root = self.settings.value("ablage") or os.environ.get("RESOLVE_PROFILE_DIR") or str(L.default_root())
        prefs = os.environ.get("RESOLVE_PREFS") or str(L.default_prefs())
        self.o = L.Orte(Path(root), Path(prefs))
        self.watching = False        # wir haben Resolve gestartet bzw. laufen sehen
        self.seen_running = False
        self.idle_ticks = 0
        self.start_ticks = 0
        self.finishing = False
        L.ASK_HOOK = self.ask

        self._build_menu()
        self._build_ui()
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        QTimer.singleShot(0, self.poll)

    # ---------------------------------------------------------- Aufbau
    def _build_menu(self):
        m = self.menuBar().addMenu("Ablage")
        a = QAction("Ablageordner wählen …", self)
        a.triggered.connect(self.choose_root)
        m.addAction(a)
        a = QAction(f"Ablage im {FILE_BROWSER} zeigen", self)
        a.triggered.connect(lambda: self.reveal(self.o.root))
        m.addAction(a)
        a = QAction(f"Sicherungen im {FILE_BROWSER} zeigen", self)
        a.triggered.connect(lambda: self.reveal(self.o.sicherung))
        m.addAction(a)
        m.addSeparator()
        a = QAction("Aktualisieren", self)
        a.setShortcut(QKeySequence.Refresh)
        a.triggered.connect(self.refresh)
        m.addAction(a)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(14, 12, 14, 10)
        outer.setSpacing(10)

        # Sitzungs-Hinweis (nur sichtbar, wenn etwas läuft oder offen ist)
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        self.banner.setFrameShape(QFrame.StyledPanel)
        bl = QHBoxLayout(self.banner)
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        bl.addWidget(self.banner_text, 1)
        self.btn_take = QPushButton("Übernehmen")
        self.btn_take.clicked.connect(lambda: self.close_open_session("uebernehmen"))
        self.btn_drop = QPushButton("Verwerfen")
        self.btn_drop.clicked.connect(lambda: self.close_open_session("verwerfen"))
        bl.addWidget(self.btn_take)
        bl.addWidget(self.btn_drop)
        self.banner.hide()
        outer.addWidget(self.banner)

        split = QSplitter(Qt.Horizontal)
        outer.addWidget(split, 1)

        # links: Profile
        left = QGroupBox("Profile")
        ll = QVBoxLayout(left)
        self.users = QListWidget()
        self.users.setObjectName("users")
        self.users.currentItemChanged.connect(lambda *_: self.show_details())
        self.users.itemDoubleClicked.connect(lambda *_: self.start_selected())
        ll.addWidget(self.users, 1)
        row = QHBoxLayout()
        self.btn_new = QPushButton("Neu …")
        self.btn_new.clicked.connect(self.new_profile)
        self.btn_remove = QPushButton("Entfernen …")
        self.btn_remove.clicked.connect(self.remove_profile)
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_remove)
        row.addStretch(1)
        ll.addLayout(row)
        split.addWidget(left)

        # rechts: Details + Start + Archiv
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.detail_name = QLabel("–")
        f = self.detail_name.font()
        f.setPointSize(f.pointSize() + 7)
        f.setWeight(QFont.DemiBold)
        self.detail_name.setFont(f)
        rl.addWidget(self.detail_name)
        self.detail_info = QLabel()
        self.detail_info.setTextFormat(Qt.RichText)
        rl.addWidget(self.detail_info)
        self.btn_start = QPushButton("Resolve starten")
        self.btn_start.setObjectName("start")
        self.btn_start.setDefault(True)
        self.btn_start.setMinimumHeight(40)
        self.btn_start.clicked.connect(self.start_selected)
        rl.addWidget(self.btn_start)

        self.parked_box = QGroupBox("Geparkte Layout-Presets dieses Profils")
        pl = QVBoxLayout(self.parked_box)
        self.parked = QListWidget()
        self.parked.setMaximumHeight(90)
        pl.addWidget(self.parked)
        prow = QHBoxLayout()
        b = QPushButton("Ins Archiv")
        b.clicked.connect(self.parked_to_archive)
        prow.addWidget(b)
        b = QPushButton("Verwerfen")
        b.clicked.connect(self.parked_discard)
        prow.addWidget(b)
        prow.addStretch(1)
        pl.addLayout(prow)
        rl.addWidget(self.parked_box)

        arch = QGroupBox("Layout-Archiv (für alle Profile)")
        al = QVBoxLayout(arch)
        self.archive = QListWidget()
        self.archive.setObjectName("archive")
        al.addWidget(self.archive, 1)
        arow = QHBoxLayout()
        b = QPushButton("Hinzufügen …")
        b.setToolTip("Exportierte Layout-Presets (… Workspace.preset) hinzufügen")
        b.clicked.connect(self.archive_add)
        arow.addWidget(b)
        self.btn_from_resolve = QPushButton("Aus Resolve übernehmen")
        self.btn_from_resolve.setToolTip("Layout-Presets aus den aktuellen Resolve-Einstellungen ins Archiv")
        self.btn_from_resolve.clicked.connect(self.archive_from_resolve)
        arow.addWidget(self.btn_from_resolve)
        b = QPushButton("Entfernen …")
        b.clicked.connect(self.archive_remove)
        arow.addWidget(b)
        arow.addStretch(1)
        al.addLayout(arow)
        rl.addWidget(arch, 1)
        split.addWidget(right)
        split.setSizes([260, 560])

        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(80)
        self.log.setPlaceholderText("Protokoll")
        outer.addWidget(self.log)
        self.status = QLabel()
        self.statusBar().addWidget(self.status, 1)

    # ---------------------------------------------------------- Hilfen
    def run(self, fn, *args, **kw):
        """Launcher-Funktion ausführen, Ausgabe ins Protokoll, Fehler als Meldung."""
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                result = fn(*args, **kw)
            ok = True
        except (L.Abbruch, up.FormatError, OSError) as e:
            result, ok = None, False
            buf.write(f"Abbruch: {e}\n")
            QMessageBox.warning(self, "Resolve Profile", str(e))
        text = buf.getvalue().strip()
        if text:
            self.log.appendPlainText(text)
            warn = [l for l in text.splitlines() if l.startswith(("Warnung", "Hinweis"))]
            if warn and ok:
                QMessageBox.information(self, "Resolve Profile", "\n\n".join(warn))
        self.refresh()
        return result if ok else None, ok

    def ask(self, frage: str, werte: list[str]) -> str:
        box = QMessageBox(self)
        box.setWindowTitle("Resolve Profile")
        box.setIcon(QMessageBox.Question)
        box.setText(frage)
        buttons = {}
        for w in werte:
            role = QMessageBox.RejectRole if w == "abbrechen" else QMessageBox.AcceptRole
            buttons[box.addButton(LABELS.get(w, w), role)] = w
        if "abbrechen" in werte:
            box.setEscapeButton(next(b for b, w in buttons.items() if w == "abbrechen"))
        box.exec()
        return buttons.get(box.clickedButton(), werte[-1])

    def selected_user(self) -> str | None:
        it = self.users.currentItem()
        return it.data(Qt.UserRole) if it else None

    def reveal(self, path: Path):
        path.mkdir(parents=True, exist_ok=True)
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)])
        elif os.name == "nt":
            os.startfile(str(path))

    # ---------------------------------------------------------- Anzeige
    def refresh(self):
        cur = self.selected_user()
        self.users.blockSignals(True)
        self.users.clear()
        z = L.zustand(self.o)
        active = (z.get("sitzung") or {}).get("user")
        for u in L.list_users(self.o):
            prof = L.load_json(self.o.user(u) / "profil.json", {})
            mark = "  ● läuft" if u == active else ""
            it = QListWidgetItem(f"{u}{mark}\n{L.keyboard_label(prof)}")
            it.setData(Qt.UserRole, u)
            self.users.addItem(it)
            want = active or cur or (z.get("zuletzt") or {}).get("user")
            if u == want:
                self.users.setCurrentItem(it)
        if self.users.currentItem() is None and self.users.count():
            self.users.setCurrentRow(0)
        self.users.blockSignals(False)

        self.archive.clear()
        for name, (p, e) in L.archiv_entries(self.o).items():
            it = QListWidgetItem(name)
            it.setToolTip(p.name)
            it.setData(Qt.UserRole, name)
            self.archive.addItem(it)
        self.show_details()
        self.update_state()

    def show_details(self):
        u = self.selected_user()
        self.btn_remove.setEnabled(u is not None)
        if not u:
            self.detail_name.setText("Kein Profil")
            self.detail_info.setText("Lege mit <b>Neu …</b> das erste Profil an.")
            self.parked_box.hide()
            self.update_state()
            return
        prof = L.load_json(self.o.user(u) / "profil.json", {})
        lock = L.load_json(L.lock_path(self.o, u), None)
        self.detail_name.setText(u)
        info = [f"Tastatur: <b>{L.keyboard_label(prof)}</b>",
                f"Zuletzt gesichert: {prof.get('gespeichert', '–')}"]
        if L.keyboard_missing(self.o, prof):
            info.append("<span style='color:#b45309'>Dieses Tastatur-Preset gibt es in Resolve nicht (mehr). "
                        "Beim Start bleibt die Tastatur unverändert.</span>")
        if lock and lock.get("rechner") != L.socket.gethostname():   # eigene Sitzung zeigt das Banner
            info.append(f"<span style='color:#b45309'>Geöffnet auf {lock.get('rechner')} seit {lock.get('seit')}</span>")
        self.detail_info.setText("<br>".join(info))
        parked = L.parked_presets(self.o, u)
        self.parked.clear()
        for p in parked:
            it = QListWidgetItem(p.name.removesuffix(" Workspace.preset"))
            it.setData(Qt.UserRole, str(p))
            self.parked.addItem(it)
        self.parked_box.setVisible(bool(parked))
        self.update_state()

    def update_state(self):
        running = L.resolve_running()
        z = L.zustand(self.o)
        s = z.get("sitzung")
        u = self.selected_user()
        self.btn_take.hide()
        self.btn_drop.hide()
        if s and (running or self.watching):
            self.banner_text.setText(
                f"<b>Resolve läuft mit Profil {s['user']}</b> (seit {s['start'][11:16]}). "
                "Nach dem Beenden wird das Profil automatisch gesichert – dieses Fenster bitte offen lassen.")
            self.banner.show()
        elif s:
            self.banner_text.setText(
                f"<b>Sitzung von {s['user']} nicht abgeschlossen</b> (Start {s['start'][11:16]}) – "
                "Absturz oder ohne Launcher beendet. Den letzten Stand ins Profil übernehmen?")
            self.btn_take.show()
            self.btn_drop.show()
            self.banner.show()
        elif running:
            self.banner_text.setText("<b>Resolve läuft ohne Launcher.</b> Zum Wechseln des Profils Resolve beenden.")
            self.banner.show()
        else:
            self.banner.hide()
        busy = running or bool(s)
        self.btn_start.setEnabled(bool(u) and not busy and not self.finishing)
        self.btn_start.setText(f"Resolve starten als {u}" if u else "Resolve starten")
        self.btn_from_resolve.setEnabled(not running)
        self.users.setEnabled(not (s and (running or self.watching)))
        self.status.setText(f"Resolve {L.resolve_version(self.o)} · {'läuft' if running else 'beendet'} · "
                            f"Ablage: {self.o.root} · Launcher {L.__version__}")

    # ---------------------------------------------------------- Sitzung
    def start_selected(self):
        u = self.selected_user()
        if not u or not self.btn_start.isEnabled():
            return
        _, ok = self.run(L.prepare_start, self.o, u)
        if not ok:
            return
        _, ok = self.run(L.launch_resolve)
        self.watching = True
        self.seen_running = False
        self.start_ticks = 0
        self.idle_ticks = 0
        if not ok:
            self.log.appendPlainText("Resolve bitte selbst starten. Die Sitzung ist offen.")
        self.update_state()

    def poll(self):
        if self.finishing:
            return
        running = L.resolve_running()
        s = L.zustand(self.o).get("sitzung")
        if s and running and not self.watching:
            self.watching = True            # z. B. Fenster nach dem Start geöffnet
            self.seen_running = True
        if self.watching and s:
            if running:
                self.seen_running = True
                self.idle_ticks = 0
            elif self.seen_running:
                self.idle_ticks += 1
                if self.idle_ticks >= GRACE_TICKS:
                    self.finish()
                    return
            else:
                self.start_ticks += 1
                if self.start_ticks >= START_TIMEOUT_TICKS:
                    self.watching = False
                    self.log.appendPlainText("Resolve ist nicht gestartet.")
        elif self.watching and not s:
            self.watching = False
        self.update_state()

    def finish(self):
        self.finishing = True
        try:
            self.run(L.finish_session, self.o, L.zustand(self.o), None)
        finally:
            self.finishing = False
            self.watching = False
            self.seen_running = False
            self.refresh()
            self.raise_()
            self.activateWindow()

    def close_open_session(self, wahl: str):
        if L.resolve_running():
            QMessageBox.information(self, "Resolve Profile", "Bitte zuerst Resolve beenden.")
            return
        if wahl == "uebernehmen":
            self.run(L.finish_session, self.o, L.zustand(self.o), None)
        else:
            if QMessageBox.question(self, "Resolve Profile",
                                    "Änderungen dieser Sitzung verwerfen? Das Profil bleibt auf dem letzten "
                                    "gesicherten Stand.") != QMessageBox.Yes:
                return
            z = L.zustand(self.o)
            s = z.get("sitzung")
            if s:
                L.lock_path(self.o, s["user"]).unlink(missing_ok=True)
                z["sitzung"] = None
                L.save_json(self.o.zustand, z)
            self.refresh()

    # ---------------------------------------------------------- Profile
    def new_profile(self):
        dlg = NewProfileDialog(self, L.list_users(self.o), L.resolve_running())
        if dlg.exec() != QDialog.Accepted:
            return
        name, copy_of = dlg.result_values()
        _, ok = self.run(L.create_profile, self.o, name, copy_of)
        if ok:
            for i in range(self.users.count()):
                if self.users.item(i).data(Qt.UserRole) == name:
                    self.users.setCurrentRow(i)

    def remove_profile(self):
        u = self.selected_user()
        if not u:
            return
        if QMessageBox.question(self, "Resolve Profile",
                                f"Profil „{u}“ entfernen? Es wird in die Sicherungen verschoben, "
                                "nicht gelöscht.") != QMessageBox.Yes:
            return
        target, ok = self.run(L.remove_profile, self.o, u)
        if ok:
            self.log.appendPlainText(f"Profil '{u}' verschoben nach {target}")
            self.refresh()

    def parked_to_archive(self):
        it = self.parked.currentItem() or (self.parked.item(0) if self.parked.count() == 1 else None)
        if not it:
            return
        p = Path(it.data(Qt.UserRole))

        def do():
            e = up.read_export(p)
            replace = e.name in L.archiv_entries(self.o)
            if replace and QMessageBox.question(
                    self, "Resolve Profile", f"„{e.name}“ gibt es im Archiv schon. Ersetzen?") != QMessageBox.Yes:
                return
            print(f"{e.name} -> Archiv: {L.archiv_store(self.o, e, replace=replace).name}")
            p.unlink()
        self.run(do)

    def parked_discard(self):
        it = self.parked.currentItem() or (self.parked.item(0) if self.parked.count() == 1 else None)
        if not it:
            return
        if QMessageBox.question(self, "Resolve Profile", f"„{it.text()}“ verwerfen?") != QMessageBox.Yes:
            return
        Path(it.data(Qt.UserRole)).unlink(missing_ok=True)
        self.refresh()

    # ---------------------------------------------------------- Archiv
    def archive_add(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Layout-Presets hinzufügen", str(Path.home()),
                                                "Resolve-Layout (*.preset)")
        for f in files:
            def do(f=f):
                e = up.read_export(Path(f))
                replace = e.name in L.archiv_entries(self.o)
                if replace and QMessageBox.question(
                        self, "Resolve Profile", f"„{e.name}“ gibt es im Archiv schon. Ersetzen?") != QMessageBox.Yes:
                    return
                print(f"{e.name} -> {L.archiv_store(self.o, e, replace=replace).name}")
            self.run(do)

    def archive_from_resolve(self):
        def do():
            L.need_resolve_closed()
            known = L.archiv_entries(self.o)
            named = up.read_ui(self.o.pref("UI.preset"))[1:]
            neu = 0
            for e in named:
                if e.name in known and known[e.name][1].raw == e.raw:
                    continue
                if e.name in known and QMessageBox.question(
                        self, "Resolve Profile", f"„{e.name}“ ist im Archiv mit anderem Inhalt. Ersetzen?") \
                        != QMessageBox.Yes:
                    continue
                print(f"{e.name} -> {L.archiv_store(self.o, e, replace=True).name}")
                neu += 1
            if not neu:
                print("Hinweis: Keine neuen Layout-Presets in den aktuellen Resolve-Einstellungen.")
        self.run(do)

    def archive_remove(self):
        it = self.archive.currentItem()
        if not it:
            return
        name = it.data(Qt.UserRole)
        if QMessageBox.question(self, "Resolve Profile",
                                f"„{name}“ aus dem Archiv entfernen? Es fehlt dann beim nächsten Start in "
                                "allen Profilen (Kopie bleibt in den Sicherungen).") != QMessageBox.Yes:
            return
        self.run(L.archiv_remove, self.o, name)

    def choose_root(self):
        d = QFileDialog.getExistingDirectory(self, "Ablageordner wählen", str(self.o.root))
        if d:
            self.settings.setValue("ablage", d)
            self.o = L.Orte(Path(d), self.o.prefs)
            self.refresh()

    # ---------------------------------------------------------- Schließen
    def closeEvent(self, ev):
        s = L.zustand(self.o).get("sitzung")
        if s and L.resolve_running():
            r = QMessageBox.question(
                self, "Resolve Profile",
                f"Resolve läuft noch mit Profil {s['user']}. Wenn du den Launcher jetzt schließt, wird das "
                "Profil erst beim nächsten Start gesichert (Rückfrage dann). Trotzdem schließen?")
            if r != QMessageBox.Yes:
                ev.ignore()
                return
        self.timer.stop()
        L.ASK_HOOK = None
        ev.accept()


FILE_BROWSER = "Explorer" if os.name == "nt" else "Finder"


def resource(rel: str) -> Path:
    """Datei neben dem Programm – im PyInstaller-Build aus dem entpackten Bundle."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Resolve Profile")
    app.setApplicationVersion(L.__version__)
    icon = resource("assets/icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    prefs = Path(os.environ.get("RESOLVE_PREFS") or L.default_prefs())
    if not prefs.is_dir():
        QMessageBox.critical(None, "Resolve Profile", f"Resolve-Einstellungsordner fehlt:\n{prefs}")
        return 1
    win = MainWindow()
    win.show()
    if "--selbsttest" in sys.argv:          # Build-Prüfung: Fenster aufbauen, nach 1 s beenden
        QTimer.singleShot(1000, app.quit)
    rc = app.exec()
    del win
    return rc


if __name__ == "__main__":
    sys.exit(main())
