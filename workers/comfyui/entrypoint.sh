#!/usr/bin/env bash
set -euo pipefail
python /opt/download_models.py
flags=(--listen 0.0.0.0 --port 8188 --lowvram --disable-auto-launch --disable-all-custom-nodes --preview-method none)
if [ "${COMFY_CPU_VAE:-true}" = true ]; then
    flags+=(--cpu-vae)
fi
exec python main.py "${flags[@]}"
