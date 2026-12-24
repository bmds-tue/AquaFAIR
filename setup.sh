#!/usr/bin/env bash
# Creates the project's virtual environment (.venv) and installs dependencies.
# Usage (from the project folder):  bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"

# Find a Python >= 3.10 (the mcp package needs it)
PY=""
for c in python3.13 python3.12 python3.11 python3.10 /opt/homebrew/bin/python3 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -z "$PY" ]; then
  echo "No Python 3.10+ found. Install one with:  brew install python@3.12" >&2
  exit 1
fi
echo "Using $PY ($("$PY" --version))"

rm -rf .venv
"$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements-dev.txt -q

echo
echo "Done. Virtual environment: $(pwd)/.venv"
echo "Python for IntelliJ / Claude Desktop: $(pwd)/.venv/bin/python"
echo "Quick test:  .venv/bin/python aquafair_score.py examples/ebi_farmed_salmon.json"
