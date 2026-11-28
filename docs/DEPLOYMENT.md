# Deployment

## Resume at step 5 with self-hosted inference

1. Start Docker Desktop (WSL2 on Windows) or Docker Engine (Linux).
2. Keep the control app in demo mode while checking the installation.
3. Run `docker compose ps` and `curl.exe -fsS http://localhost:8000/api/health` in PowerShell. On Linux use `curl`. Open `http://localhost:8000` and sign in with the `UGC_TOKEN` from the root `.env`.
4. Set up a product with approved claims and footage. Upload an approved image of a fictional adult creator and select it as the creator's reference.
5. For a local test, start Kokoro and EchoMimicV3 Flash. For an InfiniteTalk test, deploy a RunPod Pod with the instructions below.
6. Submit one talking-video job and compare the raw footage and finished export with sound.

### Step 5. Start the local avatar worker

EchoMimicV3 Flash uses a 1.3B checkpoint with eight sampling steps. This profile uses CPU offload and a 512×512 area budget that preserves the source portrait's aspect ratio. Reserve at least 24 GB of free disk for the checkpoints in addition to the container images. [EchoMimicV3 source](https://github.com/antgroup/echomimic_v3) · [Flash weights and license](https://huggingface.co/BadToBest/EchoMimicV3/tree/main/echomimicv3-flash-pro)

In the root `.env`, set the following values and keep your existing `UGC_TOKEN` and `UGC_WORKER_TOKEN`.

```dotenv
UGC_MODE=production
FAL_KEY=
UGC_TTS_PROVIDER=local
UGC_VOICE_URL=http://voice:8091
UGC_ECHO_URL=http://echo:8092
UGC_ECHO_PROFILE=flash-512-8
UGC_WORKER_CONCURRENCY=1
UGC_SHARED_GPU=true
UGC_AUTO_APPROVE=false
```

```powershell
docker compose --profile voice --profile echo up -d --build api worker voice echo
docker compose logs -f echo
docker compose exec -T worker python -c "import httpx; print(httpx.get('http://echo:8092/health').json())"
```

The first start builds FlashAttention and downloads the pinned model weights. Once the health check returns `ok: true`, select **EchoMimicV3 Flash**, the approved creator, and a count of one in ReelForge. Keep the worker on the internal Docker network. With one controller worker and `UGC_SHARED_GPU=true`, ReelForge requests that other ComfyUI workers release model memory before switching models. Consecutive jobs on the same ComfyUI worker can use its cached weights.

### Step 5 alternative. Build and deploy InfiniteTalk on a RunPod Pod

Use one RunPod on-demand Pod and the upstream FP8 checkpoint. The Pod's HTTPS proxy serves the avatar API directly. For a comparison under $1/hr, RunPod lists the **48 GB L40** at **$0.82/hr**. A **32 GB RTX 5090** is also a candidate when a Community host is available within the cap. Our **48 GB A40** reached denoising at 480p and took over three minutes for its first sampling step. The trial ended before it produced video. GPU rate, available RAM and inventory depend on the host. [RunPod Pods](https://docs.runpod.io/pods/overview) · [RunPod pricing](https://www.runpod.io/pricing) · [InfiniteTalk FP8 instructions](https://github.com/MeiGen-AI/InfiniteTalk#3-run-with-the-quantization-model-only-support-run-with-single-gpu)

InfiniteTalk and Wan 2.1 are Apache-2.0. The audio encoder is MIT. InfiniteTalk's developer reports improved lip synchronization over MultiTalk, which still needs to be checked on our portrait and Kokoro speech. LTX-2.5 is a comparison candidate with audio-conditioned video, a 22B guided pipeline and a separate revenue-conditioned model license. HunyuanVideo-Avatar reports a slow 24 GB mode and its license excludes the EU, UK and South Korea. Neither alternative has been run with this pipeline. [InfiniteTalk weights](https://huggingface.co/MeiGen-AI/InfiniteTalk) · [Wan weights](https://huggingface.co/Wan-AI/Wan2.1-I2V-14B-480P) · [Audio encoder](https://huggingface.co/TencentGameMate/chinese-wav2vec2-base) · [LTX pipelines](https://github.com/Lightricks/LTX-2) · [LTX weights and terms](https://huggingface.co/Lightricks/LTX-2.5) · [HunyuanVideo-Avatar](https://github.com/Tencent-Hunyuan/HunyuanVideo-Avatar) · [Hunyuan license](https://github.com/Tencent-Hunyuan/HunyuanVideo-Avatar/blob/main/LICENSE)

