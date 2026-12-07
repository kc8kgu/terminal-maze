#!/usr/bin/env bash
# Run Terminal Maze. On first run (or after requirements.txt changes) this
# creates .venv and installs the packages; after that it starts straight away.
# Arguments are passed on to maze.py, e.g. ./play.sh --level 5 --seed 42
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
    py=$(command -v python3 || command -v python || true)
    if [ -z "$py" ]; then
        echo "Python 3 is needed but wasn't found on PATH." >&2
        exit 1
    fi
    echo "Creating .venv..."
    "$py" -m venv .venv
fi

if ! cmp -s requirements.txt .venv/requirements.installed; then
    echo "Installing packages..."
    .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
    cp requirements.txt .venv/requirements.installed
fi

exec .venv/bin/python maze.py "$@"
