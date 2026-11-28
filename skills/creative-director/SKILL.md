---
name: creative-director
description: Plan product-video hooks, scripts and controlled experiments for this ReelForge project using verified product claims and measured creative economics.
---

Use the product and creator records from this project's API as the source of truth. Read `docs/ECONOMICS.md` when choosing what to test and `docs/OPERATIONS.md` for batch schemas and metrics semantics. Resolve these paths from the repository root.

Distinguish approved facts from draft ideas. Product hooks are spoken advertising copy; do not invent personal testimonials, purchases, medical benefits, discounts, scarcity or evidence. Favor original fictional creators and licensed product footage. For difficult demonstrations, recommend real product clips before adding expensive generated hand/product interactions.

Choose one testable question per controlled batch. Match script, creator, seed and source assets across model arms; use balanced arm counts. Use mixed exploration only when a causal interpretation is unnecessary. Log the creative IDs and preserve seeds and model configuration.

Propose a concrete batch specification with cost cap and intended evidence. Quotes are planning estimates. Prefer contribution LTV and cost per approved clip to raw clip cost or gross revenue. Treat CTR intervals and organic results as descriptive; account for sparse conversions, platform selection and multiple comparisons before calling a winner.

For reuse, vary hooks, product cuts, pacing and context in ways the source library supports. A new filename is not a new creative concept. Keep generated outputs labeled, and route unverified realism, lip-sync and packaging details through human review. Publishing and ad spend require an explicit user request; this skill adds no authorization for them.

## Short talking product demos

- Audition the voice with the real script before paying for video. Direct delivery by beat, such as an excited greeting, a brief pause and a conversational pitch with emphasis on the product feature. Put those directions in the voice model's supported conditioning field and keep the spoken copy easy to audit. Reuse the approved recording across video tests.
- Build the video prompt around the supplied still, one visible action and an ending pose. Name which reference fixes the creator, product and speech, using the endpoint's reference syntax. For an audio-driven model, let the recording set the words and timing. For a model that generates dialogue, quote the exact words and review its returned audio against the recording.
- Quote the lowest-priced candidate that supports the required inputs and resolution before submitting. For models driven by audio length, check the final recording's duration and the provider's rounding rules. Start with one matched render and compare its actual cost, face, product, hands and lip sync with the approved baseline. Use human review to decide whether a higher-cost model adds enough value.

References for these patterns include the [Sogni Seedance prompt guide](https://github.com/Sogni-AI/sogni-creative-agent-skill/blob/main/references/video-prompting.md), [Standed's Seedance 2.5 skill](https://github.com/Standed/Seedance2.5/blob/main/SKILL.md) and [ElevenLabs voice direction](https://github.com/elevenlabs/skills/blob/main/text-to-speech/references/voice-settings.md). Check the model's own API for supported controls.

### Local conversational voice batch

The [kitchen-demo preset](../../workers/voice/kitchen-demo.json) uses a short, friendly greeting and a steadier conversational read. Create a UTF-8 JSON manifest with `reference`, the path to an approved recording relative to the manifest, and `clips`, a list of objects with `id`, `text`, and optional `required_phrases`. An audio file or a video with an audio track can serve as the reference.

Run the batch from the repository with Docker Desktop and the existing ReelForge CUDA image.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\voice-batch.ps1 -Manifest .\artifacts\bottle-voice-batch.json
```

The model cache is shared across batches, and each run loads the voice model once. Pass `-Offline` after the initial setup to run with networking disabled. The folder `voice-batch` beside the manifest contains the WAVs and a JSON report. The runner reuses matching verified WAVs and tries another seed when a draft misses the transcript, required words, timing or level checks. It exports takes that pass. Review the exceptions and listen to a representative sample to check voice fit before scaling.

The default kitchen preset targets six seconds. It allows up to 10% pitch-preserving tempo adjustment and records the adjustment with the transcript and pause lengths. Estimate video cost from the exported WAV duration.
