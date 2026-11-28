"""Lesen und Schreiben von DaVinci Resolves UI.preset und Layout-Exporten (Resolve 21.2 geprüft).

UI.preset:          Zeile "UI_Persistence", dann eine Hex-Zeile
Export (*.preset):  Zeile "PresetType: UIPreset", dann eine Hex-Zeile
Hex = Qt-Datenstrom: uint32 Version (2) · [UI.preset: uint32 Anzahl] · Einträge
Eintrag = QString Name · QVariantMap (Werte: QString oder QByteArray)
Der erste Eintrag in UI.preset ist der aktuelle Oberflächenstand "__CurrentPreset".
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

CURRENT = "__CurrentPreset"
UI_HEADER = "UI_Persistence"
EXPORT_HEADER = "PresetType: UIPreset"
VERSION = 2
_NULL = 0xFFFFFFFF
_QSTRING, _QBYTEARRAY = 10, 12


class FormatError(ValueError):
    """Datei hat nicht das erwartete Format (z. B. nach einem Resolve-Update)."""


@dataclass(frozen=True)
class Entry:
    name: str
    raw: bytes          # vollständiger Eintrag (Name + Map), byte-genau wie in der Datei


def _read_hex(path: Path, header: str) -> bytes:
    with open(path, encoding="utf-8", newline="") as f:   # Zeilenenden unverändert
        text = f.read()
    first, _, rest = text.partition("\n")
    if first.strip() != header:
        raise FormatError(f"{path.name}: Kopfzeile '{header}' erwartet, gefunden '{first[:40]}'")
    try:
        return bytes.fromhex("".join(rest.split()))
    except ValueError as e:
        raise FormatError(f"{path.name}: keine gültigen Hex-Daten ({e})") from None


def _parse_entries(b: bytes, offset: int, count: int, source: str) -> list[Entry]:
    o = offset

    def u32() -> int:
        nonlocal o
        if o + 4 > len(b):
            raise FormatError(f"{source}: Daten enden unerwartet bei Byte {o}")
        v = struct.unpack_from(">I", b, o)[0]
        o += 4
        return v

    def skip_blob() -> None:
        nonlocal o
        n = u32()
        if n != _NULL:
            if o + n > len(b):
                raise FormatError(f"{source}: Block über Dateiende bei Byte {o}")
            o += n

    entries = []
    for _ in range(count):
        start = o
        n = u32()
        if n == _NULL or n % 2:
            raise FormatError(f"{source}: ungültiger Eintragsname bei Byte {start}")
        name = b[o:o + n].decode("utf-16-be")
        o += n
        for _ in range(u32()):          # QVariantMap
            skip_blob()                 # Schlüssel (QString)
            typ = u32()
            o += 1                      # Null-Flag
            if typ not in (_QSTRING, _QBYTEARRAY):
                raise FormatError(f"{source}: unbekannter Werttyp {typ} in '{name}' – "
                                  "Resolve-Format geändert?")
            skip_blob()
        entries.append(Entry(name, b[start:o]))
    if o != len(b):
        raise FormatError(f"{source}: {len(b) - o} Byte nach dem letzten Eintrag")
    return entries


def read_ui(path: Path) -> list[Entry]:
    b = _read_hex(path, UI_HEADER)
    if len(b) < 8:
        raise FormatError(f"{path.name}: zu kurz")
    version, count = struct.unpack_from(">II", b, 0)
    if version != VERSION:
        raise FormatError(f"{path.name}: Version {version}, erwartet {VERSION}")
    entries = _parse_entries(b, 8, count, path.name)
    if not entries or entries[0].name != CURRENT:
        raise FormatError(f"{path.name}: erster Eintrag ist nicht {CURRENT}")
    return entries


def read_export(path: Path) -> Entry:
    b = _read_hex(path, EXPORT_HEADER)
    if len(b) < 4 or struct.unpack_from(">I", b, 0)[0] != VERSION:
        raise FormatError(f"{path.name}: unbekannte Version")
    entry = _parse_entries(b, 4, 1, path.name)[0]
    if entry.name == CURRENT:
        raise FormatError(f"{path.name}: Export darf nicht {CURRENT} heißen")
    return entry


def write_ui(path: Path, entries: list[Entry]) -> None:
    if not entries or entries[0].name != CURRENT:
        raise FormatError(f"erster Eintrag muss {CURRENT} sein")
    names = [e.name for e in entries]
    if len(set(names)) != len(names):
        raise FormatError(f"doppelte Namen: {names}")
    data = struct.pack(">II", VERSION, len(entries)) + b"".join(e.raw for e in entries)
    _atomic_write(path, f"{UI_HEADER}\n{data.hex()}")


def write_export(path: Path, entry: Entry) -> None:
    _atomic_write(path, f"{EXPORT_HEADER}\n{(struct.pack('>I', VERSION) + entry.raw).hex()}")


def export_filename(name: str) -> str:
    """Dateiname wie Resolve ihn beim Export vorschlägt ('<Name> Workspace.preset')."""
    safe = "".join("_" if c in '/\\:*?"<>|' else c for c in name)
    return f"{safe} Workspace.preset"


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    tmp.replace(path)
