"""Apply LatentSync directly to an existing video and its supplied voiceover."""

import argparse
import functools
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
WORK = Path('/cache/ghk-lipsync')
REPO = WORK / 'LatentSync'
sys.path.insert(0, str(REPO))

import onnxruntime
import torch
from accelerate.utils import set_seed
from diffusers import AutoencoderKL, DDIMScheduler
from omegaconf import OmegaConf

from latentsync.models.unet import UNet3DConditionModel
from latentsync.pipelines import lipsync_pipeline
from latentsync.utils.util import read_video
from latentsync.whisper.audio2feature import Audio2Feature


STEPS = 20
GUIDANCE = 1.3
FPS = 24


def video_stream(path):
    command = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
               'stream=width,height,r_frame_rate,nb_frames,duration', '-of', 'json', str(path)]
    return json.loads(subprocess.check_output(command))['streams'][0]


def voice_hash(path):
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-c', 'copy',
               '-f', 'hash', '-hash', 'sha256', '-']
    return subprocess.check_output(command)


def run_ffmpeg(*args):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *map(str, args)], check=True)


class AudioForVideo(Audio2Feature):
    def __init__(self, *, frames, **kwargs):
        super().__init__(**kwargs)
        self.frames = frames

    def feature2chunks(self, feature_array, fps):
        return [self.get_sliced_feature(feature_array, vid_idx=index, fps=fps)[0] for index in range(self.frames)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--video', required=True, type=Path)
    parser.add_argument('--audio', type=Path, help='Optional voiceover. Defaults to the input video audio.')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    video, output = args.video.resolve(strict=True), args.output.resolve()
    voice = args.audio.resolve(strict=True) if args.audio else video
    report_path = args.report.resolve() if args.report else None
    if output in (video, voice):
        raise ValueError('Choose an output path separate from the input files.')
    source = video_stream(video)
    os.chdir(REPO)
    torch.set_num_threads(4)
    onnxruntime.preload_dlls(directory=None)
    set_seed(1247)
    started = time.monotonic()
    config = OmegaConf.load(REPO / 'configs/unet/stage2.yaml')
    checkpoints = REPO / 'checkpoints'
    scheduler = DDIMScheduler.from_pretrained(REPO / 'configs', local_files_only=True)
    vae = AutoencoderKL.from_pretrained(checkpoints / 'sd-vae-ft-mse', torch_dtype=torch.float16,
                                        local_files_only=True)
    vae.config.scaling_factor = 0.18215
    vae.config.shift_factor = 0
    unet, _ = UNet3DConditionModel.from_pretrained(OmegaConf.to_container(config.model),
                                                  checkpoints / 'latentsync_unet.pt', device='cpu')
    lipsync_pipeline.read_video = functools.partial(read_video, change_fps=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir='/tmp') as folder, tempfile.TemporaryDirectory(dir=output.parent) as destination:
        intermediate = Path(folder)
        if source['r_frame_rate'] != f'{FPS}/1' or not source.get('nb_frames'):
            normalized = intermediate / 'source.mp4'
            run_ffmpeg('-i', video, '-vf', f'fps={FPS}', '-an', '-c:v', 'libx264', '-crf', '16', normalized)
            source = video_stream(normalized)
        else:
            normalized = video
        frames = int(source['nb_frames'])
        voice_pcm = intermediate / 'voice.wav'
        run_ffmpeg('-i', voice, '-map', '0:a:0', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', voice_pcm)
        audio_encoder = AudioForVideo(model_path=str(checkpoints / 'whisper/tiny.pt'), device='cuda',
                                      num_frames=config.data.num_frames, audio_feat_length=config.data.audio_feat_length,
                                      frames=frames)
        pipe = lipsync_pipeline.LipsyncPipeline(vae=vae, audio_encoder=audio_encoder, unet=unet.to(torch.float16),
                                                scheduler=scheduler).to('cuda')
        loaded = time.monotonic()
        print(f'{torch.cuda.get_device_name()}. Synchronizing {frames} source frames at {FPS} fps.', flush=True)
        pipe(video_path=str(normalized), audio_path=str(voice_pcm), video_out_path=str(intermediate / 'lip-sync.mp4'),
             num_frames=config.data.num_frames, video_fps=FPS, width=config.data.resolution,
             height=config.data.resolution, num_inference_steps=STEPS, guidance_scale=GUIDANCE,
             weight_dtype=torch.float16, mask_image_path=str(REPO / config.data.mask_image_path),
             temp_dir=str(intermediate / 'pipeline'))
        generated = intermediate / 'pipeline/video.mp4'
        encoded = Path(destination) / 'verified.mp4'
        audio_codec = json.loads(subprocess.check_output(
            ['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name',
             '-of', 'json', voice]))['streams'][0]['codec_name']
        copy_audio = audio_codec == 'aac'
        audio_options = ('-c:a', 'copy') if copy_audio else ('-c:a', 'aac', '-b:a', '192k')
        run_ffmpeg('-i', generated, '-i', voice, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
                   *audio_options, '-movflags', '+faststart', encoded)
        ready = video_stream(encoded)
        if any(ready[k] != source[k] for k in ('width', 'height', 'r_frame_rate', 'nb_frames')):
            raise RuntimeError('LatentSync changed the source video geometry or frame count.')
        if copy_audio and voice_hash(encoded) != voice_hash(voice):
            raise RuntimeError('The copied source audio did not match.')
        encoded.replace(output)
    report = dict(model='LatentSync 1.5', gpu=torch.cuda.get_device_name(), fps=FPS, frames=frames,
                  duration=round(frames / FPS, 3), steps=STEPS, guidance=GUIDANCE,
                  load_seconds=round(loaded - started, 2), model_and_export_seconds=round(time.monotonic() - loaded, 2),
                  torch_peak_gpu_mib=round(torch.cuda.max_memory_allocated() / 2**20), original_audio_copied=copy_audio)
    if report_path:
        report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
