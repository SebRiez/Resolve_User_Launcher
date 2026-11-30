"""Tastatur-Presets aus Resolves keyboard.preset.xml lesen (nur lesen, nie schreiben).

Format (Resolve 21, beobachtet): XML <SmKeyboardPresetList><PresetListBA>HEX</PresetListBA>.
HEX = uint32 Version (1) · uint32 Anzahl Presets · je Preset: Name (uint32 Länge + UTF-16BE) +
Block (uint32 Länge + Daten). Block = uint32 Version (1) · uint32 Anzahl Befehle · je Befehl:
Name + uint32 Anzahl Tastenfolgen · je Folge uint32 Anzahl (1 oder 4) + Tastencodes;
danach optional der Name des Basis-Presets.

Übernommen und angepasst aus OpenGate (CineWaltz, github.com/jordantetewsky/OpenGate,
infrastructure/macos/audit-keyboard-preset.py, Commit 6225a4b), basierend auf Unbound von Wolfgang Woehl.
MIT-Lizenz, Copyright (c) 2026 Wolfgang Woehl – vollständiger Text in THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

LIMIT = 16 * 1024 * 1024


class InvalidPreset(ValueError):
    """Datei hat nicht das erwartete Format (unbekannte Version, abgeschnitten, …)."""


@dataclass
class Preset:
    name: str
    commands: dict[str, list[tuple[int, ...]]] = field(default_factory=dict)   # Befehl -> Tastenfolgen
    base: str | None = None                                                    # Basis-Preset (falls gespeichert)


class _Reader:
    def __init__(self, data: bytes):
        self.data, self.pos = data, 0

    def take(self, n: int) -> bytes:
        if n < 0 or n > LIMIT or self.pos + n > len(self.data):
            raise InvalidPreset("abgeschnittenes oder zu großes Feld")
        value = self.data[self.pos:self.pos + n]
        self.pos += n
        return value

    def integer(self) -> int:
        return struct.unpack(">I", self.take(4))[0]

    def count(self, maximum: int) -> int:
        n = self.integer()
        if n > maximum:
            raise InvalidPreset("unplausible Anzahl")
        return n

    def blob(self) -> bytes:
        return self.take(self.integer())

    def string(self) -> str:
        raw = self.blob()
        if len(raw) % 2:
            raise InvalidPreset("ungerade UTF-16-Länge")
        try:
            return raw.decode("utf-16-be")
        except UnicodeError as e:
            raise InvalidPreset("ungültiges UTF-16") from e

    def finish(self) -> None:
        if self.pos != len(self.data):
            raise InvalidPreset("unerwartete Daten am Ende")


def _parse_preset(name: str, data: bytes) -> Preset:
    r = _Reader(data)
    if r.integer() != 1:
        raise InvalidPreset(f"Preset '{name}': unbekannte Version")
    p = Preset(name)
    for _ in range(r.count(100000)):
        label = r.string()
        if label in p.commands:
            raise InvalidPreset(f"Preset '{name}': Befehl doppelt")
        seqs = []
        for _ in range(r.count(64)):
            n = r.integer()
            if n not in (1, 4):
                raise InvalidPreset(f"Preset '{name}': unbekannte Tastenfolge")
            seq = tuple(r.integer() for _ in range(n))
            keys = tuple(k for k in seq if k)
            if seq[:len(keys)] != keys:
                raise InvalidPreset(f"Preset '{name}': lückenhafte Tastenfolge")
            if keys:
                seqs.append(keys)
        p.commands[label] = seqs
    p.base = r.string() if r.pos < len(r.data) else None
    r.finish()
    return p


def parse_hex(data: bytes) -> dict[str, Preset]:
    r = _Reader(data)
    if r.integer() != 1:
        raise InvalidPreset("unbekannte Version der Preset-Liste")
    out: dict[str, Preset] = {}
    for _ in range(r.count(256)):
        name = r.string()
        if name in out:
            raise InvalidPreset(f"Preset-Name doppelt: {name}")
        out[name] = _parse_preset(name, r.blob())
    r.finish()
    return out


def read_presets(path: Path) -> dict[str, Preset]:
    """Alle eigenen Tastatur-Presets aus keyboard.preset.xml (eingebaute stehen nicht darin)."""
    data = Path(path).read_bytes()
    if len(data) > LIMIT:
        raise InvalidPreset("Datei zu groß")
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise InvalidPreset("XML-Deklarationen nicht erlaubt")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise InvalidPreset(f"kein gültiges XML: {e}") from e
    if root.tag != "SmKeyboardPresetList":
        raise InvalidPreset(f"unerwartetes Wurzelelement <{root.tag}>")
    text = (root.findtext("PresetListBA") or "").strip()
    if not text:
        return {}
    try:
        raw = bytes.fromhex(text)
    except ValueError as e:
        raise InvalidPreset(f"ungültige Hex-Daten: {e}") from e
    return parse_hex(raw)
