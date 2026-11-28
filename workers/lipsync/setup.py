"""Install the local LatentSync runner and download its published checkpoints."""

import argparse
import subprocess
import sys
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

WORK = Path('/cache/ghk-lipsync')
REPO = WORK / 'LatentSync'
REVISION = 'a229c3948406bc2cf6eaf4873e662e70c6a04746'
DEPENDENCIES = (
    'numpy==1.26.4', 'decord==0.6.0', 'omegaconf==2.3.0', 'kornia==0.8.0',
    'imageio==2.37.0', 'imageio-ffmpeg==0.6.0', 'python_speech_features==0.6',
    'diffusers==0.32.2', 'onnxruntime-gpu==1.21.0', 'Cython==3.0.12', 'ffmpeg-python==0.2.0',
    'accelerate==1.16.0', 'huggingface-hub[hf-xet]==0.34.4', 'soundfile==0.13.1',
    'matplotlib==3.10.3', 'einops==0.8.1', 'setuptools<81',
)


def install():
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', *DEPENDENCIES], check=True)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--no-build-isolation',
                    'insightface==0.7.3', 'numpy==1.26.4', 'opencv-python-headless==4.11.0.86'], check=True)


def prepare_weights():
    checkpoints = REPO / 'checkpoints'
    names = {'det_10g.onnx', '2d106det.onnx'}
    face = checkpoints / 'auxiliary/models/buffalo_l'
    required = [REPO / 'scripts/inference.py', checkpoints / 'latentsync_unet.pt', checkpoints / 'whisper/tiny.pt',
                checkpoints / 'sd-vae-ft-mse/config.json', checkpoints / 'sd-vae-ft-mse/diffusion_pytorch_model.safetensors',
                *(face / name for name in names)]
    if all(path.is_file() and path.stat().st_size for path in required):
        return
    from huggingface_hub import snapshot_download

    WORK.mkdir(exist_ok=True)
    if not (REPO / 'scripts/inference.py').is_file():
        subprocess.run(['git', 'init', '-q', str(REPO)], check=True)
        subprocess.run(['git', 'fetch', '-q', '--depth=1', 'https://github.com/bytedance/LatentSync.git', REVISION],
                       check=True, cwd=REPO)
        subprocess.run(['git', 'checkout', '-q', '--detach', 'FETCH_HEAD'], check=True, cwd=REPO)
    print('Downloading the LatentSync 1.5, Whisper, VAE and face detector weights', flush=True)
    snapshot_download('ByteDance/LatentSync-1.5', revision='32a20d29aead0498e3e885e90dbbe8027da1b61b', token=False,
                      local_dir=checkpoints, allow_patterns=['latentsync_unet.pt', 'whisper/tiny.pt'])
    snapshot_download('stabilityai/sd-vae-ft-mse', revision='31f26fdeee1355a5c34592e401dd41e45d25a493', token=False,
                      local_dir=checkpoints / 'sd-vae-ft-mse', allow_patterns=['config.json', '*.safetensors'])
    face.mkdir(parents=True, exist_ok=True)
    if not all((face / f).is_file() for f in names):
        with TemporaryDirectory(dir=WORK) as folder:
            download = Path(folder) / 'buffalo_l.zip'
            urllib.request.urlretrieve(
                'https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip', download)
            with ZipFile(download) as archive:
                for entry in archive.namelist():
                    name = Path(entry).name
                    if name in names:
                        temporary = Path(folder) / name
                        temporary.write_bytes(archive.read(entry))
                        temporary.replace(face / name)
    if not all(path.is_file() and path.stat().st_size for path in required):
        raise RuntimeError('The LatentSync checkpoint cache is incomplete.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--install', action='store_true')
    if parser.parse_args().install:
        install()
    else:
        prepare_weights()
