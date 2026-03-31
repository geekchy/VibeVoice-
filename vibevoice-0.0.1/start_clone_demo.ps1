param(
    [int]$Port = 7861,
    [string]$Device = "cuda",
    [string]$ModelPath = "",
    [switch]$Share
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$sharedPython = Join-Path $repoRoot "..\\VibeVoice_official\\.venv\\Scripts\\python.exe"
$ffmpegBin = Join-Path $repoRoot "..\\VibeVoice_official\\tools\\ffmpeg-8.1-essentials_build\\bin"

if ([string]::IsNullOrWhiteSpace($ModelPath)) {
    $ModelPath = Join-Path $repoRoot "models\\VibeVoice-1.5B"
}

if (-not (Test-Path $sharedPython)) {
    throw "Python not found: $sharedPython"
}

if (-not (Test-Path $ModelPath)) {
    throw "Model path not found: $ModelPath"
}

New-Item -ItemType Directory -Force -Path (Join-Path $repoRoot "demo\\voices") | Out-Null

if (Test-Path $ffmpegBin) {
    $env:Path = "$ffmpegBin;$env:Path"
    $env:IMAGEIO_FFMPEG_EXE = Join-Path $ffmpegBin "ffmpeg.exe"
    $env:FFMPEG_BINARY = Join-Path $ffmpegBin "ffmpeg.exe"
}

Set-Location $repoRoot
$args = @(
    "demo\\clone_gradio_demo.py",
    "--model_path", $ModelPath,
    "--device", $Device,
    "--port", $Port
)

if ($Share) {
    $args += "--share"
} elseif (-not $PSBoundParameters.ContainsKey("Share")) {
    # In this desktop environment, Gradio often requires share mode to keep the app reachable.
    $args += "--share"
}

& $sharedPython @args
