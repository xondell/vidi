#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$ROOT/app"
OUT="$ROOT/downloads/vidi-ubuntu.zip"

command -v zip >/dev/null 2>&1 || {
  echo "zip is missing. Install it with: sudo apt install zip"
  exit 1
}

mkdir -p "$ROOT/downloads"
rm -f "$OUT"

cd "$APP"
zip -qr "$OUT" . \
  -x ".venv/*" \
  -x "data/*" \
  -x "__pycache__/*" \
  -x "*.pyc" \
  -x ".DS_Store"

echo "Built: $OUT"
du -h "$OUT"
