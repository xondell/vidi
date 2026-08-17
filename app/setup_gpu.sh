#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"
source .venv/bin/activate

python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"

NVIDIA_ROOT="$(python -c 'import site; print(site.getsitepackages()[0])')/nvidia"
cat > "$HERE/.cuda_env" <<EOF
export LD_LIBRARY_PATH="$NVIDIA_ROOT/cublas/lib:$NVIDIA_ROOT/cudnn/lib\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
EOF

source "$HERE/.cuda_env"
python - <<'PY'
import ctypes
ctypes.CDLL("libcublas.so.12")
ctypes.CDLL("libcudnn.so.9")
print("CUDA libraries OK")
PY
echo "GPU acceleration configured."
