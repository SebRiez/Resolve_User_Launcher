# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Build von Resolve Profile (macOS: "Resolve Profile.app").
# Aufruf über packaging/build_mac.command bzw. packaging\build_win.bat (oder GitHub Actions).
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from launcher import __version__   # noqa: E402

a = Analysis(
    [str(ROOT / "launcher_gui.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "assets" / "icon.png"), "assets"),        # Fenstersymbol
           (str(ROOT / "THIRD_PARTY_NOTICES.md"), ".")],         # MIT-Hinweis (keyboardpreset.py)
    hiddenimports=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "numpy",
              "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtSvg"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Resolve Profile",
    console=False,
    upx=False,
    icon=str(ROOT / "packaging" / "icon" / "icon.ico") if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="Resolve Profile")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Resolve Profile.app",
        icon=str(ROOT / "packaging" / "icon" / "icon.icns"),
        bundle_identifier="de.aufschnitt.resolveprofile",
        version=__version__,
        info_plist={
            "CFBundleDisplayName": "Resolve Profile",
            "CFBundleShortVersionString": __version__,
            "LSMinimumSystemVersion": "14.0",
            "NSHighResolutionCapable": True,
            "NSRequiresAquaSystemAppearance": False,
        },
    )
