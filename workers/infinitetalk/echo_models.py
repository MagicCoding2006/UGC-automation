"""Download only the pinned components used by the EchoMimicV3 Flash CLI."""

from pathlib import Path

from huggingface_hub import snapshot_download

MODELS = (
    (
        'BadToBest/EchoMimicV3',
        '311e176905a8c4c24b240b530488fe636ce4d249',
        'echo',
        ['echomimicv3-flash-pro/*'],
    ),
    (
        'alibaba-pai/Wan2.1-Fun-V1.1-1.3B-InP',
        'fc913c34361f4ec879e2f9c78b4f11ae50a937d1',
        'wan',
        ['*.json', '*.pth', '*.safetensors', 'google/*', 'xlm-roberta-large/*', 'LICENSE*'],
    ),
    (
        'TencentGameMate/chinese-wav2vec2-base',
        '5f7a6cfdfc5440ec78748f79a9dd66f077c2b463',
        'wav2vec',
        ['config.json', 'preprocessor_config.json', 'model.safetensors'],
    ),
)

for repo, revision, subdir, files in MODELS:
    target = Path('/models') / subdir
    ready = target / ('.ready-' + revision)
    if not ready.is_file():
        print('Downloading', repo, flush=True)
        snapshot_download(repo, revision=revision, local_dir=target,
                          allow_patterns=files, max_workers=3)
        ready.touch()
