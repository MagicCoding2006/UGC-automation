import os
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download

root = Path('/opt/ComfyUI/models')
model = os.getenv('COMFY_MODEL', 'wan')
if model == 'wan':
    repo = 'Comfy-Org/Wan_2.2_ComfyUI_Repackaged'
    revision = '5df3a4a3ed0628002308022198249dbbbd045d09'
    files = {
        'diffusion_models/wan2.2_ti2v_5B_fp16.safetensors': 'split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors',
        'text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors': 'split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors',
        'vae/wan2.2_vae.safetensors': 'split_files/vae/wan2.2_vae.safetensors',
    }
elif model == 'sdxl':
    repo = 'stabilityai/stable-diffusion-xl-base-1.0'
    revision = '462165984030d82259a11f4367a4eed129e94a7b'
    files = {'checkpoints/sd_xl_base_1.0.safetensors': 'sd_xl_base_1.0.safetensors'}
else:
    raise ValueError('Unknown ComfyUI model: ' + model)

for local_name, remote_name in files.items():
    destination = root / local_name
    if destination.exists():
        continue
    source = hf_hub_download(repo, remote_name, revision=revision)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix('.part')
    shutil.copyfile(source, partial)
    partial.replace(destination)
    print('Ready:', local_name, flush=True)
