import os

from huggingface_hub import snapshot_download
from pathlib import Path
root = Path('/models')
fp8 = os.getenv('AVATAR_QUANT', '') == 'fp8'
wan_files = ['LICENSE*', 'config.json', 'Wan2.1_VAE.pth',
             'models_clip_open-clip-xlm-roberta-large-vit-huge-14.pth',
             'google/*', 'xlm-roberta-large/*'] if fp8 else None
avatar_files = ['quant_models/infinitetalk_single_fp8.*', 'quant_models/t5_fp8.safetensors',
                'quant_models/t5_map_fp8.json'] if fp8 else ['single/*']
for repo, name, revision, patterns in [
    ('Wan-AI/Wan2.1-I2V-14B-480P','Wan2.1-I2V-14B-480P','6b73f84e66371cdfe870c72acd6826e1d61cf279', wan_files),
    ('TencentGameMate/chinese-wav2vec2-base', 'chinese-wav2vec2-base', '5f7a6cfdfc5440ec78748f79a9dd66f077c2b463',
     ['config.json', 'preprocessor_config.json', 'model.safetensors', 'README.md']),
    ('MeiGen-AI/InfiniteTalk','InfiniteTalk','d59847ebdacf19245bfca3fb23311c0cada8378a',avatar_files + ['LICENSE*','README.md']),
]:
    snapshot_download(repo, revision=revision, local_dir=root / name, allow_patterns=patterns)
