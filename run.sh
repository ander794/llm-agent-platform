#!/usr/bin/env bash
# Convenience launcher: creates a venv, installs deps, starts the server.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

[ -f .env ] || cp .env.example .env

echo "→ Open http://127.0.0.1:8000"
exec uvicorn backend.main:app --reload --port 8000
