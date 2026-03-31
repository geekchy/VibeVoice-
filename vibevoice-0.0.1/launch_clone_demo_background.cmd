@echo off
setlocal

cd /d E:\develop\voice\vibevoice-0.0.1

set "FFMPEG_BIN=E:\develop\voice\VibeVoice_official\tools\ffmpeg-8.1-essentials_build\bin"
if exist "%FFMPEG_BIN%\ffmpeg.exe" (
    set "PATH=%FFMPEG_BIN%;%PATH%"
    set "IMAGEIO_FFMPEG_EXE=%FFMPEG_BIN%\ffmpeg.exe"
    set "FFMPEG_BINARY=%FFMPEG_BIN%\ffmpeg.exe"
)

if not exist logs mkdir logs

start "" /b cmd /c ""E:\develop\voice\VibeVoice_official\.venv\Scripts\python.exe" demo\clone_gradio_demo.py --model_path E:\develop\voice\vibevoice-0.0.1\models\VibeVoice-1.5B --device cuda --port 7861 --share 1>>logs\clone_demo_stdout.log 2>>logs\clone_demo_stderr.log"
