import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from vibevoice.modular.modeling_vibevoice_asr import VibeVoiceASRForConditionalGeneration
from vibevoice.processor.vibevoice_asr_processor import VibeVoiceASRProcessor


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_response(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_asr(request: dict) -> dict:
    model_path = request.get("model_path") or str(REPO_ROOT / "models" / "VibeVoice-ASR")
    audio_path = request.get("audio_path")
    device = request.get("device") or ("cuda" if torch.cuda.is_available() else "cpu")
    attn_implementation = request.get("attn_implementation") or "sdpa"
    max_new_tokens = int(request.get("max_new_tokens", 32768))
    context_info = str(request.get("context_info") or "").strip() or None

    if not audio_path:
        raise ValueError("请先上传音频文件。")

    dtype = torch.bfloat16 if device == "cuda" else torch.float32

    processor = VibeVoiceASRProcessor.from_pretrained(model_path)
    model = VibeVoiceASRForConditionalGeneration.from_pretrained(
        model_path,
        torch_dtype=dtype,
        attn_implementation=attn_implementation,
        trust_remote_code=True,
    )
    model = model.to(device)
    model.eval()

    inputs = processor(
        audio=audio_path,
        sampling_rate=None,
        return_tensors="pt",
        add_generation_prompt=True,
        context_info=context_info,
    )
    inputs = {
        key: value.to(device) if isinstance(value, torch.Tensor) else value
        for key, value in inputs.items()
    }

    start_time = time.time()
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=processor.pad_id,
            eos_token_id=processor.tokenizer.eos_token_id,
        )
    generation_time = time.time() - start_time

    generated_ids = output_ids[0, inputs["input_ids"].shape[1] :]
    raw_text = processor.decode(generated_ids, skip_special_tokens=True)

    try:
        segments = processor.post_process_transcription(raw_text)
    except Exception:
        segments = []

    segment_lines = []
    for segment in segments:
        start_time_value = segment.get("start_time", "N/A")
        end_time_value = segment.get("end_time", "N/A")
        speaker_id = segment.get("speaker_id", "N/A")
        text = segment.get("text", "")
        segment_lines.append(f"[{start_time_value} - {end_time_value}] Speaker {speaker_id}: {text}")

    pretty_text = "\n".join(segment_lines) if segment_lines else raw_text
    log = "\n".join(
        [
            "识别完成。",
            f"分段数: {len(segments)}",
            f"生成用时: {generation_time:.2f} 秒",
            f"输入文件: {audio_path}",
        ]
    )

    return {
        "ok": True,
        "raw_text": raw_text,
        "pretty_text": pretty_text,
        "segments": segments,
        "log": log,
        "generation_time": generation_time,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Unified ASR worker")
    parser.add_argument("--request", required=True, help="Path to request JSON")
    parser.add_argument("--response", required=True, help="Path to response JSON")
    args = parser.parse_args()

    request_path = Path(args.request)
    response_path = Path(args.response)

    try:
        request = read_json(request_path)
        response = run_asr(request)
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
