# Validation and practical limits

The source includes an executable test suite and CI workflow. Latest complete local run passed **27 tests**. Tests use local fixtures and protocol mocks.

## Verified locally

- Frontend dependency installation and production Vite build.
- Python module compilation and API HTTP health/static frontend response.
- Product/creator persistence and immutable job snapshots.
- Matched script/creator/seed assignment for model experiments.
- Exclusive job claims under concurrency and expired-lease recovery.
- Concurrent budget reservations cannot oversubscribe a batch cap.
- Stable idempotency keys and actual-file cache lookup.
- Demo mode blocks paid generation routes.
- Ambiguous paid submissions stop without a new POST or cost reservation.
- Token authentication guards API and media, with same-origin mutation protection.
- Transactional metrics validation and replacement of daily snapshots without double counting.
- Correct CTR, CAC and contribution-LTV calculations.
- Blocked wording prevents a script from advancing.
- CPU Kokoro generated a real WAV through the authenticated Docker service on the Windows controller.
- Fal-free SDXL portrait submission and identity reuse through mocked ComfyUI responses.
- InfiniteTalk CLI startup and small FlashAttention and xFormers CUDA operations in a disposable RTX 5070 Laptop GPU container. This check loaded no avatar weights.
- Async avatar worker authentication, persistent keys, duplicate submission handling and result readiness.
- Short talking-source video is rejected when it cannot cover the recorded speech.
- Complete free demo: system speech → actual FFmpeg vertical H.264/AAC MP4 → burned captions/SRT → full-decode QA → recorded human review → downloadable ZIP with manifest/CSV.
- A separate 720×1280 demo render, with audio, subtitles and a visually inspected poster. This is a labeled workflow preview, not an AI-avatar quality sample.
- Original hook drafts from supplied facts and fictional creator briefs without a paid provider.
- Compose configuration validation, including compatibility with device reservations rather than newer `gpus` shorthand.

Run `pytest -q` to see the current count and results. Integration tests use FFmpeg and espeak-ng or macOS `say`; the CI image installs those tools. The initial test run exposed and fixed an import-column mismatch and a strict FFmpeg timestamp parsing issue.

## Not verified in this environment

- Visual/interactive browser QA: the available browser runtime reported no connected browser. HTTP responses and frontend compilation passed, but that does not prove every screen is visually correct at every viewport.
- Comparison of approved-clip rates, lip-sync quality and actual costs across repeated runs.
- A complete InfiniteTalk output from a rented GPU. The A40 test reached 480p denoising and was terminated during the pilot.
- Real Facebook/TikTok publication, platform acceptance, attribution, or profitable acquisition. No account publishing integration is present.

## Hardware pilot

| Test | Observed result |
| --- | --- |
| EchoMimicV3 Flash on RTX 5070 Laptop, 12 GB VRAM | ReelForge completed an 11.2-second captioned talking-head export with Kokoro and the approved fictional portrait. The eight-step, 512×512-area profile took 16m 38s end to end. The source is 384×672 at 25 fps with 273 frames. Sampled peak GPU memory was 7,059 MiB. The render is awaiting human review. |
| SDXL on RTX 5070 Laptop | The local portrait workflow produced a 768×1024 fictional creator image in 61 seconds, including submission and download. |
| Wan 2.2 5B on RTX 5070 Laptop, 12 GB VRAM | Three 480×832, 81-frame renders with GPU VAE decoding passed full-decode checks. The first two runs took 8m 26s cold and 3m 33s warm and produced phones for the bottle brief. After naming the product and removing the ambiguous camera wording, a new cold run showed a bottle and took 9m 40s end to end. Packaging, hands and other details remain review criteria. |
| InfiniteTalk FP8 on RunPod A40, 48 GB VRAM | The $0.59/hr Pod reached sampling after compatibility fixes. The first sampling step took over three minutes and the trial produced no finished clip. |

The RunPod prepaid balance dropped by approximately $0.33 across the pilot. Both rented Pods were terminated and the account showed zero active Pods. Local runs incurred zero provider charges. Electricity and accepted-clip cost were outside this measurement. The EchoMimic and Wan runs used a 24 GB WSL memory limit and 16 GB swap. The successful EchoMimic run reached approximately 21.5 GiB of peak container memory and 10 MiB of peak swap.

## A minimal hardware acceptance check

1. One EchoMimicV3 Flash or InfiniteTalk FP8 clip using CPU Kokoro and an approved portrait. Review its source video, original audio and final cut.
2. One SDXL portrait generation through the app and reuse on a second job.
3. One 480×832/81-frame Wan job on the 5070, recording peak VRAM/RAM and wall-clock time.
4. An interrupted/resumed job and an invoice reconciliation before increasing batch size.
5. A small balanced benchmark scored by humans, then a limited publishing experiment with actual metrics.

Passing these establishes evidence for your selected configuration; it does not guarantee acceptance rates or a 3:1 LTV:CAC ratio at scale.
