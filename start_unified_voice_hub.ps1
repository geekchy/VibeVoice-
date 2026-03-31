param(
    [int]$Port = 7862,
    [switch]$Share
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $repoRoot "VibeVoice_official\.venv\Scripts\python.exe"
$script = Join-Path $repoRoot "voice_hub_unified.py"
$ffmpegBin = Join-Path $repoRoot "VibeVoice_official\tools\ffmpeg-8.1-essentials_build\bin"

if (-not (Test-Path $python)) {
    throw "Python not found: $python"
}

if (-not (Test-Path $script)) {
    throw "Script not found: $script"
}

if (Test-Path $ffmpegBin) {
    $env:Path = "$ffmpegBin;$env:Path"
    $env:IMAGEIO_FFMPEG_EXE = Join-Path $ffmpegBin "ffmpeg.exe"
    $env:FFMPEG_BINARY = Join-Path $ffmpegBin "ffmpeg.exe"
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_HUB_OFFLINE = "1"

$args = @($script, "--port", $Port)
if ($Share -or -not $PSBoundParameters.ContainsKey("Share")) {
    $args += "--share"
}

Set-Location $repoRoot
& $python @args