Build on a Linux Docker builder or Docker Desktop in Linux container mode. This downloads CUDA image layers and dependencies. Model files download later on the GPU host.

```bash
docker build --tag YOUR_REGISTRY/reelforge-avatar:fp8-smoke workers/infinitetalk
docker push YOUR_REGISTRY/reelforge-avatar:fp8-smoke
```

Use that image in a custom Pod template. For a private image, add your container registry credentials in RunPod. Attach an **80 GB network volume** at `/workspace` in the same data center, and expose container port **8092** as an HTTP port through RunPod's HTTPS proxy. Use a network volume to keep weights and job state across Pod replacement. The root `.env` stays on the control machine. Set only these values in the Pod.

```dotenv
AVATAR_VOLUME_PATH=/workspace
AVATAR_QUANT=fp8
AVATAR_STEPS=40
AVATAR_SIZE=infinitetalk-480
AVATAR_PERSISTENT_PARAMS=0
UGC_WORKER_TOKEN=copy_the_existing_worker_token_from_root_env
```

The entrypoint puts checkpoints, cache and job state under `/workspace`. Give the image itself container disk capacity separately. Wait for model downloads to finish and verify readiness from the control machine.

```powershell
curl.exe -fsS https://YOUR_POD_ID-8092.proxy.runpod.net/health
```

