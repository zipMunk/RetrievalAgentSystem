#!/usr/bin/env bash

set -euo pipefail

if [ ! -f ".venv/bin/activate" ]; then
  echo "Virtual environment not found. Run setup first: python -m venv .venv"
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
