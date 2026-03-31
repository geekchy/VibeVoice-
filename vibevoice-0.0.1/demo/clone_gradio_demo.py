"""
Simplified Chinese VibeVoice demo.

This version deliberately avoids Gradio's queue/SSE path because that path
was hanging in this environment. Generation now runs synchronously and returns
an on-disk WAV file directly to the page.
"""

import argparse
import os
import random
import sys
import time
from pathlib import Path
from uuid import uuid4

import gradio as gr
import soundfile as sf
import torch
from gradio_client import utils as gradio_client_utils
from transformers import set_seed

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "outputs" / "web_ui"
FFMPEG_BIN = REPO_ROOT.parent / "VibeVoice_official" / "tools" / "ffmpeg-8.1-essentials_build" / "bin"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if FFMPEG_BIN.exists():
    os.environ["PATH"] = f"{FFMPEG_BIN}{os.pathsep}{os.environ.get('PATH', '')}"
    os.environ["IMAGEIO_FFMPEG_EXE"] = str(FFMPEG_BIN / "ffmpeg.exe")
    os.environ["FFMPEG_BINARY"] = str(FFMPEG_BIN / "ffmpeg.exe")

from gradio_demo import VibeVoiceDemo, convert_to_16_bit_wav

SMOKE_TEST_SCRIPT = (
    "Speaker 0: 你好，这是一次中文快速测试。\n"
    "Speaker 0: 如果你能听到这段声音，说明旧版模型已经正常工作了。"
)

_ORIGINAL_JSON_SCHEMA_TO_PYTHON_TYPE = gradio_client_utils.json_schema_to_python_type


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


def build_script(script: str, num_speakers: int) -> tuple[str, int]:
    lines = script.strip().splitlines()
    formatted_lines = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("Speaker ") and ":" in line:
            formatted_lines.append(line)
        else:
            speaker_id = len(formatted_lines) % num_speakers
            formatted_lines.append(f"Speaker {speaker_id}: {line}")

    return "\n".join(formatted_lines), len(formatted_lines)


def save_audio_file(audio_16bit, sample_rate: int = 24000) -> str:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"generated_{time.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}.wav"
    sf.write(output_path, audio_16bit, sample_rate, subtype="PCM_16")
    return str(output_path)


def run_generation(
    demo_instance: VibeVoiceDemo,
    num_speakers_value,
    script,
    speaker_1,
    speaker_2,
    speaker_3,
    speaker_4,
    speaker_1_audio,
    speaker_2_audio,
    speaker_3_audio,
    speaker_4_audio,
    cfg_scale_value,
):
    if not script.strip():
        raise gr.Error("请先输入要生成的文本。")

    num_speakers_int = int(num_speakers_value)
    speaker_names = [speaker_1, speaker_2, speaker_3, speaker_4][:num_speakers_int]
    uploaded_audio = [speaker_1_audio, speaker_2_audio, speaker_3_audio, speaker_4_audio][:num_speakers_int]

    voice_samples = []
    speaker_labels = []
    for idx, (speaker_name, uploaded_path) in enumerate(zip(speaker_names, uploaded_audio), start=1):
        audio_data, label = demo_instance.load_voice_sample(
            speaker_idx=idx,
            speaker_name=speaker_name,
            uploaded_audio=uploaded_path,
        )
        voice_samples.append(audio_data)
        speaker_labels.append(label)

    formatted_script, turn_count = build_script(script, num_speakers_int)
    inputs = demo_instance.processor(
        text=[formatted_script],
        voice_samples=[voice_samples],
        padding=True,
        return_tensors="pt",
        return_attention_mask=True,
    )

    target_device = demo_instance.device if demo_instance.device in ("cuda", "mps") else "cpu"
    for key, value in inputs.items():
        if torch.is_tensor(value):
            inputs[key] = value.to(target_device)

    start_time = time.time()
    outputs = demo_instance.model.generate(
        **inputs,
        max_new_tokens=None,
        cfg_scale=cfg_scale_value,
        tokenizer=demo_instance.processor.tokenizer,
        generation_config={"do_sample": False},
    )
    generation_time = time.time() - start_time

    speech_outputs = getattr(outputs, "speech_outputs", None)
    if not speech_outputs or speech_outputs[0] is None:
        raise gr.Error("模型没有返回音频，请换一段更短的文本或参考音频再试。")

    sample_rate = 24000
    audio_16bit = convert_to_16_bit_wav(speech_outputs[0])
    if getattr(audio_16bit, "ndim", 1) > 1:
        audio_16bit = audio_16bit.squeeze()

    output_path = save_audio_file(audio_16bit, sample_rate=sample_rate)
    input_tokens = int(inputs["input_ids"].shape[1])
    output_tokens = int(outputs.sequences.shape[1])
    generated_tokens = output_tokens - input_tokens
    audio_duration = len(audio_16bit) / sample_rate if len(audio_16bit) else 0.0

    log = "\n".join(
        [
            "生成完成。",
            f"说话人数: {num_speakers_int}",
            f"音色来源: {', '.join(speaker_labels)}",
            f"脚本轮数: {turn_count}",
            f"生成用时: {generation_time:.2f} 秒",
            f"音频时长: {audio_duration:.2f} 秒",
            f"输入 token: {input_tokens}",
            f"输出 token: {generated_tokens}",
            f"结果文件: {output_path}",
        ]
    )

    return output_path, log


