#!/usr/bin/env python3
"""Profil-Launcher für DaVinci Resolve (Prototyp, Kommandozeile).

Jeder User bekommt seine eigene Oberfläche (Fensterlayout, Spaltenansicht, gespeicherte
Spalten-Layouts, aktive Tastaturbelegung). Layout-Presets liegen in einem gemeinsamen Archiv.
Konzept: docs/KONZEPT.md. Getestet mit Resolve Studio 21.2 auf macOS.

    python3 launcher.py status
    python3 launcher.py neu Seb                 # Profil aus den aktuellen Resolve-Dateien
    python3 launcher.py neu Anna --kopie-von Seb
    python3 launcher.py start Seb               # einsetzen, Resolve starten, nach Ende zurücksichern
    python3 launcher.py start Seb --ohne-resolve   # nur einsetzen; Resolve selbst starten, danach:
    python3 launcher.py ende
    python3 launcher.py archiv                  # gemeinsame Layout-Presets anzeigen
    python3 launcher.py archiv hinzu "Name Workspace.preset" …
    python3 launcher.py archiv aus-aktuell      # Presets aus der aktuellen UI.preset übernehmen
    python3 launcher.py archiv loeschen NAME

Ablage: --dir oder RESOLVE_PROFILE_DIR (Standard: ~/Library/Application Support/Resolve Profile Launcher).
Resolve-Einstellungsordner: RESOLVE_PREFS (Standard: macOS- bzw. Windows-Pfad).
Resolve-Programm: RESOLVE_APP (macOS: App-Name, Windows: Pfad zu Resolve.exe).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import keyboardpreset as kp
import uipreset as up

__version__ = "0.3"         # Builds: dist/v<Version>/, nie überschreiben – vor jedem Build erhöhen
TESTED_VERSION = "21.2"
KEEP_BACKUPS = 20           # Sicherungen der Resolve-Dateien vor jedem Start (nur diese werden aufgeräumt)
KEEP_PROFILE_VERSIONS = 20  # frühere Stände je Profil (sicherung/profile/<User>/)
PROFILE_FILES = ("current.preset", "user.data.xml", "profil.json")
BACKUP_RE = re.compile(r"^\d{8}_\d{6}_")   # <Datum>_<Zeit>_<Anlass>; entfernt_*, archiv_entfernt, profile/ nie löschen
USER_FILES = ("UI.preset", "user.data.xml", "config.user.xml")
# KeyboardMappings: -1 = eigenes Preset (Name in CustomKeyboardPreset), 0 = eingebautes „DaVinci Resolve“
# (dann <CustomKeyboardPreset/> leer). Andere eingebaute Presets: Wert nicht geprüft, wird nur durchgereicht.
KEYBOARD_KEYS = ("KeyboardMappings", "CustomKeyboardPreset")
NAME_RE = re.compile(r"^[\w][\w .\-]{0,39}$")


class Abbruch(Exception):
    """Abbruch mit Meldung für den Nutzer (kein Programmfehler)."""


# ------------------------------------------------------------------ Orte

def default_prefs() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library/Preferences/Blackmagic Design/DaVinci Resolve"
    if os.name == "nt":   # nicht geprüft
        return Path(os.environ.get("APPDATA", "")) / "Blackmagic Design/DaVinci Resolve/Preferences"
    return Path.home() / ".local/share/DaVinciResolve/configs"


def default_root() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Resolve Profile Launcher"
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", "")) / "Resolve Profile Launcher"
    return Path.home() / ".resolve-profile-launcher"


class Orte:
    def __init__(self, root: Path, prefs: Path):
        self.root, self.prefs = root, prefs
        self.archiv = root / "archiv" / "layouts"
        self.users = root / "user"
        self.sicherung = root / "sicherung"
        self.zustand = root / "rechner" / f"{socket.gethostname()}.json"

    def user(self, name: str) -> Path:
        return self.users / name

    def pref(self, name: str) -> Path:
        return self.prefs / name


# ------------------------------------------------------------------ Resolve

# Windows: Konsolenprogramme (tasklist) ohne aufblitzendes Fenster starten
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def resolve_exe() -> Path:
    """Windows: Pfad zu Resolve.exe (RESOLVE_APP oder Standard-Installationsort)."""
    if os.environ.get("RESOLVE_APP"):
        return Path(os.environ["RESOLVE_APP"])
    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    return base / "Blackmagic Design" / "DaVinci Resolve" / "Resolve.exe"


def resolve_running() -> bool:
    if sys.platform == "darwin":
        pat = "DaVinci Resolve.app/Contents/MacOS/Resolve"
        return subprocess.run(["pgrep", "-f", pat], capture_output=True).returncode == 0
    if os.name == "nt":   # nicht mit echtem Resolve geprüft
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, creationflags=_NO_WINDOW)
        return '"resolve.exe"' in out.stdout.lower()
    return subprocess.run(["pgrep", "-x", "resolve"], capture_output=True).returncode == 0


def _start_windows() -> subprocess.Popen:
    exe = resolve_exe()
    if not exe.exists():
        raise Abbruch(f"Resolve nicht gefunden: {exe}\nPfad zu Resolve.exe in der Umgebungsvariable RESOLVE_APP angeben.")
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        return subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=flags, close_fds=True)
    except OSError as e:
        raise Abbruch(f"Resolve konnte nicht gestartet werden ({exe}): {e}")


def _wait_until_closed() -> None:
    # Resolve schreibt evtl. noch kurz nach dem Schließen des Fensters
    for _ in range(60):
        if not resolve_running():
            return
        time.sleep(1)
    raise Abbruch("Resolve läuft nach 60 s immer noch. Bitte beenden und dann 'ende' ausführen.")


def launch_resolve_and_wait() -> None:
    if sys.platform == "darwin":
        app = os.environ.get("RESOLVE_APP", "DaVinci Resolve")
        print(f"Starte {app} … (dieses Fenster wartet, bis Resolve beendet ist)")
        r = subprocess.run(["open", "-W", "-a", app])
        if r.returncode:
            raise Abbruch(f"Resolve konnte nicht gestartet werden (open -a '{app}').")
        _wait_until_closed()
        return
    if os.name == "nt":
        print(f"Starte {resolve_exe()} … (dieses Fenster wartet, bis Resolve beendet ist)")
        _start_windows().wait()
        time.sleep(2)
        _wait_until_closed()
        return
    raise Abbruch("Automatischer Start nur auf macOS und Windows umgesetzt. Nutze --ohne-resolve und danach 'ende'.")


def need_resolve_closed() -> None:
    if resolve_running():
        raise Abbruch("Resolve läuft. Bitte zuerst beenden.")


def resolve_version(o: Orte) -> str:
    try:
        for line in o.pref(".version").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("Resolve.Version="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return "?"


def check_version(o: Orte) -> None:
    v = resolve_version(o)
    if not v.startswith(TESTED_VERSION + ".") and v != TESTED_VERSION:
        print(f"Warnung: Resolve-Version {v}, getestet ist {TESTED_VERSION}. "
              "Formate könnten sich geändert haben – Ergebnis in Resolve prüfen.")


# ------------------------------------------------------------------ Hilfen

def sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


# Oberfläche setzt hier eine Funktion (frage, [werte]) -> wert ein; sonst Terminal-Rückfrage.
ASK_HOOK = None


def ask(frage: str, optionen: dict[str, str], vorgabe: str | None, flagname: str) -> str:
    """Rückfrage. optionen: Taste -> Wert. vorgabe: Wert aus einer Option auf der Kommandozeile."""
    if vorgabe:
        return vorgabe
    if ASK_HOOK is not None:
        return ASK_HOOK(frage, list(optionen.values()))
    if not sys.stdin.isatty():
        werte = "|".join(optionen.values())
        raise Abbruch(f"{frage}\nOhne Rückfrage: {flagname}={werte}")
    keys = "/".join(f"[{k}] {v}" for k, v in optionen.items())
    while True:
        a = input(f"{frage}\n  {keys}: ").strip().lower()
        if a in optionen:
            return optionen[a]


def check_name(name: str) -> str:
    if not NAME_RE.match(name):
        raise Abbruch(f"Ungültiger Name '{name}' (Buchstaben, Ziffern, Leerzeichen, . _ -; max. 40).")
    return name


# ------------------------------------------------------------------ Tastatur

def _xml_elem(k: str) -> str:
    """Element <k>wert</k> oder leer <k/> (so schreibt Resolve leere Werte)."""
    return rf"<{k}>([^<]*)</{k}>|<{k}\s*/>"


def keyboard_get(config: Path) -> dict[str, str]:
    txt = config.read_text(encoding="utf-8")
    out = {}
    for k in KEYBOARD_KEYS:
        m = re.search(_xml_elem(k), txt)
        if m:
            out[k] = m.group(1) or ""
    return out


def keyboard_set(config: Path, values: dict[str, str]) -> None:
    with open(config, encoding="utf-8", newline="") as f:   # Zeilenenden unverändert
        txt = f.read()
    values = {k: v for k, v in values.items() if k in KEYBOARD_KEYS}
    if set(values) != set(KEYBOARD_KEYS):
        print("Warnung: Tastatur im Profil unvollständig – Tastatur nicht gesetzt.")
        return
    for k, v in values.items():
        repl = f"<{k}>{v}</{k}>" if v else f"<{k}/>"
        txt, n = re.subn(_xml_elem(k), lambda _m: repl, txt, count=1)
        if not n:
            print(f"Warnung: <{k}> nicht in config.user.xml – Tastatur nicht gesetzt.")
            return
    tmp = config.with_name(config.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(txt)
    tmp.replace(config)


def keyboard_presets(o: Orte) -> list[str] | None:
    """Namen der eigenen Tastatur-Presets in Resolve (exakt gelesen). None = Datei fehlt oder unlesbar."""
    try:
        return list(kp.read_presets(o.pref("keyboard.preset.xml")))
    except (OSError, kp.InvalidPreset):
        return None


def keyboard_known(o: Orte, name: str) -> bool:
    """Gibt es das eigene Tastatur-Preset `name` in Resolve? Exakter Namensvergleich.
    Ist das Format unbekannt (z. B. nach einem Resolve-Update), Rückfall auf Suche nach dem Namen in den Daten."""
    path = o.pref("keyboard.preset.xml")
    try:
        return name in kp.read_presets(path)
    except OSError:
        return False
    except kp.InvalidPreset as e:
        print(f"Hinweis: keyboard.preset.xml nicht genau lesbar ({e}) – vereinfachte Prüfung.")
        try:
            m = re.search(r"<PresetListBA>([0-9a-fA-F]*)</PresetListBA>", path.read_text(encoding="utf-8"))
            return bool(m) and name.encode("utf-16-be") in bytes.fromhex(m.group(1))
        except (OSError, ValueError):
            return False


# ------------------------------------------------------------------ Archiv

def archiv_entries(o: Orte) -> dict[str, tuple[Path, up.Entry]]:
    out: dict[str, tuple[Path, up.Entry]] = {}
    if not o.archiv.is_dir():
        return out
    for p in sorted(o.archiv.glob("*.preset")):
        try:
            e = up.read_export(p)
        except up.FormatError as err:
            print(f"Warnung: Archivdatei übersprungen – {err}")
            continue
        if e.name in out:
            print(f"Warnung: Preset '{e.name}' doppelt im Archiv, nutze {out[e.name][0].name}")
            continue
        out[e.name] = (p, e)
    return out


def archiv_store(o: Orte, entry: up.Entry, replace: bool = False) -> Path:
    o.archiv.mkdir(parents=True, exist_ok=True)
    existing = archiv_entries(o).get(entry.name)
    if existing and not replace:
        raise Abbruch(f"Preset '{entry.name}' ist schon im Archiv.")
    target = existing[0] if existing else o.archiv / up.export_filename(entry.name)
    up.write_export(target, entry)
    return target


# ------------------------------------------------------------------ Zustand

def zustand(o: Orte) -> dict:
    return load_json(o.zustand, {"sitzung": None, "zuletzt": None})


def lock_path(o: Orte, user: str) -> Path:
    return o.user(user) / ".sperre.json"


def check_lock(o: Orte, user: str) -> None:
    lock = load_json(lock_path(o, user), None)
    if lock and lock.get("rechner") != socket.gethostname():
        raise Abbruch(f"Profil '{user}' ist auf {lock.get('rechner')} geöffnet (seit {lock.get('seit')}). "
                      f"Erst dort beenden – oder Sperre löschen: {lock_path(o, user)}")


def _new_dir(parent: Path, name: str) -> Path:
    d, n = parent / name, 1
    while d.exists():
        n += 1
        d = parent / f"{name}_{n}"
    d.mkdir(parents=True)
    return d


def _prune(dirs: list[Path], keep: int, protect: Path) -> None:
    """Älteste Ordner löschen, bis `keep` übrig sind. `protect` (gerade angelegt) bleibt immer."""
    for p in sorted(dirs, key=lambda p: (p.stat().st_mtime, p.name))[:-keep]:
        if p != protect:
            shutil.rmtree(p, ignore_errors=True)


def backup(o: Orte, anlass: str) -> Path:
    """Resolve-Dateien sichern. Aufgeräumt werden nur andere Sicherungen dieser Art –
    entfernte Profile, entfernte Archiv-Presets und Profilstände bleiben."""
    d = _new_dir(o.sicherung, f"{time.strftime('%Y%m%d_%H%M%S')}_{anlass}")
    for f in USER_FILES:
        if o.pref(f).exists():
            shutil.copy2(o.pref(f), d / f)
    _prune([p for p in o.sicherung.iterdir() if p.is_dir() and BACKUP_RE.match(p.name)], KEEP_BACKUPS, d)
    return d


def backup_profile(o: Orte, user: str) -> Path | None:
    """Bisherigen Stand eines Profils sichern, bevor er überschrieben wird (sicherung/profile/<User>/<Zeit>)."""
    src = o.user(user)
    if not (src / "current.preset").exists():
        return None
    base = o.sicherung / "profile" / user
    d = _new_dir(base, time.strftime("%Y%m%d_%H%M%S"))
    for f in PROFILE_FILES:
        if (src / f).exists():
            shutil.copy2(src / f, d / f)
    _prune([p for p in base.iterdir() if p.is_dir()], KEEP_PROFILE_VERSIONS, d)
    return d


def current_hashes(o: Orte) -> dict[str, str | None]:
    return {f: sha(o.pref(f)) for f in ("UI.preset", "user.data.xml")}


# ------------------------------------------------------------------ Kernabläufe

def save_profile_from_resolve(o: Orte, user: str, archiv_names: set[str] | None,
                              neue: str | None) -> None:
    """Aktuelle Resolve-Dateien ins Profil `user` übernehmen."""
    d = o.user(user)
    entries = up.read_ui(o.pref("UI.preset"))      # erst lesen: kaputte Datei -> Abbruch, Profil bleibt
    backup_profile(o, user)
    d.mkdir(parents=True, exist_ok=True)
    up.write_ui(d / "current.preset", entries[:1])
    if o.pref("user.data.xml").exists():
        shutil.copy2(o.pref("user.data.xml"), d / "user.data.xml")
    prof = load_json(d / "profil.json", {})
    prof["tastatur"] = keyboard_get(o.pref("config.user.xml"))
    prof["gespeichert"] = now()
    save_json(d / "profil.json", prof)
    if archiv_names is not None:
        handle_named_presets(o, user, entries[1:], archiv_names, neue)


def handle_named_presets(o: Orte, user: str, named: list[up.Entry], archiv_names: set[str],
                         neue: str | None) -> None:
    """Presets aus Resolve mit dem Archiv abgleichen (neu / geändert / gelöscht)."""
    archiv = archiv_entries(o)
    seen = set()
    for e in named:
        seen.add(e.name)
        known = archiv.get(e.name)
        if known and known[1].raw == e.raw:
            continue
        art = "geändert" if known else "neu"
        wahl = ask(f"Layout-Preset '{e.name}' ist {art}.",
                   {"a": "archiv", "p": "parken", "v": "verwerfen"}, neue, "--neue")
        if wahl == "archiv":
            print(f"  -> Archiv: {archiv_store(o, e, replace=True).name}")
        elif wahl == "parken":
            park = o.user(user) / "neue_presets"
            park.mkdir(exist_ok=True)
            up.write_export(park / up.export_filename(e.name), e)
            print(f"  -> geparkt in {park}")
        else:
            print("  -> verworfen")
    for name in sorted(archiv_names - seen):
        if name in archiv:
            print(f"Hinweis: '{name}' wurde in Resolve gelöscht. Im Archiv bleibt es "
                  f"(entfernen: archiv loeschen \"{name}\").")


def apply_profile(o: Orte, user: str) -> list[str]:
    """Profil in die Resolve-Dateien einsetzen. Gibt die Namen der Archiv-Presets zurück."""
    d = o.user(user)
    cur = up.read_ui(d / "current.preset")[0]
    archiv = archiv_entries(o)
    up.write_ui(o.pref("UI.preset"), [cur] + [e for _, e in archiv.values()])
    if (d / "user.data.xml").exists():
        shutil.copy2(d / "user.data.xml", o.pref("user.data.xml"))
    tast = load_json(d / "profil.json", {}).get("tastatur") or {}
    custom = tast.get("CustomKeyboardPreset", "")
    if custom and not keyboard_known(o, custom):
        print(f"Warnung: Tastatur-Preset '{custom}' gibt es nicht mehr – Tastatur bleibt unverändert.")
    elif tast:
        keyboard_set(o.pref("config.user.xml"), tast)
    return list(archiv)


def finish_session(o: Orte, z: dict, wahl_neue: str | None) -> None:
    s = z.get("sitzung")
    if not s:
        print("Sitzung wurde bereits abgeschlossen.")
        return
    user = s["user"]
    save_profile_from_resolve(o, user, set(s.get("archiv", [])), wahl_neue)
    lock_path(o, user).unlink(missing_ok=True)
    z["sitzung"] = None
    z["zuletzt"] = {"user": user, "ende": now(), "dateien": current_hashes(o)}
    save_json(o.zustand, z)
    print(f"Profil '{user}' gesichert.")


def resolve_open_issues(o: Orte, args) -> dict:
    """Offene Sitzung (Absturz) oder Nutzung ohne Launcher klären, bevor neu eingesetzt wird."""
    z = zustand(o)
    s = z.get("sitzung")
    if s:
        wahl = ask(f"Sitzung von '{s['user']}' (Start {s['start']}) wurde nicht abgeschlossen "
                   "(Absturz oder Resolve ohne 'ende' beendet).",
                   {"ü": "uebernehmen", "v": "verwerfen", "a": "abbrechen"}, args.offene, "--offene")
        if wahl == "abbrechen":
            raise Abbruch("Abgebrochen.")
        if wahl == "uebernehmen":
            finish_session(o, z, args.neue)
        else:
            lock_path(o, s["user"]).unlink(missing_ok=True)
            z["sitzung"] = None
            save_json(o.zustand, z)
            print(f"Stand verworfen, Profil '{s['user']}' bleibt wie beim letzten Sichern.")
        return zustand(o)
    last = z.get("zuletzt")
    if last and last.get("dateien") != current_hashes(o) and o.user(last["user"]).is_dir():
        wahl = ask(f"Resolve wurde seit dem letzten Launcher-Ende ({last['ende']}) ohne Launcher benutzt. "
                   f"Die Änderungen gehören vermutlich zu '{last['user']}'.",
                   {"ü": "uebernehmen", "v": "verwerfen", "a": "abbrechen"}, args.fremd, "--fremd")
        if wahl == "abbrechen":
            raise Abbruch("Abgebrochen.")
        if wahl == "uebernehmen":
            z["sitzung"] = {"user": last["user"], "start": last["ende"], "archiv": list(archiv_entries(o))}
            finish_session(o, z, args.neue)
    return zustand(o)


# ------------------------------------------------------------------ Befehle

def cmd_status(o: Orte, args) -> None:
    z = zustand(o)
    print(f"Ablage:         {o.root}")
    print(f"Resolve-Ordner: {o.prefs}  (Version {resolve_version(o)})")
    print(f"Resolve läuft:  {'ja' if resolve_running() else 'nein'}")
    s = z.get("sitzung")
    print(f"Sitzung:        {('offen: ' + s['user'] + ' seit ' + s['start']) if s else 'keine'}")
    if z.get("zuletzt"):
        print(f"Zuletzt:        {z['zuletzt']['user']} ({z['zuletzt']['ende']})")
    users = list_users(o)
    print("User:           " + (", ".join(users) or "–"))
    for u in users:
        prof = load_json(o.user(u) / "profil.json", {})
        tast = keyboard_label(prof)
        park = parked_presets(o, u)
        extra = f", {len(park)} geparkte Presets" if park else ""
        lock = load_json(lock_path(o, u), None)
        extra += f", gesperrt von {lock['rechner']}" if lock else ""
        if keyboard_missing(o, prof):
            extra += ", Tastatur-Preset fehlt in Resolve"
        print(f"  {u:20} Tastatur: {tast}{extra}")
    names = list(archiv_entries(o))
    print("Layout-Archiv:  " + (", ".join(names) or "–"))
    kb = keyboard_presets(o)
    print("Tastatur-Presets in Resolve: " + ("nicht lesbar" if kb is None else (", ".join(kb) or "– (nur eingebaute)")))


def list_users(o: Orte) -> list[str]:
    if not o.users.is_dir():
        return []
    return sorted((p.name for p in o.users.iterdir() if (p / "current.preset").exists()), key=str.lower)


def keyboard_missing(o: Orte, prof: dict, presets: list[str] | None = None) -> bool:
    """True, wenn das eigene Tastatur-Preset des Profils in Resolve nicht (mehr) existiert."""
    custom = (prof.get("tastatur") or {}).get("CustomKeyboardPreset")
    if not custom:
        return False
    presets = keyboard_presets(o) if presets is None else presets
    return presets is not None and custom not in presets


def keyboard_label(prof: dict) -> str:
    t = prof.get("tastatur") or {}
    return (t.get("CustomKeyboardPreset") or
            ("DaVinci Resolve (eingebaut)" if t.get("KeyboardMappings") == "0"
             else f"eingebaut ({t.get('KeyboardMappings', '?')})"))


def parked_presets(o: Orte, user: str) -> list[Path]:
    d = o.user(user) / "neue_presets"
    return sorted(d.glob("*.preset")) if d.is_dir() else []


def remove_profile(o: Orte, user: str) -> Path:
    """Profil nicht löschen, sondern in die Sicherung verschieben."""
    z = zustand(o)
    if (z.get("sitzung") or {}).get("user") == user:
        raise Abbruch(f"Profil '{user}' ist gerade in Benutzung.")
    if load_json(lock_path(o, user), None):
        raise Abbruch(f"Profil '{user}' ist gesperrt (auf einem anderen Rechner geöffnet?).")
    target = o.sicherung / f"entfernt_{user}_{time.strftime('%Y%m%d_%H%M%S')}"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(o.user(user)), target)
    if (z.get("zuletzt") or {}).get("user") == user:
        z["zuletzt"] = None
        save_json(o.zustand, z)
    return target


def archiv_remove(o: Orte, name: str) -> None:
    a = archiv_entries(o)
    if name not in a:
        raise Abbruch(f"'{name}' ist nicht im Archiv.")
    target = o.sicherung / "archiv_entfernt"
    target.mkdir(parents=True, exist_ok=True)
    shutil.move(str(a[name][0]), target / f"{time.strftime('%Y%m%d_%H%M%S')}_{a[name][0].name}")


def create_profile(o: Orte, name: str, kopie_von: str | None = None) -> None:
    ns = argparse.Namespace(name=name, kopie_von=kopie_von)
    cmd_neu(o, ns)


def prepare_start(o: Orte, user: str, offene: str | None = None, fremd: str | None = None,
                  neue: str | None = None) -> list[str]:
    """Alles vor dem Resolve-Start: Prüfen, offene Fragen klären, sichern, einsetzen, Sitzung öffnen."""
    user = check_name(user)
    if not (o.user(user) / "current.preset").exists():
        raise Abbruch(f"Profil '{user}' gibt es nicht. Anlegen mit: neu \"{user}\"")
    need_resolve_closed()
    check_version(o)
    z = resolve_open_issues(o, argparse.Namespace(offene=offene, fremd=fremd, neue=neue))
    check_lock(o, user)
    b = backup(o, "vor_start")
    names = apply_profile(o, user)
    z["sitzung"] = {"user": user, "start": now(), "archiv": names, "sicherung": b.name}
    save_json(o.zustand, z)
    save_json(lock_path(o, user), {"rechner": socket.gethostname(), "seit": now(), "pid": os.getpid()})
    print(f"Profil '{user}' eingesetzt ({len(names)} Layout-Presets aus dem Archiv). Sicherung: {b.name}")
    return names


def launch_resolve() -> None:
    """Resolve starten, ohne zu warten (Oberfläche prüft selbst, wann es beendet ist)."""
    if sys.platform == "darwin":
        app = os.environ.get("RESOLVE_APP", "DaVinci Resolve")
        if subprocess.run(["open", "-a", app]).returncode:
            raise Abbruch(f"Resolve konnte nicht gestartet werden (open -a '{app}').")
        return
    if os.name == "nt":
        _start_windows()
        return
    raise Abbruch("Automatischer Start nur auf macOS und Windows umgesetzt. Bitte Resolve selbst starten.")


def cmd_neu(o: Orte, args) -> None:
    user = check_name(args.name)
    d = o.user(user)
    if (d / "current.preset").exists():
        raise Abbruch(f"Profil '{user}' gibt es schon.")
    if args.kopie_von:
        src = o.user(check_name(args.kopie_von))
        if not (src / "current.preset").exists():
            raise Abbruch(f"Profil '{args.kopie_von}' gibt es nicht.")
        d.mkdir(parents=True)
        for f in ("current.preset", "user.data.xml", "profil.json"):
            if (src / f).exists():
                shutil.copy2(src / f, d / f)
        print(f"Profil '{user}' als Kopie von '{args.kopie_von}' angelegt.")
        return
    need_resolve_closed()
    check_version(o)
    save_profile_from_resolve(o, user, None, None)
    named = [e.name for e in up.read_ui(o.pref("UI.preset"))[1:]]
    archiv = set(archiv_entries(o))
    fehlend = [n for n in named if n not in archiv]
    print(f"Profil '{user}' aus den aktuellen Resolve-Dateien angelegt.")
    if fehlend:
        print(f"Hinweis: Layout-Presets nicht im Archiv: {', '.join(fehlend)}. "
              "Übernehmen mit: archiv aus-aktuell")
    z = zustand(o)
    if not z.get("sitzung"):
        z["zuletzt"] = {"user": user, "ende": now(), "dateien": current_hashes(o)}
        save_json(o.zustand, z)


def cmd_start(o: Orte, args) -> None:
    prepare_start(o, args.name, args.offene, args.fremd, args.neue)
    if args.ohne_resolve:
        print("Resolve jetzt starten. Nach dem Beenden: python3 launcher.py ende")
        return
    launch_resolve_and_wait()
    finish_session(o, zustand(o), args.neue)


def cmd_ende(o: Orte, args) -> None:
    need_resolve_closed()
    z = zustand(o)
    if not z.get("sitzung"):
        raise Abbruch("Keine offene Sitzung.")
    finish_session(o, z, args.neue)


def cmd_archiv(o: Orte, args) -> None:
    if args.aktion is None:
        a = archiv_entries(o)
        if not a:
            print("Archiv leer.")
        for name, (p, e) in a.items():
            print(f"  {name:30} {p.name}  ({len(e.raw) // 1024} KB)")
        return
    if args.aktion == "hinzu":
        for f in args.werte:
            e = up.read_export(Path(f))
            print(f"  {e.name} -> {archiv_store(o, e, replace=args.ersetzen).name}")
    elif args.aktion == "aus-aktuell":
        need_resolve_closed()
        known = archiv_entries(o)
        for e in up.read_ui(o.pref("UI.preset"))[1:]:
            if e.name in known and known[e.name][1].raw == e.raw:
                print(f"  {e.name}: schon im Archiv")
            elif e.name in known and not args.ersetzen:
                print(f"  {e.name}: im Archiv mit anderem Inhalt – übersprungen (--ersetzen)")
            else:
                print(f"  {e.name} -> {archiv_store(o, e, replace=True).name}")
    elif args.aktion == "loeschen":
        for name in args.werte:
            archiv_remove(o, name)
            print(f"  {name} entfernt (Kopie in sicherung/archiv_entfernt; wirkt beim nächsten Start)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="launcher.py", description="Profil-Launcher für DaVinci Resolve (Prototyp)")
    ap.add_argument("--dir", help="Ablageordner der Profile")
    sub = ap.add_subparsers(dest="befehl", required=True)
    sub.add_parser("status", help="Profile, Archiv und Sitzung anzeigen")
    p = sub.add_parser("neu", help="Profil anlegen (aus aktuellen Resolve-Dateien)")
    p.add_argument("name")
    p.add_argument("--kopie-von", metavar="USER")
    for name, hilfe in (("start", "Profil einsetzen und Resolve starten"), ("ende", "Sitzung abschließen")):
        p = sub.add_parser(name, help=hilfe)
        if name == "start":
            p.add_argument("name")
            p.add_argument("--ohne-resolve", action="store_true", help="nur einsetzen, Resolve selbst starten")
            p.add_argument("--offene", choices=["uebernehmen", "verwerfen", "abbrechen"])
            p.add_argument("--fremd", choices=["uebernehmen", "verwerfen", "abbrechen"])
        p.add_argument("--neue", choices=["archiv", "parken", "verwerfen"],
                       help="neue/geänderte Layout-Presets ohne Rückfrage behandeln")
    p = sub.add_parser("archiv", help="gemeinsame Layout-Presets")
    p.add_argument("aktion", nargs="?", choices=["hinzu", "aus-aktuell", "loeschen"])
    p.add_argument("werte", nargs="*")
    p.add_argument("--ersetzen", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.dir or os.environ.get("RESOLVE_PROFILE_DIR") or default_root()).expanduser()
    prefs = Path(os.environ.get("RESOLVE_PREFS") or default_prefs()).expanduser()
    o = Orte(root, prefs)
    try:
        if not prefs.is_dir():
            raise Abbruch(f"Resolve-Einstellungsordner fehlt: {prefs}")
        {"status": cmd_status, "neu": cmd_neu, "start": cmd_start,
         "ende": cmd_ende, "archiv": cmd_archiv}[args.befehl](o, args)
    except (Abbruch, up.FormatError) as e:
        print(f"Abbruch: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
