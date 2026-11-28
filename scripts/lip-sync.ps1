param(
    [Parameter(Mandatory)][string]$Video,
    [string]$Audio,
    [Parameter(Mandatory)][string]$Output
)

$ErrorActionPreference = 'Stop'
$inputVideo = Get-Item -LiteralPath $Video
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
if (Test-Path -LiteralPath $target) { throw 'Choose a new output file.' }
if ([IO.Path]::GetExtension($target) -ne '.mp4') { throw 'The output path must end in .mp4.' }
$destination = (Resolve-Path -LiteralPath (Split-Path -Parent $target)).Path
$image = 'reelforge/lipsync:local'
if (-not (docker image ls --quiet $image)) {
    $root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
    docker compose -f (Join-Path $root 'compose.yaml') -f (Join-Path $root 'workers/lipsync/compose.yaml') build worker
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$mounts = @(
    '--mount', "type=bind,source=$($inputVideo.DirectoryName),target=/input,readonly",
    '--mount', "type=bind,source=$destination,target=/output",
    '--mount', 'type=volume,source=reelforge_ghk_lipsync,target=/cache'
)
$argsForRender = @('python', '/opt/lipsync/render.py', '--video', "/input/$($inputVideo.Name)",
    '--output', "/output/$([IO.Path]::GetFileName($target))")
if ($Audio) {
    $inputAudio = Get-Item -LiteralPath $Audio
    $mounts += @('--mount', "type=bind,source=$($inputAudio.DirectoryName),target=/voice,readonly")
    $argsForRender += @('--audio', "/voice/$($inputAudio.Name)")
}
docker run --rm --pull never --gpus 'device=0' @mounts $image @argsForRender
exit $LASTEXITCODE
