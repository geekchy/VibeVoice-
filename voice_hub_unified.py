import argparse
import html
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import gradio as gr
from gradio_client import utils as gradio_client_utils

ROOT = Path(__file__).resolve().parent
OLD_REPO = ROOT / "vibevoice-0.0.1"
OFFICIAL_REPO = ROOT / "VibeVoice_official"
SHARED_PYTHON = OFFICIAL_REPO / ".venv" / "Scripts" / "python.exe"
FFMPEG_BIN = OFFICIAL_REPO / "tools" / "ffmpeg-8.1-essentials_build" / "bin"

CLONE_WORKER = OLD_REPO / "demo" / "unified_clone_worker.py"
OFFICIAL_TTS_WORKER = OFFICIAL_REPO / "demo" / "unified_realtime_tts_worker.py"
OFFICIAL_ASR_WORKER = OFFICIAL_REPO / "demo" / "unified_asr_worker.py"

CLONE_MODEL_PATH = OLD_REPO / "models" / "VibeVoice-1.5B"
OFFICIAL_TTS_MODEL_PATH = OFFICIAL_REPO / "models" / "VibeVoice-Realtime-0.5B"
OFFICIAL_ASR_MODEL_PATH = OFFICIAL_REPO / "models" / "VibeVoice-ASR"

RUNTIME_DIR = ROOT / "unified_voice_hub_runtime"
REQUEST_DIR = RUNTIME_DIR / "requests"
RESPONSE_DIR = RUNTIME_DIR / "responses"
OUTPUT_DIR = RUNTIME_DIR / "outputs"
UPLOAD_DIR = RUNTIME_DIR / "uploads"

SMOKE_TEST_SCRIPT = (
    "Speaker 0: 你好，这是统一页面的声音克隆测试。\n"
    "Speaker 0: 如果你能听到这段话，说明这个分页面已经接通了。"
)
OFFICIAL_TTS_EXAMPLE = (
    "你好，这里是 VibeVoice 官方文字转语音页面。"
    "现在你看到的是把多个功能合并后的统一入口。"
)

_ORIGINAL_JSON_SCHEMA_TO_PYTHON_TYPE = gradio_client_utils.json_schema_to_python_type
_ORIGINAL_INTERNAL_JSON_SCHEMA_TO_PYTHON_TYPE = getattr(
    gradio_client_utils,
    "_json_schema_to_python_type",
    None,
)


def _safe_json_schema_to_python_type(schema, defs=None):
    if isinstance(schema, bool) or schema == {}:
        return "Any"

    if defs is None and isinstance(schema, dict):
        defs = schema.get("$defs")

    type_ = gradio_client_utils.get_type(schema)
    if type_ == {}:
        return "Any"
    if type_ == "$ref":
        return _safe_json_schema_to_python_type(defs[schema["$ref"].split("/")[-1]], defs)
    if type_ == "null":
        return "None"
    if type_ == "const":
        return f"Literal[{schema['const']}]"
    if type_ == "enum":
        return "Literal[" + ", ".join("'" + str(v) + "'" for v in schema["enum"]) + "]"
    if type_ == "integer":
        return "int"
    if type_ == "string":
        return "str"
    if type_ == "boolean":
        return "bool"
    if type_ == "number":
        return "float"
    if type_ == "array":
        items = schema.get("items", [])
        if isinstance(items, bool):
            return "List[Any]"
        return f"List[{_safe_json_schema_to_python_type(items, defs)}]"
    if type_ == "object":
        props = schema.get("properties", {})
        items = [
            f"{name}: {_safe_json_schema_to_python_type(value, defs)}"
            for name, value in props.items()
            if name != "$defs"
        ]
        if "additionalProperties" in schema:
            additional = schema["additionalProperties"]
            if isinstance(additional, bool):
                items.append("str, Any")
            else:
                items.append(f"str, {_safe_json_schema_to_python_type(additional, defs)}")
        return f"Dict({', '.join(items)})"
    if type_ in ("oneOf", "anyOf"):
        return " | ".join(_safe_json_schema_to_python_type(item, defs) for item in schema[type_])
    if type_ == "allOf":
        return f"All[{', '.join(_safe_json_schema_to_python_type(item, defs) for item in schema[type_])}]"
    raise gradio_client_utils.APIInfoParseError(f"Cannot parse schema {schema}")


def _safe_json_schema_to_python_type_entry(schema):
    try:
        return _ORIGINAL_JSON_SCHEMA_TO_PYTHON_TYPE(schema)
    except TypeError:
        parsed = _safe_json_schema_to_python_type(
            schema,
            schema.get("$defs") if isinstance(schema, dict) else None,
        )
        return parsed.replace(gradio_client_utils.CURRENT_FILE_DATA_FORMAT, "filepath")