Set a stop time before launching. Budget for model downloads, image startup, failed attempts and volume charges. Stop the Pod after collecting the result and logs. A retained volume continues to incur storage charges. To compare quality on the same portrait and script, test `AVATAR_SIZE=infinitetalk-720` with a new controller profile label. Increase `AVATAR_PERSISTENT_PARAMS` only after measuring headroom at the chosen resolution. For the full-precision worker, leave `AVATAR_QUANT` empty and provision at least 120 GB of model storage plus more host RAM. [RunPod storage](https://docs.runpod.io/pods/storage/types)

### Step 6. Connect the app and verify a clip

For InfiniteTalk, update the root `.env` after the Pod health check passes. Enter the Pod's actual hourly quote. Both avatar routes can start with an uploaded portrait.

```dotenv
UGC_MODE=production
FAL_KEY=
UGC_TTS_PROVIDER=local
UGC_VOICE_URL=http://voice:8091
UGC_AVATAR_TRANSPORT=http
UGC_AVATAR_URL=https://YOUR_POD_ID-8092.proxy.runpod.net
UGC_AVATAR_PROFILE=infinitetalk-fp8-480-40
UGC_GPU_HOURLY=0.50
UGC_WORKER_CONCURRENCY=1
UGC_MAX_ATTEMPTS=1
UGC_AUTO_APPROVE=false
```

```powershell
docker compose --profile voice up -d --build api worker voice
docker compose ps
docker compose exec -T worker python -c "import httpx; print(httpx.get('http://voice:8091/health').json())"
```

In the app, choose the product and creator, select **InfiniteTalk**, and set count to 1 and duration to 15 seconds. Use the app's displayed first-pass quote to set the batch budget. The app budgets for the job, while the Pod invoice also includes time spent starting, downloading, compiling if applicable and idling. The voice model initializes on the first request.

On the Pod, record GPU memory samples while the clip renders. Stop sampling with Ctrl+C after the job.

```bash
nvidia-smi --query-gpu=timestamp,name,memory.total,memory.used,utilization.gpu --format=csv -lms 500 | tee /workspace/smoke-gpu.csv
```

Review `/workspace/outputs/<job-key>/state.json` and `inference.log`. The worker limits inference to 3500 seconds and the controller polls for up to one hour. An interrupted controller can reconnect using the retained job key. Keep the endpoint, profile label and workspace fixed while reconciling a job. Review the video with sound, check mouth timing on plosives, identity drift, artifacts and captions, then approve and export. Record elapsed app time, worker runtime, sampled peak VRAM, actual billed spend and the export's duration and dimensions.

On HTTP workers, `GET /jobs/<job-key>/log` returns the latest inference output when called with the worker bearer token.

### Step 7. Enable optional automatic portraits

Set `UGC_PORTRAIT_URL=http://portrait:8188` and run the dedicated ComfyUI profile on a GPU-capable controller. It downloads only the pinned SDXL checkpoint. An approved uploaded portrait bypasses the generator. Creators with the same description reuse a seeded portrait across batches, so use distinctive descriptions for different fictional creators. Keep ComfyUI on the private Docker network. Confirm this profile's GPU fit separately before using it on the 5070. [SDXL model and OpenRAIL++ terms](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0)

```powershell
docker compose --profile voice --profile portrait up -d --build api worker voice portrait
docker compose exec -T worker python -c "import httpx; print(httpx.get('http://portrait:8188/system_stats').status_code)"
```

### Step 8. Benchmark within the approved budget

Keep the same portrait and product and record each result's settings and review decision. Calculate **cost per accepted export** as total billed GPU and storage spend for the run, including failed and rejected attempts, divided by accepted exports. If zero exports pass review, record the full spend and a zero acceptance count. Compare cold and warm runs before scaling. Consider RunPod Serverless once the container and output are validated. Start with zero active workers and a maximum of one. Account for cold-start billing, storage and the inline video response size. [RunPod Serverless pricing](https://docs.runpod.io/serverless/pricing)

## RTX 5070: optional local B-roll

Prerequisites: current NVIDIA driver; Docker GPU access through NVIDIA Container Toolkit on Linux or Docker Desktop WSL2 GPU integration on Windows. Confirm before building:

```bash
nvidia-smi
docker run --rm --gpus all nvidia/cuda:12.8.1-base-ubuntu22.04 nvidia-smi
```

The worker uses a CUDA 12.8 / PyTorch 2.8 image, since the RTX 50-series needs Blackwell-compatible wheels. The machine running the GPU container must be Linux x86_64 or Windows through WSL2; this is not a Mac GPU container.

```dotenv
UGC_COMFY_URL=http://comfyui:8188
UGC_LOCAL_HOURLY=0.10
# Verified on the 12 GB RTX 5070 Laptop with 24 GB allocated to WSL.
UGC_WAN_CPU_VAE=false
```

```bash
docker compose --profile gpu up -d --build api worker comfyui
docker compose logs -f comfyui
```

On first start, the worker downloads the 5B diffusion checkpoint, FP8 text encoder and VAE at pinned Hugging Face revisions. Reserve **at least 40 GB free disk** for downloads/caches and model files, plus space for images/outputs. They are not bundled. Download time depends on bandwidth. Docker's image storage also needs free disk.

The graph generates 480×832 portrait footage, 81 frames at 24 fps, with 20 steps. ComfyUI uses `--lowvram` and tiled decoding with core nodes. On the 12 GB RTX 5070 Laptop, GPU decoding produced complete clips in 8m 26s cold and 3m 33s warm through ReelForge. The CPU decode run was stopped at 20 minutes. Short motion clips loop under the voiceover and are exported at the controller's configured size. The export can be upscaled from the generated resolution.

The first RTX 5070 Laptop run hit a WSL out-of-memory kill at the default 16 GB limit. On a 32 GB Windows host, the retry reached denoising and decoding after setting `memory=24GB` and `swap=16GB` under `[wsl2]` in `%UserProfile%\.wslconfig` and restarting WSL and Docker Desktop. [Microsoft WSL configuration](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)

If you hit an OOM:

- Close other GPU applications, keep one worker, and avoid loading Ollama on that GPU.
- In `apps/api/ugc/workflows.py`, lower `length` to 49 or lower dimensions in multiples of 32, then rebuild the control image.
- Inspect `docker compose logs comfyui` and the job's provider prompt ID. Resume only after resolving the failure; do not blindly resubmit uncertain jobs.

The ComfyUI service stays on the internal Docker network. A standalone deployment is also included in `workers/comfyui/compose.yaml`, bound only to loopback. It is an inference dependency, not a public web service.

## Ollama script selection

The cheapest predictable default assembles approved copy without an LLM. For locally selected claim ordering:

```bash
ollama pull qwen2.5:3b
```

```dotenv
UGC_SCRIPT_PROVIDER=ollama
UGC_OLLAMA_URL=http://host.docker.internal:11434
UGC_OLLAMA_MODEL=qwen2.5:3b
```

Ollama only returns indices into the approved claims; it cannot introduce arbitrary generated product promises. Ensure Ollama is reachable from the worker container. Use CPU mode or run it on another host when local video needs the 5070.

## Remote access and persistence

Default control-app ports bind to `127.0.0.1`. For remote access, use a VPN or HTTPS reverse proxy, a random `UGC_TOKEN`, and `UGC_SECURE_COOKIE=true` behind HTTPS. Preserve the request Host and Origin consistently. This is a single-workspace app with a shared token, not a multi-tenant public SaaS.

Named volumes store the database and media. `docker compose down` preserves them; **`down -v` deletes them**. Follow the backup procedure in [OPERATIONS.md](OPERATIONS.md) before migrating. GPU model volumes and control-app data volumes are distinct.
