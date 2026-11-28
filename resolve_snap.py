#!/usr/bin/env python3
"""Findet heraus, wo DaVinci Resolve eine Einstellung speichert.

Ablauf (macOS: python3, Windows: py):
    python3 resolve_snap.py list          # welche Ordner gesichert werden (und ob es sie gibt)
    python3 resolve_snap.py snap A        # Resolve beendet
    (Resolve starten, EINE Einstellung ändern, Resolve beenden)
    python3 resolve_snap.py snap B
    python3 resolve_snap.py diff A B      # Bericht: was hat sich geändert?

Gesichert werden alle Orte, an denen Resolve Benutzerdaten ablegt (ohne LUTs, Logs, Caches
mit Medien). Die Schnappschüsse landen in ./snapshots/<Name>/. Nur lesen, nie schreiben in Resolve-Ordner.
Windows: zusätzlich Export der Registry (HKCU\\Software\\Blackmagic Design) als registry/HKCU_Blackmagic.reg.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
SNAPS = HERE / "snapshots"
WINDOWS = os.name == "nt"

if WINDOWS:   # Pfade angenommen, mit `list` prüfen
    _APPDATA = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming"))
    _LOCAL = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local"))
    _PROGDATA = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
    PREFS = _APPDATA / "Blackmagic Design/DaVinci Resolve/Preferences"
    APPSUP = _APPDATA / "Blackmagic Design/DaVinci Resolve/Support"
    REG_KEY = r"HKCU\Software\Blackmagic Design"
else:
    PREFS = HOME / "Library/Preferences/Blackmagic Design/DaVinci Resolve"
    APPSUP = HOME / "Library/Application Support/Blackmagic Design/DaVinci Resolve"
PREFS = Path(os.environ.get("RESOLVE_PREFS") or PREFS)

SKIP_DIRS = {".LUT", "LUT", "logs", "Logs", ".crashreport", "ProjectMetadataCache", "CacheClip", "Gallery",
             "Resolve Disk Database"}          # Projektbibliotheken: nur die aktive über "library"
SKIP_FILES = {".DS_Store", "desktop.ini", "Thumbs.db"}
SKIP_SUFFIX = {".log", ".png", ".jpg", ".dpx", ".cube", ".dmp"}
MAX_FILE = 200 * 1024 * 1024


def active_library() -> Path | None:
    """Pfad der aktiven Disk-Projektbibliothek aus activedb.conf/dblist.conf."""
    try:
        active = (PREFS / "activedb.conf").read_text(encoding="utf-8", errors="replace").strip()  # "disk*:2026"
        name = active.split(":", 1)[1]
        for line in (PREFS / "dblist.conf").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(name + ":"):
                return Path(db_path(line[len(name) + 1:]))
    except (OSError, IndexError):
        pass
    return None


def db_path(rest: str) -> str:
    """Pfad aus dem Rest einer dblist.conf-Zeile ("<Pfad>:<weitere Felder>").
    Windows-Pfade enthalten selbst einen Doppelpunkt (C:\\…)."""
    if re.match(r"[A-Za-z]:[\\/]", rest):
        return rest[:2] + rest[2:].split(":")[0]
    return rest.split(":")[0]


def sources() -> dict[str, Path]:
    if WINDOWS:
        src = {
            "prefs": PREFS,
            "appsupport": APPSUP,
            "appdata": _APPDATA / "Blackmagic Design",          # ohne DaVinci Resolve (oben schon dabei)
            "localappdata": _LOCAL / "Blackmagic Design",
            "programdata": _PROGDATA / "Blackmagic Design/DaVinci Resolve",
        }
    else:
        src = {
            "prefs": PREFS,
            "appsupport": APPSUP,
            "plist": HOME / "Library/Preferences/com.blackmagic-design.DaVinciResolve.plist",
        }
    lib = active_library()
    if lib:
        src["library"] = lib
    return src


def resolve_running() -> bool:
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True)
        return '"resolve.exe"' in out.stdout.lower()
    r = subprocess.run(["pgrep", "-f", "DaVinci Resolve.app/Contents/MacOS/Resolve"], capture_output=True)
    return r.returncode == 0


def export_registry(dest: Path) -> int:
    """Windows: Resolve-Schlüssel der Registry als .reg-Datei (UTF-16) sichern."""
    if not WINDOWS:
        return 0
    target = dest / "registry" / "HKCU_Blackmagic.reg"
    target.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["reg", "export", REG_KEY, str(target), "/y"], capture_output=True, text=True)
    if r.returncode:
        print(f"  Registry nicht gesichert ({REG_KEY}): {(r.stderr or r.stdout).strip()}")
        return 0
    return 1


def snap(name: str, force: bool) -> None:
    if resolve_running() and not force:
        sys.exit("Resolve läuft noch. Bitte beenden (Resolve schreibt vieles erst beim Beenden). "
                 "Trotzdem: --force")
    dest = SNAPS / name
    if dest.exists():
        sys.exit(f"Schnappschuss '{name}' gibt es schon: {dest}")
    count = 0
    src = sources()
    for key, root in src.items():
        if root.is_file():
            target = dest / key / root.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root, target)
            count += 1
            continue
        if not root.is_dir():
            print(f"  fehlt: {root}")
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            here = Path(dirpath)
            dirnames[:] = [d for d in dirnames
                           if (key == "library" or d not in SKIP_DIRS)
                           and not (key == "appdata" and here == root and d == "DaVinci Resolve")]
            for fn in filenames:
                p = here / fn
                if p.suffix.lower() in SKIP_SUFFIX or fn in SKIP_FILES:
                    continue
                try:
                    if p.stat().st_size > MAX_FILE:
                        print(f"  zu groß, übersprungen: {p}")
                        continue
                    target = dest / key / p.relative_to(root)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, target)
                    count += 1
                except OSError as e:
                    print(f"  nicht lesbar: {p} ({e})")
    count += export_registry(dest)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "_quellen.json").write_text(json.dumps({k: str(v) for k, v in src.items()}, indent=1), encoding="utf-8")
    print(f"Schnappschuss '{name}': {count} Dateien -> {dest}")


# ---------------------------------------------------------------- Vergleich

def files(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*")
            if p.is_file() and p.name != "_quellen.json"}


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def is_sqlite(p: Path) -> bool:
    with p.open("rb") as f:
        return f.read(16) == b"SQLite format 3\x00"


def show(v, limit=160) -> str:
    if isinstance(v, bytes):
        txt = v.decode("utf-8", "replace")
        printable = sum(c.isprintable() or c in "\n\t" for c in txt) / max(len(txt), 1)
        if printable > 0.9:
            v = txt
        else:
            return f"<blob {len(v)} B md5 {hashlib.md5(v).hexdigest()[:8]}>"
    s = repr(v)
    return s if len(s) <= limit else s[:limit] + f"… ({len(s)} Zeichen)"


def sqlite_rows(p: Path) -> dict[str, tuple[list[str], set[tuple]]]:
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    out = {}
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        try:
            cur = con.execute(f'SELECT * FROM "{t}"')
            cols = [d[0] for d in cur.description]
            out[t] = (cols, set(cur.fetchall()))
        except sqlite3.Error:
            pass
    con.close()
    return out


def diff_sqlite(a: Path, b: Path, rep: list[str], max_rows=8) -> None:
    ra, rb = sqlite_rows(a), sqlite_rows(b)
    for t in sorted(set(ra) | set(rb)):
        cols, rows_a = ra.get(t, ([], set()))
        cols_b, rows_b = rb.get(t, ([], set()))
        cols = cols or cols_b
        gone, new = rows_a - rows_b, rows_b - rows_a
        if not gone and not new:
            continue
        rep.append(f"    Tabelle {t}: -{len(gone)} / +{len(new)} Zeilen")
        # Zeilen mit gleicher erster Spalte (meist ID) als Änderung zeigen
        by_id = {r[0]: r for r in gone}
        for r in list(new)[:max_rows]:
            old = by_id.get(r[0])
            if old is not None:
                changed = [f"{c}: {show(x)} -> {show(y)}" for c, x, y in zip(cols, old, r) if x != y]
                rep.append(f"      ~ {cols[0]}={show(r[0], 60)}")
                rep.extend(f"          {c}" for c in changed)
            else:
                rep.append("      + " + ", ".join(f"{c}={show(x, 60)}" for c, x in zip(cols, r)))
        for r in list(gone)[:max_rows]:
            if r[0] not in {n[0] for n in new}:
                rep.append("      - " + ", ".join(f"{c}={show(x, 60)}" for c, x in zip(cols, r)))


def text_of(p: Path) -> list[str] | None:
    data = p.read_bytes()
    if data.startswith(b"bplist"):
        return plistlib.dumps(plistlib.loads(data)).decode().splitlines()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):          # UTF-16 mit BOM (z. B. .reg-Export)
        return data.decode("utf-16", "replace").splitlines()
    try:
        txt = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if "\x00" in txt:
        return None
    if txt.lstrip().startswith("<") and txt.count("\n") < 3:   # einzeilige XML aufbrechen
        txt = re.sub(r">\s*<", ">\n<", txt)
    return txt.splitlines()


def strings_of(p: Path) -> list[str]:
    return re.findall(rb"[\x20-\x7e]{6,}", p.read_bytes())


def diff(a_name: str, b_name: str, max_lines: int) -> None:
    a_root, b_root = SNAPS / a_name, SNAPS / b_name
    fa, fb = files(a_root), files(b_root)
    rep = [f"Vergleich {a_name} -> {b_name}", ""]
    added = sorted(set(fb) - set(fa))
    removed = sorted(set(fa) - set(fb))
    changed = sorted(k for k in set(fa) & set(fb) if md5(fa[k]) != md5(fb[k]))
    rep.append(f"Neu: {len(added)}   Entfernt: {len(removed)}   Geändert: {len(changed)}")
    rep += [f"  + {k}" for k in added] + [f"  - {k}" for k in removed]
    rep.append("")
    for k in changed:
        a, b = fa[k], fb[k]
        rep.append(f"== {k}  ({a.stat().st_size} -> {b.stat().st_size} B)")
        if is_sqlite(a) and is_sqlite(b):
            diff_sqlite(a, b, rep)
            continue
        ta, tb = text_of(a), text_of(b)
        if ta is not None and tb is not None:
            lines = list(difflib.unified_diff(ta, tb, lineterm="", n=1))[2:]
        else:
            sa, sb = strings_of(a), strings_of(b)
            lines = [l.decode(errors="replace") for l in difflib.unified_diff(sa, sb, lineterm=b"", n=0)][2:]
            rep.append("    (Binärdatei – Vergleich der lesbaren Zeichenketten)")
        for l in lines[:max_lines]:
            rep.append("    " + (l if len(l) < 300 else l[:300] + "…"))
        if len(lines) > max_lines:
            rep.append(f"    … {len(lines) - max_lines} weitere Zeilen")
    out = HERE / f"bericht_{a_name}_{b_name}.txt"
    out.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep[:4]))
    print(f"\nBericht: {out}")


def put(name: str, rels: list[str]) -> None:
    """Dateien aus einem Schnappschuss zurück an ihren Resolve-Ort kopieren.
    rel = Pfad wie im Bericht, z. B. prefs/keyboard.preset.xml. Aktuelle Datei wird vorher gesichert."""
    if resolve_running():
        sys.exit("Resolve läuft noch. Bitte beenden.")
    src_root = SNAPS / name
    quellen = {k: Path(v) for k, v in
               json.loads((src_root / "_quellen.json").read_text(encoding="utf-8")).items()}
    plan = []
    for rel in rels:
        rel = rel.replace("\\", "/")
        key, _, sub = rel.partition("/")
        if key == "registry":
            sys.exit("Registry wird nicht zurückgespielt. Bei Bedarf die .reg-Datei per Doppelklick importieren.")
        src = src_root / rel
        if key not in quellen or not src.is_file():
            sys.exit(f"Nicht im Schnappschuss '{name}': {rel}")
        dst = quellen[key] if quellen[key].is_file() or not sub else quellen[key] / sub
        plan.append((rel, src, dst))
    stamp = __import__("time").strftime("%Y%m%d_%H%M%S")
    backup = SNAPS / f"_vor_put_{stamp}"
    for rel, src, dst in plan:
        if dst.exists():
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, backup / rel)
        shutil.copy2(src, dst)
        print(f"  {rel}  <- {name}")
    print(f"Vorherige Dateien gesichert in {backup}")


def keyboard_text() -> str:
    """Inhalt der eigenen Tastatur-Presets (keyboard.preset.xml, hex-kodiert, UTF-16) als Text."""
    t = (PREFS / "keyboard.preset.xml").read_text(encoding="utf-8")
    m = re.search(r"<PresetListBA>([0-9a-f]*)</PresetListBA>", t)
    return bytes.fromhex(m.group(1)).decode("utf-16-be", "replace") if m else ""


def set_keyboard(name: str) -> None:
    """Aktives Tastatur-Preset in config.user.xml setzen (nur diese Zeile)."""
    if resolve_running():
        sys.exit("Resolve läuft noch. Bitte beenden.")
    cfg = PREFS / "config.user.xml"
    txt = read_exact(cfg)
    pat = r"<CustomKeyboardPreset>[^<]*</CustomKeyboardPreset>|<CustomKeyboardPreset\s*/>"
    if not re.search(pat, txt):
        sys.exit("Kein <CustomKeyboardPreset> in config.user.xml gefunden.")
    if name not in keyboard_text():
        print(f"Hinweis: '{name}' steht nicht in keyboard.preset.xml (eingebautes Preset oder Tippfehler?).")
    stamp = __import__("time").strftime("%Y%m%d_%H%M%S")
    backup = SNAPS / f"_vor_kbd_{stamp}" / "prefs"
    backup.mkdir(parents=True)
    shutil.copy2(cfg, backup / cfg.name)
    old = re.search(pat, txt).group(0)
    new = f"<CustomKeyboardPreset>{name}</CustomKeyboardPreset>"
    write_exact(cfg, txt.replace(old, new, 1))
    print(f"  {old}\n->{new}\nVorherige Datei gesichert in {backup}")


def read_exact(path: Path) -> str:
    """Text lesen, ohne Zeilenenden zu übersetzen (Windows: CRLF bleibt CRLF)."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_exact(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def read_hexfile(path: Path, header: str) -> bytes:
    lines = read_exact(path).split("\n")
    if lines[0].strip() != header:
        sys.exit(f"{path}: erwartet Kopfzeile '{header}', gefunden '{lines[0][:40]}'")
    return bytes.fromhex("".join(l.strip() for l in lines[1:]))


