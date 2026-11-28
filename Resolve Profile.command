#!/bin/bash
# Resolve Profile – Oberfläche starten (macOS). Doppelklick im Finder.
cd "$(dirname "$0")" || exit 1
if [ ! -x ".venv/bin/python" ]; then
    echo "Erst einrichten:"
    echo "  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 -m venv .venv"
    echo "  .venv/bin/pip install -r requirements.txt"
    exit 1
fi
exec .venv/bin/python launcher_gui.py "$@"
