#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

echo "[1/3] Installing Ubuntu packages..."
sudo apt update
sudo apt install -y ffmpeg python3 python3-venv python3-pip fonts-dejavu-core

echo "[2/3] Creating virtual environment..."
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel
python -m pip install -r requirements.txt

echo "[3/3] Ready."
echo
echo "Run: ./run.sh"
echo "Open: http://127.0.0.1:7860"