def entry_name(b: bytes, off: int) -> str:
    n = int.from_bytes(b[off:off + 4], "big")
    return b[off + 4:off + 4 + n].decode("utf-16-be")


def build_ui(current: Path, presets: list[Path]) -> None:
    """UI.preset zusammensetzen: __CurrentPreset aus `current` (UI.preset mit genau 1 Eintrag)
    + je ein Eintrag aus exportierten '<Name> Workspace.preset'-Dateien. Schreibt in Resolve."""
    if resolve_running():
        sys.exit("Resolve läuft noch. Bitte beenden.")
    cur = read_hexfile(current, "UI_Persistence")
    version, count = int.from_bytes(cur[:4], "big"), int.from_bytes(cur[4:8], "big")
    if version != 2 or count != 1 or entry_name(cur, 8) != "__CurrentPreset":
        sys.exit(f"{current}: erwartet Version 2 mit genau einem Eintrag __CurrentPreset "
                 f"(Version {version}, Anzahl {count}).")
    entries = [cur[8:]]
    names = ["__CurrentPreset"]
    for p in presets:
        e = read_hexfile(p, "PresetType: UIPreset")
        if int.from_bytes(e[:4], "big") != 2:
            sys.exit(f"{p}: unbekannte Version")
        names.append(entry_name(e, 4))
        entries.append(e[4:])
    if len(set(names)) != len(names):
        sys.exit(f"Doppelte Namen: {names}")
    data = (2).to_bytes(4, "big") + len(entries).to_bytes(4, "big") + b"".join(entries)
    target = PREFS / "UI.preset"
    stamp = __import__("time").strftime("%Y%m%d_%H%M%S")
    backup = SNAPS / f"_vor_ui_{stamp}" / "prefs"
    backup.mkdir(parents=True)
    shutil.copy2(target, backup / target.name)
    write_exact(target, "UI_Persistence\n" + data.hex())
    print(f"UI.preset geschrieben: {', '.join(names)} ({len(data)} B)\nVorherige Datei gesichert in {backup}")


