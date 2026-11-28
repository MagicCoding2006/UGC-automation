ARG LIPSYNC_BASE_IMAGE=pytorch/pytorch:2.8.0-cuda12.8-cudnn9-devel
FROM ${LIPSYNC_BASE_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg espeak-ng fonts-dejavu-core libsndfile1 libgl1 libglib2.0-0 build-essential && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY apps/api/requirements.txt /app/apps/api/requirements.txt
COPY workers/lipsync/ /opt/lipsync/
RUN python -m pip install --no-cache-dir -r apps/api/requirements.txt && python /opt/lipsync/setup.py --install
COPY apps/api/ /app/apps/api/
RUN useradd -m -u 10001 studio
ENV PYTHONPATH=/app/apps/api UGC_DATA_DIR=/app/data PYTHONUNBUFFERED=1 HF_HUB_DISABLE_TELEMETRY=1 OMP_NUM_THREADS=4
ENTRYPOINT ["python", "/opt/lipsync/entrypoint.py"]
CMD ["python", "-m", "ugc.worker"]
