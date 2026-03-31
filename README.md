# VibeVoice 本地使用说明

这份说明是基于当前这台机器已经修好的环境写的，按这里用就行。

## 当前推荐入口

现在推荐直接使用统一网页：

- 地址：`http://127.0.0.1:7862`
- 脚本：[voice_hub_unified.py](voice_hub_unified.py)
- 启动脚本：[start_unified_voice_hub.ps1](start_unified_voice_hub.ps1)
- 后台启动器：[launch_unified_voice_hub_background.cmd](launch_unified_voice_hub_background.cmd)

统一网页里有 3 个分页面：

- `声音克隆`
- `官方文字转语音`
- `语音识别`

如果网页看起来还是旧版本，先按一次 `Ctrl + F5` 强制刷新。

## 启动方式

在 PowerShell 里执行：

```powershell
cd E:\develop\voice
.\start_unified_voice_hub.ps1
```

如果想后台启动：

```powershell
cd E:\develop\voice
.\launch_unified_voice_hub_background.cmd
```

## 三个功能怎么用

### 1. 声音克隆

这是当前最适合中文仿声的入口。

建议这样用：

- 上传 `5` 到 `15` 秒的单人参考音频
- 音频尽量干净，不要背景音乐
- 先用短文本测试，确认正常再加长
- 中文可以直接用，标点尽量简单一些

如果你要用你自己的中文参考音频，比如 `南湖大道.m4a`，优先走这个分页面。

### 2. 官方文字转语音

这是官方 `VibeVoice-Realtime-0.5B` 的入口，偏实时朗读，不是主打个人声音克隆。

适合：

- 用内置官方音色快速朗读文本
- 试官方实时 TTS 模型

不适合：

- 指望它像旧版那样自由上传参考音频做中文个人仿声

### 3. 语音识别

这是官方 `VibeVoice-ASR` 的入口。

适合：

- 上传音频转文字
- 看分段、说话人和时间信息
- 带一点热词/上下文辅助识别

## 为什么之前会出错

这次出错不是一个点，是几层问题叠在一起：

### 1. 官方仓库和旧版仓库不是一套东西

当前官方仓库主打的是：

- `VibeVoice-Realtime-0.5B`
- `VibeVoice-ASR`

而你最开始想要的是旧版那条“参考音频驱动的声音克隆 / 多说话人 TTS”路线，所以后来才专门把旧版也装回来了。

### 2. 旧版模型分片有一块本地文件损坏

之前出现“生成了但是几乎没声音”的根因之一，是旧版模型的一块分片文件有问题，后来已经重新下载并替换。

### 3. 系统里的 ffmpeg 一开始是坏的

最早 `m4a` 上传失败、弹“16 位应用程序”报错，不是你的音频坏，而是系统那份 `ffmpeg.exe` 不是可用的 Windows 可执行文件。后来已经切到仓库里自带的可用版本。

### 4. Gradio 5.1.0 的兼容问题

这台机器上的 `Gradio 5.1.0` 有两个坑：

- API 信息解析会报错，之前出现过 `No API found`
- 默认队列链路容易卡住，看起来像“一直在跑”

单独的旧版克隆页之前已经把这个坑绕开了。后来合并成统一网页时，我把按钮事件默认队列又带回来了，所以你看到“南湖大道.m4a 一直跑没有结果”。现在统一页也已经改成和旧版克隆页一样，按钮事件显式 `queue=False`，不再走那条容易卡住的链路。

### 5. 上传文件路径要先做本地落盘

统一页里上传的参考音频和识别音频，现在都会先复制到稳定的本地临时路径，再交给模型处理。这样可以减少长任务里临时文件失效、路径编码不稳之类的问题。

## 官方文字转语音有没有中文预置音色

结论：**当前这套官方预置音色里，没有中文预置音色。**

本地目录 `VibeVoice_official/demo/voices/streaming_model` 里现在有这些语言方向的预置音色：

- 英语：`en-*`
- 德语：`de-*`
- 法语：`fr-*`
- 意大利语：`it-*`
- 日语：`jp-*`
- 韩语：`kr-*`
- 荷兰语：`nl-*`
- 波兰语：`pl-*`
- 葡萄牙语：`pt-*`
- 西班牙语：`sp-*`
- 印地语：`in-Samuel_man`

没有看到 `zh-*` 或中文预置音色文件。

官方文档 [vibevoice-realtime-0.5b.md](VibeVoice_official/docs/vibevoice-realtime-0.5b.md) 也说明了：

- 这个实时模型主要还是面向英语
- 其它语言只是实验性质
- 官方会提供一批内置 speaker，但不是开放式中文个人克隆路线

所以如果你要：

- `中文朗读 + 快速试音色`：可以试官方文字转语音
- `中文更像你给的参考声音`：优先用 `声音克隆`

## 模型和缓存位置

当前关键模型目录：

- 旧版克隆模型：`vibevoice-0.0.1/models/VibeVoice-1.5B`
- 官方实时 TTS：`VibeVoice_official/models/VibeVoice-Realtime-0.5B`
- 官方 ASR：`VibeVoice_official/models/VibeVoice-ASR`

Hugging Face 缓存已经迁移：

- 实际位置：`E:\cache\huggingface`
- 原路径：`C:\Users\Administrator\.cache\huggingface`

原路径现在是一个 `Junction`，所以程序继续访问旧路径也没问题。

## 备用入口

如果只想单独打开旧版中文声音克隆页：

```powershell
cd E:\develop\voice\vibevoice-0.0.1
.\start_clone_demo.ps1
```

地址：

- `http://127.0.0.1:7861`

这个入口主要用于排查“是不是统一页的问题”，平时还是优先用 `7862` 的统一页。

## GitHub 上传版说明

为了让这个项目适合上传到 GitHub，当前仓库根目录已经额外排除了这些本地内容：

- 模型权重和 Hugging Face 缓存
- `VibeVoice_official/.venv` 这类本地虚拟环境
- `unified_voice_hub_runtime`、`logs`、`outputs` 里的运行产物
- 本地测试音频和大体积压缩包

也就是说，GitHub 上更适合放：

- 统一网页入口和启动脚本
- 旧版克隆、官方 TTS、官方 ASR 的代码改动
- 当前这份使用说明

而真正运行时需要的模型、缓存和生成结果，建议在本地或单独的对象存储里管理，不要直接提交进 GitHub 仓库。