gradio_client_utils.json_schema_to_python_type = _safe_json_schema_to_python_type_entry
if _ORIGINAL_INTERNAL_JSON_SCHEMA_TO_PYTHON_TYPE is not None:
    gradio_client_utils._json_schema_to_python_type = _safe_json_schema_to_python_type


def ensure_runtime_dirs() -> None:
    REQUEST_DIR.mkdir(parents=True, exist_ok=True)
    RESPONSE_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def stage_uploaded_audio(audio_path: str | None, prefix: str) -> str | None:
    if not audio_path:
        return None

    source = Path(audio_path)
    if not source.exists():
        return audio_path

    suffix = source.suffix or ".wav"
    staged = UPLOAD_DIR / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}{suffix}"
    shutil.copy2(source, staged)
    return str(staged)


def list_clone_voice_choices():
    voices_dir = OLD_REPO / "demo" / "voices"
    choices = []
    if not voices_dir.exists():
        return choices

    valid_suffixes = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"}
    for path in sorted(voices_dir.glob("*")):
        if path.is_file() and path.suffix.lower() in valid_suffixes:
            choices.append((path.stem, path.stem))
    return choices


def humanize_official_voice_key(key: str) -> str:
    language_map = {
        "de": "德语",
        "en": "英语",
        "es": "西班牙语",
        "fr": "法语",
        "in": "印地语",
        "it": "意大利语",
        "jp": "日语",
        "kr": "韩语",
        "nl": "荷兰语",
        "pl": "波兰语",
        "pt": "葡萄牙语",
        "sp": "西班牙语",
    }
    style_map = {
        "man": "男声",
        "woman": "女声",
    }

    if "-" not in key:
        return key

    language_code, rest = key.split("-", 1)
    if "_" in rest:
        name, style_code = rest.split("_", 1)
    else:
        name, style_code = rest, ""

    language_label = language_map.get(language_code, language_code)
    style_label = style_map.get(style_code, style_code)
    if style_label:
        return f"{name} ({language_label} {style_label})"
    return f"{name} ({language_label})"


def list_official_tts_voice_choices():
    voices_dir = OFFICIAL_REPO / "demo" / "voices" / "streaming_model"
    choices = []
    if not voices_dir.exists():
        return choices

    for path in sorted(voices_dir.glob("*.pt")):
        choices.append((humanize_official_voice_key(path.stem), path.stem))
    return choices


def worker_env() -> dict:
    env = os.environ.copy()
    if FFMPEG_BIN.exists():
        env["PATH"] = f"{FFMPEG_BIN}{os.pathsep}{env.get('PATH', '')}"
        env["IMAGEIO_FFMPEG_EXE"] = str(FFMPEG_BIN / "ffmpeg.exe")
        env["FFMPEG_BINARY"] = str(FFMPEG_BIN / "ffmpeg.exe")

    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("HF_HUB_OFFLINE", "1")
    return env


def run_worker(worker_path: Path, payload: dict, cwd: Path, timeout_s: int = 3600) -> dict:
    ensure_runtime_dirs()

    if not SHARED_PYTHON.exists():
        raise gr.Error(f"未找到 Python 环境: {SHARED_PYTHON}")
    if not worker_path.exists():
        raise gr.Error(f"未找到 worker 脚本: {worker_path}")

    request_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 1_000_000_000:09d}"
    request_path = REQUEST_DIR / f"{request_id}.json"
    response_path = RESPONSE_DIR / f"{request_id}.json"
    request_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    completed = subprocess.run(
        [str(SHARED_PYTHON), str(worker_path), "--request", str(request_path), "--response", str(response_path)],
        cwd=str(cwd),
        env=worker_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
    )

    response = {}
    if response_path.exists():
        response = json.loads(response_path.read_text(encoding="utf-8-sig"))

    if completed.returncode != 0 or not response.get("ok"):
        stdout_tail = (completed.stdout or "").strip()[-4000:]
        stderr_tail = (completed.stderr or "").strip()[-4000:]
        error_message = response.get("error") or "worker 执行失败"
        parts = [f"错误: {error_message}"]
        if stdout_tail:
            parts.append(f"stdout:\n{stdout_tail}")
        if stderr_tail:
            parts.append(f"stderr:\n{stderr_tail}")
        raise gr.Error("\n".join(parts))

    return response


