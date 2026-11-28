"""Render and check a batch of local VoxCPM2 voiceovers from one reference."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

VOICE_MODEL = "openbmb/VoxCPM2"
VOICE_REVISION = "7936080b41163874f38610f46f438e2c0757f9fd"
ASR_MODEL = "openai/whisper-tiny.en"
ASR_REVISION = "87c7102498dcde7456f24cfd30239ca606ed9063"


def words(text):
    text = text.lower().replace("’", "'")
    text = re.sub(r"\b(?:y'all|you all)\b", "yall", text)
    text = re.sub(r"\bevery day\b", "everyday", text)
    text = re.sub(r"\b3\b", "three", text)
    return re.findall(r"[a-z0-9]+", text)


def word_error_rate(expected, observed):
    row = list(range(len(observed) + 1))
    for index, word in enumerate(expected, 1):
        next_row = [index]
        for j, alternative in enumerate(observed, 1):
            next_row.append(min(row[j] + 1, next_row[-1] + 1, row[j - 1] + (word != alternative)))
        row = next_row
    return row[-1] / len(expected)


def active_blocks(audio, rate):
    step = rate // 100
    usable = len(audio) - len(audio) % step
    blocks = audio[:usable].reshape(-1, step)
    levels = np.sqrt(np.mean(blocks ** 2, axis=1))
    return np.flatnonzero(levels > 10 ** (-43 / 20))


def wav_checks(samples, rate, script, preset):
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    step = rate // 100
    if len(audio) < step or not np.isfinite(audio).all():
        return audio, {}, ["invalid waveform"]
    audible = active_blocks(audio, rate)
    if audible.size == 0:
        return audio, {}, ["no audible speech"]

    # Keep natural internal breaths. Only trim silence outside the spoken line.
    start = max(0, int(audible[0]) - 5) * step
    end = min(len(audio), (int(audible[-1]) + 10) * step)
    audio = audio[start:end]
    original_seconds = len(audio) / rate
    tempo = 1.0
    if original_seconds > preset["max_seconds"]:
        multiplier = original_seconds / (preset["max_seconds"] - 0.04)
        if multiplier <= preset["max_tempo_multiplier"]:
            tempo = multiplier
            packed = subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1",
                "-i", "pipe:0", "-af", f"atempo={tempo:.6f}", "-f", "f32le", "pipe:1",
            ], input=audio.astype("<f4").tobytes())
            audio = np.frombuffer(packed, dtype="<f4")
            audible = active_blocks(audio, rate)
            if audible.size == 0:
                return audio, {}, ["no audible speech after time fit"]

    seconds = len(audio) / rate
    pauses = np.diff(audible) - 1
    longest_pause = (int(pauses.max()) if pauses.size else 0) / 100
    pace = 60 * len(words(script)) / seconds
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))
    gain = min(10 ** (preset["target_rms_dbfs"] / 20) / rms, 10 ** (-1.5 / 20) / peak)
    failures = []
    if seconds > preset["max_seconds"]:
        failures.append("duration above the preset limit")
    if longest_pause > preset["max_pause_seconds"]:
        failures.append("long internal pause")
    if not preset["min_words_per_minute"] <= pace <= preset["max_words_per_minute"]:
        failures.append("speech pace outside preset range")
    if np.mean(np.abs(audio) >= 0.999) > 0.001:
        failures.append("source waveform clips")
    metrics = {
        "seconds": round(seconds, 3),
        "original_seconds": round(original_seconds, 3),
        "tempo_multiplier": round(tempo, 4),
        "longest_pause_seconds": longest_pause,
        "words_per_minute": round(pace),
        "rms_dbfs": round(20 * np.log10(rms * gain), 1),
        "peak_dbfs": round(20 * np.log10(peak * gain), 1),
    }
    return audio * gain, metrics, failures


def atomic_json(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8",
                                     suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    temporary.chmod(0o644)
    temporary.replace(path)


def atomic_wav(path, data, rate):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".wav", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        sf.write(temporary, data, rate, subtype="PCM_16")
        temporary.chmod(0o644)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_models(offline):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import pipeline
    from voxcpm import VoxCPM

    torch.set_num_threads(4)
    if not torch.cuda.is_available():
        raise RuntimeError("VoxCPM2 requires CUDA for this batch")
    voice_path = snapshot_download(
        VOICE_MODEL, revision=VOICE_REVISION, local_files_only=offline,
        allow_patterns=["*.json", "*.safetensors", "*.pth", "tokenization_voxcpm2.py"],
    )
    asr_path = snapshot_download(
        ASR_MODEL, revision=ASR_REVISION, local_files_only=offline,
        allow_patterns=["*.json", "*.txt", "model.safetensors"],
    )
    asr = pipeline("automatic-speech-recognition", model=asr_path, device=-1)
    model = VoxCPM.from_pretrained(voice_path, optimize=False, load_denoiser=False)
    return torch, model, asr


def cached_result(report_path, output_path, signature):
    if not report_path.is_file() or not output_path.is_file():
        return None
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report["status"] == "passed" and report["signature"] == signature:
            if report["wav_sha256"] == checksum(output_path):
                return {**report, "cached": True}
    except (OSError, ValueError, KeyError):
        return None
    return None


def run_clip(clip, preset, reference_wav, output, report, models):
    torch, voice, asr = models
    rate = int(voice.tts_model.sample_rate)
    script = clip["text"]
    expected = words(script)
    phrases = [" ".join(words(phrase)) for phrase in clip.get("required_phrases", [])]
    conditioned_text = f"({preset['direction']}){script}"
    for attempt in range(preset["max_attempts"]):
        seed = clip.get("seed", preset["seed"]) + attempt
        started = time.monotonic()
        torch.manual_seed(seed)
        samples = voice.generate(
            text=conditioned_text, reference_wav_path=str(reference_wav),
            cfg_value=2.0, inference_timesteps=10, normalize=False, denoise=False,
        )
        audio, metrics, failures = wav_checks(samples, rate, script, preset)
        transcript = ""
        if not failures:
            transcript = asr({"raw": audio, "sampling_rate": rate})["text"].strip()
            observed = words(transcript)
            error_rate = word_error_rate(expected, observed)
            metrics["word_error_rate"] = round(error_rate, 3)
            if error_rate > preset["max_word_error_rate"]:
                failures.append("transcript differs from the script")
            normalized_transcript = f" {' '.join(observed)} "
            for phrase in phrases:
                if f" {phrase} " not in normalized_transcript:
                    failures.append(f"transcript missing {phrase!r}")
        report["attempts"].append({
            "seed": seed, "metrics": metrics, "transcript": transcript, "failures": failures,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        })
        if not failures:
            atomic_wav(output, audio, rate)
            report.update(status="passed", wav=output.name, wav_sha256=checksum(output))
            return report
    report["status"] = "needs_review"
    return report


def read_batch(path):
    batch = json.loads(path.read_text(encoding="utf-8-sig"))
    ids = set()
    for clip in batch["clips"]:
        identifier = clip["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", identifier) or identifier in ids:
            raise ValueError(f"Invalid or duplicate clip ID {identifier!r}")
        if not 1 <= len(clip["text"].strip()) <= 500 or not words(clip["text"]):
            raise ValueError(f"Invalid script for {identifier}")
        if any(not words(phrase) for phrase in clip.get("required_phrases", [])):
            raise ValueError(f"Empty required phrase for {identifier}")
        ids.add(identifier)
    if not ids:
        raise ValueError("Add at least one clip to the batch")
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--preset", type=Path, default=Path(__file__).with_name("kitchen-demo.json"))
    parser.add_argument("--offline", action="store_true", help="Only load model weights from the local cache")
    args = parser.parse_args()
    batch = read_batch(args.manifest)
    preset = json.loads(args.preset.read_text(encoding="utf-8-sig"))
    reference = (args.manifest.parent / batch["reference"]).resolve(strict=True)
    reference_sha = checksum(reference)
    output_dir = args.manifest.parent / "voice-batch"
    output_dir.mkdir(exist_ok=True)
    started = time.monotonic()
    models = None
    results = []
    with tempfile.TemporaryDirectory() as temp:
        ref_wav = Path(temp) / "reference.wav"
        for clip in batch["clips"]:
            signature = hashlib.sha256(json.dumps([
                reference_sha, VOICE_REVISION, ASR_REVISION, preset, clip,
                checksum(Path(__file__)),
            ], sort_keys=True).encode()).hexdigest()
            base = output_dir / f"{clip['id']}-{signature[:12]}"
            report_path, output = base.with_suffix(".json"), base.with_suffix(".wav")
            result = cached_result(report_path, output, signature)
            if result is None:
                if models is None:
                    subprocess.run([
                        "ffmpeg", "-nostdin", "-v", "error", "-i", str(reference),
                        "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(ref_wav),
                    ], check=True)
                    models = load_models(args.offline)
                result = run_clip(clip, preset, ref_wav, output, {
                    "id": clip["id"], "signature": signature, "script": clip["text"],
                    "reference_sha256": reference_sha, "attempts": [],
                }, models)
                atomic_json(report_path, result)
            results.append(result)
            print(json.dumps({"id": result["id"], "status": result["status"],
                              "cached": result.get("cached", False), "wav": result.get("wav")}),
                  flush=True)
    index = {"preset": preset["name"], "model": VOICE_MODEL, "revision": VOICE_REVISION,
             "elapsed_seconds": round(time.monotonic() - started, 2), "clips": results}
    atomic_json(output_dir / f"{args.manifest.stem}-report.json", index)
    return int(any(item["status"] != "passed" for item in results))


if __name__ == "__main__":
    raise SystemExit(main())