def create_clone_interface(demo_instance: VibeVoiceDemo):
    available_speaker_names = list(demo_instance.available_voices.keys())
    fallback_defaults = ["test_reference", "en-Alice_woman", "en-Carter_man", "en-Frank_man"]
    default_speakers = []
    for i in range(4):
        preferred_name = fallback_defaults[i]
        if preferred_name in available_speaker_names:
            default_speakers.append(preferred_name)
        elif i < len(available_speaker_names):
            default_speakers.append(available_speaker_names[i])
        else:
            default_speakers.append(None)

    with gr.Blocks(title="VibeVoice 中文配音 / 声音克隆") as interface:
        gr.Markdown(
            """
            # VibeVoice 中文配音 / 声音克隆

            这个版本走同步直返，不再经过容易卡住的队列页面链路。
            点击“开始生成”后，会先完整生成音频，再一次性显示结果文件。
            单人短文本通常 30 到 90 秒能出结果。
            """
        )

        with gr.Row():
            with gr.Column(scale=1):
                num_speakers = gr.Slider(
                    minimum=1,
                    maximum=4,
                    value=1,
                    step=1,
                    label="说话人数",
                )

                cfg_scale = gr.Slider(
                    minimum=1.0,
                    maximum=2.0,
                    value=1.2,
                    step=0.05,
                    label="CFG 强度",
                )

                gr.Markdown(
                    "每个说话人都可以二选一：选择预置音色，或者上传参考音频。"
                    "如果同时提供两者，优先使用你上传的参考音频。"
                )

                speaker_groups = []
                speaker_dropdowns = []
                speaker_uploads = []
                for i in range(4):
                    with gr.Group(visible=(i == 0)) as speaker_group:
                        gr.Markdown(f"### 说话人 {i + 1}")
                        speaker_dropdown = gr.Dropdown(
                            choices=available_speaker_names,
                            value=default_speakers[i],
                            label="预置音色",
                            info="如果你上传了参考音频，这里可以不选。",
                        )
                        speaker_upload = gr.Audio(
                            label="参考音频",
                            sources=["upload", "microphone"],
                            type="filepath",
                            interactive=True,
                            show_download_button=False,
                        )
                    speaker_groups.append(speaker_group)
                    speaker_dropdowns.append(speaker_dropdown)
                    speaker_uploads.append(speaker_upload)

            with gr.Column(scale=2):
                script_input = gr.Textbox(
                    label="对话脚本",
                    value=SMOKE_TEST_SCRIPT,
                    placeholder="先从两句短句开始测试，确认正常出声后再加长。",
                    lines=12,
                    max_lines=18,
                )

                with gr.Row():
                    random_example_btn = gr.Button("随机示例", variant="secondary")
                    generate_btn = gr.Button("开始生成", variant="primary")

                audio_output = gr.Audio(
                    label="生成结果",
                    type="filepath",
                    format="wav",
                    autoplay=False,
                    show_download_button=True,
                    interactive=False,
                )

                log_output = gr.Textbox(
                    label="生成日志",
                    lines=12,
                    max_lines=18,
                    interactive=False,
                )

        def update_speaker_visibility(num_speakers_value):
            return [gr.update(visible=(i < int(num_speakers_value))) for i in range(4)]

        def load_random_example():
            if getattr(demo_instance, "example_scripts", None):
                choice = random.choice(demo_instance.example_scripts)
                return choice[0], choice[1]
            return 1, SMOKE_TEST_SCRIPT

        num_speakers.change(
            fn=update_speaker_visibility,
            inputs=[num_speakers],
            outputs=speaker_groups,
            queue=False,
        )

        generate_btn.click(
            fn=lambda *args: run_generation(demo_instance, *args),
            inputs=[num_speakers, script_input] + speaker_dropdowns + speaker_uploads + [cfg_scale],
            outputs=[audio_output, log_output],
            queue=False,
        )

        random_example_btn.click(
            fn=load_random_example,
            inputs=[],
            outputs=[num_speakers, script_input],
            queue=False,
        )

        gr.Markdown(
            """
            使用建议:
            - 先测试 1 个说话人和两句短句，确认正常出声后再加长。
            - 参考音频建议 5 到 10 秒，尽量干净、单人、没有背景音乐。
            - `m4a/mp3/wav` 都可以，后台会自动尝试转换。
            """
        )

    return interface


def parse_args():
    parser = argparse.ArgumentParser(description="VibeVoice 中文声音克隆页面")
    parser.add_argument(
        "--model_path",
        type=str,
        default="models/VibeVoice-1.5B",
        help="Path to the VibeVoice model directory",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=("cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")),
        help="Device for inference: cuda | mps | cpu",
    )
    parser.add_argument(
        "--inference_steps",
        type=int,
        default=6,
        help="Number of DDPM inference steps",
    )
    parser.add_argument(
        "--share",
        action="store_true",
        help="Share the demo publicly via Gradio",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=7861,
        help="Port to run the demo on",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    set_seed(42)

    demo_instance = VibeVoiceDemo(
        model_path=args.model_path,
        device=args.device,
        inference_steps=args.inference_steps,
    )
    interface = create_clone_interface(demo_instance)
    interface.launch(
        share=args.share,
        server_name="0.0.0.0" if args.share else "127.0.0.1",
        server_port=args.port,
        show_error=True,
        show_api=False,
    )


if __name__ == "__main__":
    main()
