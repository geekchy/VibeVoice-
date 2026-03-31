# VibeVoice 旧版中文安装说明

这套目录是旧版 `VibeVoice-TTS 0.0.1`，和现在官方仓库里的 `Realtime TTS` 不一样。

它的特点：

- 支持长文本、多说话人 TTS
- 支持中文
- 支持参考音频驱动的音色模仿/声音克隆风格
- 本机模型已下载到 `models/VibeVoice-1.5B`

## 启动

在 PowerShell 里执行：

```powershell
cd E:\develop\voice\vibevoice-0.0.1
.\start_clone_demo.ps1
```

默认打开地址：

```text
http://127.0.0.1:7861
```

如果你看到类似 “localhost is not accessible” 的报错，可以这样启动：

```powershell
.\start_clone_demo.ps1 -Share
```

## 怎么用

- 每个说话人都可以二选一：
  - 选一个预置音色
  - 上传你自己的参考音频
- 如果同时选了预置音色又上传了参考音频，会优先使用你上传的音频
- 参考音频建议 5 到 15 秒，尽量干净、单人、无背景音乐
- 中文可用，但稳定性通常比英文弱一点
- 中文文本建议尽量用英文逗号和句号

## 自己放参考音频

你也可以把音频文件直接放到：

```text
E:\develop\voice\vibevoice-0.0.1\demo\voices
```

这样网页里会把它们显示成预置音色下拉选项。

## 模型路径

当前已经就绪的模型目录：

```text
E:\develop\voice\vibevoice-0.0.1\models\VibeVoice-1.5B
```

## 说明

- 启动脚本默认复用 `E:\develop\voice\VibeVoice_official\.venv` 里的 Python 环境
- 这样不会破坏你现在官方版的网页环境
- 如果显卡不够，也可以改成 CPU 跑，但会慢很多