def render_segments_html(segments) -> str:
    if not segments:
        return (
            "<div style='padding:14px;border:1px solid #e5e7eb;border-radius:14px;background:#ffffff;'>"
            "这次没有解析出结构化分段。上面的识别结果里如果已经有完整文本，也可以直接使用。"
            "</div>"
        )

    blocks = []
    for index, segment in enumerate(segments, start=1):
        start = html.escape(str(segment.get("start_time", "N/A")))
        end = html.escape(str(segment.get("end_time", "N/A")))
        speaker = html.escape(str(segment.get("speaker_id", "N/A")))
        text = html.escape(str(segment.get("text", "")))
        blocks.append(
            f"""
            <div style="border:1px solid #e5e7eb;border-radius:14px;padding:12px 14px;margin-bottom:10px;background:#ffffff;">
              <div style="font-weight:600;color:#111827;">分段 {index} | Speaker {speaker}</div>
              <div style="font-size:12px;color:#6b7280;margin:4px 0 8px 0;">{start} - {end}</div>
              <div style="white-space:pre-wrap;line-height:1.6;color:#111827;">{text}</div>
            </div>
            """
        )
    return "".join(blocks)


def update_speaker_visibility(num_speakers_value):
    speaker_count = int(num_speakers_value)
    return [gr.update(visible=(index < speaker_count)) for index in range(4)]


def run_clone_generation(
    num_speakers,
    script,
    speaker_1,
    speaker_2,
    speaker_3,
    speaker_4,
    speaker_1_audio,
    speaker_2_audio,
    speaker_3_audio,
    speaker_4_audio,
    cfg_scale,
):
    staged_uploaded_audio = [
        stage_uploaded_audio(speaker_1_audio, "clone_speaker_1"),
        stage_uploaded_audio(speaker_2_audio, "clone_speaker_2"),
        stage_uploaded_audio(speaker_3_audio, "clone_speaker_3"),
        stage_uploaded_audio(speaker_4_audio, "clone_speaker_4"),
    ]

    payload = {
        "model_path": str(CLONE_MODEL_PATH),
        "device": "cuda",
        "inference_steps": 6,
        "num_speakers": int(num_speakers),
        "script": script,
        "speaker_names": [speaker_1, speaker_2, speaker_3, speaker_4],
        "uploaded_audio_paths": staged_uploaded_audio,
        "cfg_scale": float(cfg_scale),
        "output_dir": str(OUTPUT_DIR / "clone"),
    }
    response = run_worker(CLONE_WORKER, payload, OLD_REPO)
    return response["output_path"], response["log"]


def run_official_tts_generation(text, voice_key, cfg_scale, inference_steps):
    payload = {
        "model_path": str(OFFICIAL_TTS_MODEL_PATH),
        "device": "cuda",
        "text": text,
        "voice_key": voice_key,
        "cfg_scale": float(cfg_scale),
        "inference_steps": int(inference_steps),
        "output_dir": str(OUTPUT_DIR / "tts"),
    }
    response = run_worker(OFFICIAL_TTS_WORKER, payload, OFFICIAL_REPO)
    return response["output_path"], response["log"]


def run_asr_generation(audio_path, context_info, max_new_tokens):
    if not audio_path:
        raise gr.Error("请先上传要识别的音频文件。")

    staged_audio_path = stage_uploaded_audio(audio_path, "asr_input")

    payload = {
        "model_path": str(OFFICIAL_ASR_MODEL_PATH),
        "device": "cuda",
        "audio_path": staged_audio_path,
        "context_info": context_info,
        "max_new_tokens": int(max_new_tokens),
        "attn_implementation": "sdpa",
    }
    response = run_worker(OFFICIAL_ASR_WORKER, payload, OFFICIAL_REPO)
    return response["pretty_text"], render_segments_html(response.get("segments") or []), response["log"]