def main() -> None:
    args = sys.argv[1:]
    force = "--force" in args
    args = [a for a in args if a != "--force"]
    if len(args) >= 2 and args[0] == "ui":
        cur = Path(args[1])
        if not cur.exists():                      # Schnappschussname statt Pfad
            cur = SNAPS / args[1] / "prefs" / "UI.preset"
        build_ui(cur, [Path(p) for p in args[2:]])
    elif len(args) == 2 and args[0] == "kbd":
        set_keyboard(args[1])
    elif len(args) >= 3 and args[0] == "put":
        put(args[1], args[2:])
    elif len(args) == 2 and args[0] == "snap":
        snap(args[1], force)
    elif len(args) == 3 and args[0] == "diff":
        diff(args[1], args[2], max_lines=60)
    elif args == ["list"]:
        for k, v in sources().items():
            print(f"{k:13} {'ok   ' if v.exists() else 'FEHLT'} {v}")
        if WINDOWS:
            r = subprocess.run(["reg", "query", REG_KEY], capture_output=True)
            print(f"{'registry':13} {'ok   ' if r.returncode == 0 else 'FEHLT'} {REG_KEY}")
        ver = PREFS / ".version"
        if ver.exists():
            print("Resolve-Version:", ver.read_text(encoding="utf-8", errors="replace").strip().replace("\n", " | "))
        print("Resolve läuft." if resolve_running() else "Resolve läuft nicht.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
