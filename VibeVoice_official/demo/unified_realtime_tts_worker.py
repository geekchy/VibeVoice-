import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parent.parent
DEMO_ROOT = REPO_ROOT / "demo"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(DEMO_ROOT) not in sys.path:
    sys.path.insert(0, str(DEMO_ROOT))

from web.app import StreamingTTSService


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_response(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_realtime_tts(request: dict) -> dict:
    model_path = request.get("model_path") or str(REPO_ROOT / "models" / "VibeVoice-Realtime-0.5B")
    device = request.get("device") or "cuda"
    inference_steps = int(request.get("inference_steps", 5))
    text = str(request.get("text", "")).strip()
    cfg_scale = float(request.get("cfg_scale", 1.5))
    voice_key = request.get("voice_key")
    output_dir = Path(request.get("output_dir") or (REPO_ROOT / "outputs" / "unified_voice_hub" / "tts"))
    output_dir.mkdir(parents=True, exist_ok=True)

    if not text:
        raise ValueError("请输入要朗读的文本。")

    service = StreamingTTSService(
        model_path=model_path,
        device=device,
        inference_steps=inference_steps,
    )
    service.load()

    start_time = time.time()
    chunks = []
    for chunk in service.stream(
        text=text,
        cfg_scale=cfg_scale,
        inference_steps=inference_steps,
        voice_key=voice_key,
    ):
        chunks.append(np.asarray(chunk, dtype=np.float32))
    generation_time = time.time() - start_time

    if not chunks:
        raise RuntimeError("模型没有返回音频。")

    audio = np.concatenate(chunks).astype(np.float32, copy=False)
    audio = np.clip(audio, -1.0, 1.0)

    output_path = output_dir / f"tts_{time.strftime('%Y%m%d_%H%M%S')}.wav"
    sf.write(output_path, audio, service.sample_rate, format="WAV", subtype="PCM_16")

    audio_duration = len(audio) / service.sample_rate if len(audio) else 0.0
    effective_voice = voice_key or service.default_voice_key
    log = "\n".join(
        [
            "生成完成。",
            f"音色: {effective_voice}",
            f"生成步数: {inference_steps}",
            f"CFG 强度: {cfg_scale:.2f}",
            f"生成用时: {generation_time:.2f} 秒",
            f"音频时长: {audio_duration:.2f} 秒",
            f"结果文件: {output_path}",
        ]
    )

    return {
        "ok": True,
        "output_path": str(output_path),
        "log": log,
        "voice_key": effective_voice,
        "generation_time": generation_time,
        "audio_duration": audio_duration,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Unified realtime TTS worker")
    parser.add_argument("--request", required=True, help="Path to request JSON")
    parser.add_argument("--response", required=True, help="Path to response JSON")
    args = parser.parse_args()

    request_path = Path(args.request)
    response_path = Path(args.response)

    try:
        request = read_json(request_path)
        response = run_realtime_tts(request)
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
