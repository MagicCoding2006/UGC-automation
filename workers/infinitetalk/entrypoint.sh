#!/usr/bin/env bash
set -euo pipefail
volume_path=${AVATAR_VOLUME_PATH:-${RUNPOD_VOLUME_PATH:-}}
if [ -n "$volume_path" ]; then
  mkdir -p "$volume_path/models" "$volume_path/cache" "$volume_path/outputs"
  ln -sfnT "$volume_path/models" /models
  ln -sfnT "$volume_path/cache" /cache
  if [ "${AVATAR_SERVERLESS:-false}" != true ]; then
    export OUTPUT_DIR="$volume_path/outputs"
  fi
fi
if [ "${AVATAR_SERVERLESS:-false}" != true ] && [ -z "${UGC_WORKER_TOKEN:-}" ]; then echo 'Set UGC_WORKER_TOKEN before exposing the worker.'; exit 1; fi
if [ "${AVATAR_ENGINE:-infinitetalk}" = echomimic ]; then
  python /service/echo_models.py
else
  python /service/download_models.py
fi
if [ "${AVATAR_SERVERLESS:-false}" = true ]; then exec python /service/runpod_handler.py; fi
exec uvicorn server:app --app-dir /service --host 0.0.0.0 --port 8092 --workers 1
