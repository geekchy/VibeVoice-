@echo off
setlocal

set "REPO_ROOT=%~dp0"
if "%REPO_ROOT:~-1%"=="\" set "REPO_ROOT=%REPO_ROOT:~0,-1%"
cd /d "%REPO_ROOT%"

set "PYTHON=%REPO_ROOT%\VibeVoice_official\.venv\Scripts\python.exe"
set "SCRIPT=%REPO_ROOT%\voice_hub_unified.py"
set "LOG_DIR=%REPO_ROOT%\logs"
set "STDOUT_LOG=%LOG_DIR%\unified_voice_hub_stdout_v2.log"
set "STDERR_LOG=%LOG_DIR%\unified_voice_hub_stderr_v2.log"
set "FFMPEG_BIN=%REPO_ROOT%\VibeVoice_official\tools\ffmpeg-8.1-essentials_build\bin"
if exist "%FFMPEG_BIN%\ffmpeg.exe" (
    set "PATH=%FFMPEG_BIN%;%PATH%"
    set "IMAGEIO_FFMPEG_EXE=%FFMPEG_BIN%\ffmpeg.exe"
    set "FFMPEG_BINARY=%FFMPEG_BIN%\ffmpeg.exe"
)

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "HF_HUB_OFFLINE=1"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

start "" /b cmd /c "\"%PYTHON%\" \"%SCRIPT%\" --port 7862 --share 1>>\"%STDOUT_LOG%\" 2>>\"%STDERR_LOG%\""
