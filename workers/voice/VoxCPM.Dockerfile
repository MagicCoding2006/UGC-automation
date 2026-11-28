FROM reelforge-echo:latest

RUN python -m pip install --no-cache-dir voxcpm==2.0.3 torchcodec==0.7.0

ENV HF_HOME=/models HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DOWNLOAD_TIMEOUT=75
ENTRYPOINT ["python", "-u", "/batch/voice_batch.py"]
