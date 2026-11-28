param(
    [Parameter(Mandatory)]
    [string]$Manifest,
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$batchFile = Get-Item -LiteralPath $Manifest
if ($batchFile.PSIsContainer) { throw 'Supply a batch JSON file.' }
$voiceDirectory = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../workers/voice')).Path
$image = 'reelforge/voxcpm-voice:local'

if (-not (docker image ls --quiet $image)) {
    if ($Offline) { throw 'Build the voice image and populate its model cache before using -Offline.' }
    docker build --pull=false -t $image -f (Join-Path $voiceDirectory 'VoxCPM.Dockerfile') $voiceDirectory
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$options = @(
    'run', '--rm', '--pull', 'never', '--gpus', 'device=0',
    '--mount', "type=bind,source=$($batchFile.DirectoryName),target=/work",
    '--mount', "type=bind,source=$voiceDirectory,target=/batch,readonly",
    '--mount', 'type=volume,source=reelforge_voxcpm2_cache,target=/models'
)
$arguments = @("/work/$($batchFile.Name)")
if ($Offline) {
    $options += @('--network', 'none')
    $arguments += '--offline'
}
docker @options $image @arguments
exit $LASTEXITCODE
