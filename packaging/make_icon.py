"""Rendert assets/icon.svg zu assets/icon.png (Fenstersymbol) und packaging/icon/icon.icns|ico.
Aufruf: .venv/bin/python packaging/make_icon.py"""
import struct
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "assets" / "icon.svg"
OUT = ROOT / "packaging" / "icon"


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    QSvgRenderer(str(SVG)).render(p)
    p.end()
    return img


def main() -> None:
    QGuiApplication(sys.argv[:1])
    OUT.mkdir(parents=True, exist_ok=True)
    render(1024).save(str(ROOT / "assets" / "icon.png"))
    iconset = OUT / "icon.iconset"
    iconset.mkdir(exist_ok=True)
    for s in (16, 32, 128, 256, 512):
        render(s).save(str(iconset / f"icon_{s}x{s}.png"))
        render(s * 2).save(str(iconset / f"icon_{s}x{s}@2x.png"))
    if sys.platform == "darwin":
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(OUT / "icon.icns")], check=True)
    sizes = (16, 32, 48, 64, 128, 256)
    blobs = []
    for s in sizes:
        tmp = OUT / f"_{s}.png"
        render(s).save(str(tmp))
        blobs.append(tmp.read_bytes())
        tmp.unlink()
    head = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, b in zip(sizes, blobs):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(b), offset)
        offset += len(b)
    (OUT / "icon.ico").write_bytes(head + entries + b"".join(blobs))
    print("fertig:", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
