#!/bin/bash
# "Resolve Profile.app" bauen (macOS). Ergebnis: dist/v<Version>/Resolve Profile.app
# Alte Builds werden nie überschrieben: __version__ in launcher.py erhöhen, dann bauen.
cd "$(dirname "$0")/.." || exit 1
VPY=".venv/bin/python"
if [ ! -x "$VPY" ]; then
    echo "Erst einrichten: python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    exit 1
fi
VERSION=$("$VPY" -c "from launcher import __version__; print(__version__)") || exit 1
OUT="dist/v$VERSION"
if [ -e "$OUT" ]; then
    echo "Build $OUT existiert bereits und wird nicht überschrieben."
    echo "Bitte __version__ in launcher.py erhöhen."
    exit 1
fi
"$VPY" -m pip install --quiet "pyinstaller>=6.6" || exit 1
"$VPY" packaging/make_icon.py || exit 1
"$VPY" -m PyInstaller packaging/ResolveProfile.spec --noconfirm --distpath "$OUT" --workpath "build/v$VERSION" || exit 1
echo
echo "Fertig (Version $VERSION): $(pwd)/$OUT/Resolve Profile.app"
echo "Die App ist nicht signiert. Auf einem anderen Mac beim ersten Start: Rechtsklick -> Öffnen."