def create_interface():
    clone_voice_choices = list_clone_voice_choices()
    official_tts_voice_choices = list_official_tts_voice_choices()
    default_clone_voice = clone_voice_choices[0][1] if clone_voice_choices else None
    default_official_voice = official_tts_voice_choices[0][1] if official_tts_voice_choices else None

    with gr.Blocks(title="VibeVoice 中文工作台") as demo:
        gr.Markdown(
            """
            # VibeVoice 中文工作台
            这里把三个入口合并到一个网页里：

            - 声音克隆
            - 官方文字转语音
            - 官方语音识别

            说明：三个功能会分别调用独立 worker 进程，所以第一次点击某个分页面时会先加载对应模型。
            这样做的好处是稳定，不会因为旧版和官方版包名冲突而互相影响。
            """
        )

        with gr.Tabs():
            with gr.Tab("声音克隆"):
                with gr.Row():
                    with gr.Column(scale=1):
                        clone_num_speakers = gr.Slider(
                            minimum=1,
                            maximum=4,
                            value=1,
                            step=1,
                            label="说话人数",
                        )
                        clone_cfg = gr.Slider(
                            minimum=1.0,
                            maximum=2.0,
                            value=1.2,
                            step=0.05,
                            label="CFG 强度",
                        )

                        clone_groups = []
                        clone_dropdowns = []
                        clone_uploads = []
                        for index in range(4):
                            with gr.Group(visible=(index == 0)) as speaker_group:
                                gr.Markdown(f"### 说话人 {index + 1}")
                                speaker_dropdown = gr.Dropdown(
                                    choices=clone_voice_choices,
                                    value=default_clone_voice if index == 0 else None,
                                    label="预置音色",
                                    info="如果上传了参考音频，这里可以不选。",
                                )
                                speaker_upload = gr.Audio(
                                    label="参考音频",
                                    sources=["upload", "microphone"],
                                    type="filepath",
                                    interactive=True,
                                    show_download_button=False,
                                )
                            clone_groups.append(speaker_group)
                            clone_dropdowns.append(speaker_dropdown)
                            clone_uploads.append(speaker_upload)

                    with gr.Column(scale=2):
                        clone_script = gr.Textbox(
                            label="对话脚本",
                            value=SMOKE_TEST_SCRIPT,
                            lines=12,
                            placeholder="支持直接写 Speaker 0: 你好，也支持直接写纯文本，系统会自动补成单人脚本。",
                        )
                        clone_run = gr.Button("开始生成", variant="primary")
                        clone_audio = gr.Audio(label="生成结果", type="filepath")
                        clone_log = gr.Textbox(label="生成日志", lines=10, interactive=False)

                clone_num_speakers.change(
                    fn=update_speaker_visibility,
                    inputs=[clone_num_speakers],
                    outputs=clone_groups,
                    queue=False,
                )
                clone_run.click(
                    fn=run_clone_generation,
                    inputs=[
                        clone_num_speakers,
                        clone_script,
                        *clone_dropdowns,
                        *clone_uploads,
                        clone_cfg,
                    ],
                    outputs=[clone_audio, clone_log],
                    queue=False,
                )

            with gr.Tab("官方文字转语音"):
                with gr.Row():
                    with gr.Column(scale=1):
                        official_voice = gr.Dropdown(
                            choices=official_tts_voice_choices,
                            value=default_official_voice,
                            label="官方预置音色",
                        )
                        official_cfg = gr.Slider(
                            minimum=1.0,
                            maximum=2.5,
                            value=1.5,
                            step=0.1,
                            label="CFG 强度",
                        )
                        official_steps = gr.Slider(
                            minimum=3,
                            maximum=10,
                            value=5,
                            step=1,
                            label="推理步数",
                        )

                    with gr.Column(scale=2):
                        official_text = gr.Textbox(
                            label="朗读文本",
                            value=OFFICIAL_TTS_EXAMPLE,
                            lines=10,
                            placeholder="输入要朗读的文本。",
                        )
                        official_run = gr.Button("开始生成", variant="primary")
                        official_audio = gr.Audio(label="生成结果", type="filepath")
                        official_log = gr.Textbox(label="生成日志", lines=8, interactive=False)

                official_run.click(
                    fn=run_official_tts_generation,
                    inputs=[official_text, official_voice, official_cfg, official_steps],
                    outputs=[official_audio, official_log],
                    queue=False,
                )

            with gr.Tab("语音识别"):
                with gr.Row():
                    with gr.Column(scale=1):
                        asr_audio = gr.Audio(
                            label="上传音频",
                            sources=["upload", "microphone"],
                            type="filepath",
                            interactive=True,
                        )
                        asr_context = gr.Textbox(
                            label="可选上下文 / 热词",
                            lines=4,
                            placeholder="比如：公司名、人名、地名、产品名。留空也可以。",
                        )
                        asr_tokens = gr.Slider(
                            minimum=512,
                            maximum=32768,
                            value=8192,
                            step=512,
                            label="最大生成 Token",
                        )

                    with gr.Column(scale=2):
                        asr_run = gr.Button("开始识别", variant="primary")
                        asr_text = gr.Textbox(label="识别结果", lines=12, interactive=False)
                        asr_segments = gr.HTML(label="结构化分段")
                        asr_log = gr.Textbox(label="识别日志", lines=6, interactive=False)

                asr_run.click(
                    fn=run_asr_generation,
                    inputs=[asr_audio, asr_context, asr_tokens],
                    outputs=[asr_text, asr_segments, asr_log],
                    queue=False,
                )

    return demo


def main() -> None:
    parser = argparse.ArgumentParser(description="Unified VibeVoice web hub")
    parser.add_argument("--port", type=int, default=7862)
    parser.add_argument("--share", action="store_true")
    args = parser.parse_args()

    ensure_runtime_dirs()
    demo = create_interface()
    demo.launch(
        server_name="127.0.0.1",
        server_port=args.port,
        share=args.share,
        show_error=True,
    )


if __name__ == "__main__":
    main()
