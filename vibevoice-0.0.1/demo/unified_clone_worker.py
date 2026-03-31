import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import soundfile as sf
import torch
from transformers import set_seed

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "demo") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "demo"))

from gradio_demo import VibeVoiceDemo, convert_to_16_bit_wav


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_response(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_script(script: str, num_speakers: int) -> tuple[str, int]:
    formatted_lines = []
    for raw_line in script.strip().splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("Speaker ") and ":" in line:
            formatted_lines.append(line)
        else:
            speaker_id = len(formatted_lines) % num_speakers
            formatted_lines.append(f"Speaker {speaker_id}: {line}")
    return "\n".join(formatted_lines), len(formatted_lines)


def run_clone(request: dict) -> dict:
    model_path = request.get("model_path") or str(REPO_ROOT / "models" / "VibeVoice-1.5B")
    device = request.get("device") or ("cuda" if torch.cuda.is_available() else "cpu")
    inference_steps = int(request.get("inference_steps", 6))
    num_speakers = int(request.get("num_speakers", 1))
    script = str(request.get("script", ""))
    cfg_scale = float(request.get("cfg_scale", 1.2))
    speaker_names = list(request.get("speaker_names") or [])[:num_speakers]
    uploaded_audio_paths = list(request.get("uploaded_audio_paths") or [])[:num_speakers]
    output_dir = Path(request.get("output_dir") or (REPO_ROOT / "outputs" / "unified_voice_hub" / "clone"))
    output_dir.mkdir(parents=True, exist_ok=True)

    if not script.strip():
        raise ValueError("请输入要生成的文本。")

    while len(speaker_names) < num_speakers:
        speaker_names.append(None)
    while len(uploaded_audio_paths) < num_speakers:
        uploaded_audio_paths.append(None)

    set_seed(42)
    demo = VibeVoiceDemo(model_path=model_path, device=device, inference_steps=inference_steps)

    voice_samples = []
    speaker_labels = []
    for idx, (speaker_name, uploaded_path) in enumerate(zip(speaker_names, uploaded_audio_paths), start=1):
        audio_data, label = demo.load_voice_sample(
            speaker_idx=idx,
            speaker_name=speaker_name or None,
            uploaded_audio=uploaded_path or None,
        )
        voice_samples.append(audio_data)
        speaker_labels.append(label)

    formatted_script, turn_count = build_script(script, num_speakers)
    inputs = demo.processor(
        text=[formatted_script],
        voice_samples=[voice_samples],
        padding=True,
        return_tensors="pt",
        return_attention_mask=True,
    )

    target_device = demo.device if demo.device in ("cuda", "mps") else "cpu"
    for key, value in inputs.items():
        if torch.is_tensor(value):
            inputs[key] = value.to(target_device)

    start_time = time.time()
    outputs = demo.model.generate(
        **inputs,
        max_new_tokens=None,
        cfg_scale=cfg_scale,
        tokenizer=demo.processor.tokenizer,
        generation_config={"do_sample": False},
    )
    generation_time = time.time() - start_time

    speech_outputs = getattr(outputs, "speech_outputs", None)
    if not speech_outputs or speech_outputs[0] is None:
        raise RuntimeError("模型没有返回音频，请换更短的文本或更干净的参考音频后重试。")

    sample_rate = 24000
    audio_16bit = convert_to_16_bit_wav(speech_outputs[0])
    if getattr(audio_16bit, "ndim", 1) > 1:
        audio_16bit = audio_16bit.squeeze()

    output_path = output_dir / f"clone_{time.strftime('%Y%m%d_%H%M%S')}.wav"
    sf.write(output_path, audio_16bit, sample_rate, format="WAV", subtype="PCM_16")

    input_tokens = int(inputs["input_ids"].shape[1])
    output_tokens = int(outputs.sequences.shape[1])
    generated_tokens = max(output_tokens - input_tokens, 0)
    audio_duration = len(audio_16bit) / sample_rate if len(audio_16bit) else 0.0

    log = "\n".join(
        [
            "生成完成。",
            f"说话人数: {num_speakers}",
            f"音色来源: {', '.join(speaker_labels)}",
            f"脚本轮数: {turn_count}",
            f"生成用时: {generation_time:.2f} 秒",
            f"音频时长: {audio_duration:.2f} 秒",
            f"输入 token: {input_tokens}",
            f"输出 token: {generated_tokens}",
            f"结果文件: {output_path}",
        ]
    )

    return {
        "ok": True,
        "output_path": str(output_path),
        "log": log,
        "speaker_labels": speaker_labels,
        "generation_time": generation_time,
        "audio_duration": audio_duration,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Unified voice clone worker")
    parser.add_argument("--request", required=True, help="Path to request JSON")
    parser.add_argument("--response", required=True, help="Path to response JSON")
    args = parser.parse_args()

    request_path = Path(args.request)
    response_path = Path(args.response)

    try:
        request = read_json(request_path)
        response = run_clone(request)
        save_response(response_path, response)
    except Exception as exc:
        save_response(
            response_path,
            {
                "ok": False,
                "error": str(exc),
                "traceback": traceback.format_exc(),
            },
        )
        raise


if __name__ == "__main__":
    main()
