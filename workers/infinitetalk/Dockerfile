# Build this on the rented GPU host or in your container registry's CI.
# CUDA 12.8 / torch 2.8 also supports Blackwell GPUs; do not use old cu121 wheels.
FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-devel AS avatar-base
ARG INFINITALK_REF=50aa0a94184315407a991ae804d9b58d6d311ba8
RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg espeak-ng libsndfile1 libgl1 libglib2.0-0 build-essential && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/MeiGen-AI/InfiniteTalk.git /opt/InfiniteTalk && cd /opt/InfiniteTalk && git checkout "$INFINITALK_REF"
WORKDIR /opt/InfiniteTalk
COPY constraints.txt /opt/gpu-constraints.txt
RUN pip install --no-cache-dir -c /opt/gpu-constraints.txt packaging ninja psutil wheel && MAX_JOBS=4 pip install --no-cache-dir -c /opt/gpu-constraints.txt flash-attn==2.8.3 --no-build-isolation
RUN pip install --no-cache-dir -c /opt/gpu-constraints.txt -r requirements.txt librosa==0.10.2.post1 soundfile==0.13.1 kokoro==0.9.4 fastapi==0.115.12 uvicorn==0.34.2 python-multipart==0.0.20 huggingface-hub==0.34.4 transformers==4.51.3 diffusers==0.35.1 xfuser==0.4.3
RUN pip install --no-cache-dir -c /opt/gpu-constraints.txt runpod==1.7.13
RUN pip install --no-cache-dir --no-deps --index-url https://download.pytorch.org/whl/cu128 xformers==0.0.32.post2
# The pinned upstream code imports ArgSpec, which Python 3.11 removed.
# Use PyTorch audio cross-attention to support both FP32 and BF16 input.
COPY attention_compat.py /opt/InfiniteTalk/attention_compat.py
RUN sed -i '/^from inspect import ArgSpec$/d' wan/multitalk.py && \
    sed -i '/^import xformers.ops/a from attention_compat import audio_attention' wan/modules/attention.py && \
    sed -i 's/xformers\.ops\.memory_efficient_attention(/audio_attention(/g' wan/modules/attention.py
# This pinned xFormers release accepts the compatible 2.8.3 kernels with the version check disabled.
ENV XFORMERS_IGNORE_FLASH_VERSION_CHECK=1
COPY download_models.py /service/download_models.py
COPY runpod_handler.py /service/runpod_handler.py
COPY entrypoint.sh /service/entrypoint.sh
RUN sed -i 's/\r$//' /service/entrypoint.sh && chmod +x /service/entrypoint.sh
ENV PYTHONPATH=/opt/InfiniteTalk PYTHONUNBUFFERED=1 HF_HOME=/cache/huggingface
EXPOSE 8092
ENTRYPOINT ["/service/entrypoint.sh"]

FROM avatar-base AS echomimic
ARG ECHO_REF=7e89489ca51c0d008fc1963ec6c03fc5bd0b9397
RUN git clone https://github.com/antgroup/echomimic_v3.git /opt/EchoMimicV3 && cd /opt/EchoMimicV3 && git checkout "$ECHO_REF"
WORKDIR /opt/EchoMimicV3
RUN pip install --no-cache-dir -c /opt/gpu-constraints.txt huggingface-hub==0.34.4 timm tomesd torchdiffeq torchsde omegaconf imageio[pyav] tensorboard beautifulsoup4 func_timeout moviepy==2.2.1
# Respect the local VRAM limit. The upstream Flash CLI moves all components to CUDA.
RUN sed -i '/^    pipeline.to(device=device)$/d' infer_flash.py && \
    sed -i '/^    generator = torch.Generator/i\    pipeline.enable_sequential_cpu_offload()' infer_flash.py
# Use the Diffusers 0.35 loader and map the pinned T5 checkpoint from disk.
RUN sed -i 's/^                from diffusers.models.modeling_utils import/                from diffusers.models.model_loading_utils import/; s/torch.load(pretrained_model_path, map_location="cpu")/torch.load(pretrained_model_path, map_location="cpu", mmap=True)/' src/wan_text_encoder.py
COPY echo_models.py /service/echo_models.py
COPY server.py /service/server.py
ENV AVATAR_ENGINE=echomimic PYTHONPATH=/opt/EchoMimicV3

FROM avatar-base AS infinitetalk
COPY server.py /service/server.py
