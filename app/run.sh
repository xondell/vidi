#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

if [[ ! -d .venv ]]; then
  echo "Run ./setup_ubuntu.sh first."
  exit 1
fi

source .venv/bin/activate
if [[ -f .cuda_env ]]; then
  source .cuda_env
fi

echo "vidi: http://127.0.0.1:7860"
python -m uvicorn app:app --host 127.0.0.1 --port 7860
