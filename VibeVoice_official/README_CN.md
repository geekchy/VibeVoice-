# VibeVoice 本地中文使用说明

这份说明基于当前这台机器已经完成的本地部署环境编写，适合直接照着用。

## 1. 当前已经配好的内容

- 项目目录：`E:\develop\voice\VibeVoice_official`
- Python 虚拟环境：`E:\develop\voice\VibeVoice_official\.venv`
- 实时语音模型：`E:\develop\voice\VibeVoice_official\models\VibeVoice-Realtime-0.5B`
- 语音识别模型：`E:\develop\voice\VibeVoice_official\models\VibeVoice-ASR`
- 本地 FFmpeg：`E:\develop\voice\VibeVoice_official\tools\ffmpeg-8.1-essentials_build`

当前已经验证通过：

- CUDA 可用
- `Realtime TTS` 可在本机 GPU 上成功生成音频
- Web 页面可以启动并访问
- 本地模型目录可离线加载

## 2. 先激活环境

在 PowerShell 里执行：

```powershell
cd E:\develop\voice\VibeVoice_official
.\.venv\Scripts\Activate.ps1
```

## 3. 启动实时语音网页

如果你只是想打开本地网页界面，执行：

```powershell
$env:MODEL_PATH = "E:\develop\voice\VibeVoice_official\models\VibeVoice-Realtime-0.5B"
$env:MODEL_DEVICE = "cuda"
$env:HF_HUB_OFFLINE = "1"
python -m uvicorn app:app --app-dir demo/web --host 127.0.0.1 --port 8000
```

浏览器打开：

```text
http://127.0.0.1:8000
```

## 4. 直接用命令行生成语音

先准备一个文本文件，例如：

`E:\develop\voice\VibeVoice_official\demo\text_examples\1p_vibevoice.txt`

然后执行：

```powershell
python demo\realtime_model_inference_from_file.py `
  --model_path "E:\develop\voice\VibeVoice_official\models\VibeVoice-Realtime-0.5B" `
  --txt_path "demo\text_examples\1p_vibevoice.txt" `
  --speaker_name Carter `
  --output_dir "outputs" `
  --device cuda
```

生成后的 wav 文件会出现在 `outputs` 目录。

## 5. 本地 ASR 识别

识别本地音频文件：

```powershell
python demo\vibevoice_asr_inference_from_file.py `
  --model_path "E:\develop\voice\VibeVoice_official\models\VibeVoice-ASR" `
  --audio_files "你的音频路径.wav" `
  --device cuda `
  --attn_implementation sdpa
```

如果你想开 ASR 的网页：

```powershell
python demo\vibevoice_asr_gradio_demo.py --model_path "E:\develop\voice\VibeVoice_official\models\VibeVoice-ASR" --attn_implementation sdpa
```

## 6. 常用音色

目前本地已经有这些内置音色预设，最常用的是英文：

- `Carter`
- `Emma`
- `Frank`
- `Grace`
- `Mike`

这些音色来自：

`E:\develop\voice\VibeVoice_official\demo\voices\streaming_model`

## 7. 个人声音克隆该用哪个

结论先说：

**当前这个官方公开仓库，不适合做“个人声音克隆”。**

原因有两个：

1. 截至 **2026-03-30**，官方仓库公开可用的是：
   - `VibeVoice-ASR`
   - `VibeVoice-Realtime-0.5B`

2. 其中 `VibeVoice-Realtime-0.5B` 的官方文档明确写的是“嵌入式 voice prompt / 内置说话人”，不是面向用户自由上传几秒声音做个人克隆的路线。

也就是说：

- 如果你只是想“选一个现成声音来读文本”，用 `VibeVoice-Realtime-0.5B`
- 如果你是想“克隆你自己的声音”，**当前这个仓库里没有现成官方方案**

## 8. 如果网页已经在后台运行

默认访问地址：

```text
http://127.0.0.1:8000
```

日志位置：

- `E:\develop\voice\VibeVoice_official\logs\realtime-web.out.log`
- `E:\develop\voice\VibeVoice_official\logs\realtime-web.err.log`

## 9. 停掉服务

如果你知道进程号：

```powershell
Stop-Process -Id 进程号
```

如果你是我这次帮你启动的那一个，之前启动时的 PID 是 `6200`。

