#!/usr/bin/env python3
"""Akal-STT-ID: Sovereign Offline Indonesian & Islamic Speech-to-Text Engine.

Pipeline:
1. Audio Prep & Adaptive RMS VAD Gate (vad_gate.py) -> strips dead silence to speed up CPU decoding.
2. Acoustic Backbone (whisper.cpp GGML Q5_0 or faster-whisper/transformers) with Indonesian+Islamic domain prompt.
3. Deterministic Inverse Text Normalizer (itn_id.py) -> Rp, WIB, °C, %, QS., HR., phonetic spelling.
4. Optional Akal-Nano-270M / Akal-1B Context Repair via local OpenAI-compatible server.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

from itn_id import normalize_stt_id
from vad_gate import ensure_wav_16k_mono, trim_silence_adaptive

ROOT_DIR = Path(__file__).resolve().parent
DEFAULT_DOMAIN_PROMPT = (
    "Assalamu'alaikum, Bismillah, Alhamdulillah, QS. Al-Baqarah, HR. Bukhari, "
    "shalat, wudhu, istinbath, fiqih, Syafi'i, sarimbit, Rp, WIB, COD, QRIS."
)


def _find_whisper_cpp_bin() -> str | None:
    for name in ("whisper-cli", "whisper-cpp", "main"):
        p = shutil.which(name)
        if p:
            return p
    local_candidates = [
        ROOT_DIR / "vendor" / "whisper.cpp" / "build" / "bin" / "whisper-cli",
        ROOT_DIR / "vendor" / "whisper.cpp" / "main",
    ]
    for c in local_candidates:
        if c.exists():
            return str(c)
    return None


def _repair_with_akal_lm(text: str, endpoint: str) -> str:
    """Optional lightweight context repair using local Akal-Nano-270M or Akal-1B."""
    if not endpoint or not text:
        return text
    prompt = (
        "Perbaiki hanya salah ketik atau salah dengar fonetik pada transkripsi Bahasa Indonesia/Islami berikut "
        "tanpa mengubah angka, nominal Rupiah, atau sitasi ayat/hadits. "
        "Kembalikan teks hasil perbaikan saja:\n\n" + text
    )
    req = urllib.request.Request(
        endpoint,
        data=json.dumps({
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.05,
            "max_tokens": max(64, len(text.split()) * 3),
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            fixed = (res.get("choices", [{}])[0].get("message", {}).get("content") or "").strip()
            return fixed or text
    except Exception:
        return text


def transcribe(
    audio_path: str | Path,
    model_path: str | Path | None = None,
    language: str = "id",
    use_vad: bool = True,
    use_itn: bool = True,
    repair_endpoint: str = "",
    threads: int = 4,
) -> dict[str, Any]:
    """Transcribe an audio file using Akal-STT-ID pipeline."""
    t0 = time.perf_counter()
    wav_16k = ensure_wav_16k_mono(audio_path)
    vad_stats: dict[str, Any] = {"trimmed": False}
    decode_wav = wav_16k

    if use_vad:
        decode_wav, vad_stats = trim_silence_adaptive(wav_16k)

    raw_text = ""
    backend = "none"
    model_str = str(model_path or os.getenv("AKAL_STT_MODEL", ROOT_DIR / "models" / "akal-stt-id-q5_0.bin"))
    wbin = _find_whisper_cpp_bin()

    model_path_obj = Path(model_str)
    if not model_path_obj.exists():
        try:
            from huggingface_hub import hf_hub_download

            downloaded = hf_hub_download("akal-lm/Akal-STT-ID", "akal-stt-id-q5_0.bin")
            model_path_obj.parent.mkdir(parents=True, exist_ok=True)
            model_path_obj.write_bytes(Path(downloaded).read_bytes())
        except Exception:
            pass

    if wbin and model_path_obj.exists():
        backend = "whisper.cpp"
        cmd = [
            wbin,
            "-m", str(model_path_obj),
            "-f", str(decode_wav),
            "-l", language,
            "-t", str(threads),
            "--prompt", DEFAULT_DOMAIN_PROMPT,
            "--no-timestamps",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
        raw_text = " ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    elif model_path_obj.exists():
        try:
            from pywhispercpp.model import Model as PwModel  # type: ignore

            backend = "pywhispercpp"
            pw = PwModel(str(model_path_obj), n_threads=threads, print_progress=False, print_realtime=False)
            segs = pw.transcribe(str(decode_wav), language=language, initial_prompt=DEFAULT_DOMAIN_PROMPT)
            raw_text = " ".join(s.text.strip() for s in segs if getattr(s, "text", "").strip())
        except ImportError:
            pass

    if not raw_text and backend == "none":
        try:
            from faster_whisper import WhisperModel  # type: ignore
            backend = "faster-whisper"
            fw_model = str(model_path_obj) if model_path_obj.exists() else os.getenv("AKAL_STT_HF_MODEL", "small")
            model = WhisperModel(fw_model, device="cpu", compute_type="int8", cpu_threads=threads)
            segments, _ = model.transcribe(str(decode_wav), language=language, initial_prompt=DEFAULT_DOMAIN_PROMPT)
            raw_text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
        except ImportError:
            raise RuntimeError(
                f"Belum ada runtime STT aktif. Install 'pywhispercpp' (untuk {model_path_obj}) atau 'faster-whisper'."
            )

    clean_text = normalize_stt_id(raw_text) if use_itn else raw_text
    if repair_endpoint:
        clean_text = _repair_with_akal_lm(clean_text, repair_endpoint)

    elapsed = round(time.perf_counter() - t0, 3)
    return {
        "raw_text": raw_text,
        "text": clean_text,
        "backend": backend,
        "vad": vad_stats,
        "elapsed_sec": elapsed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Akal-STT-ID CLI (Offline Indonesian & Islamic Speech-to-Text)")
    parser.add_argument("audio", help="Path to audio file (.wav, .ogg, .mp3, .m4a)")
    parser.add_argument("--model", default=None, help="Path to GGML model (.bin) or faster-whisper model dir")
    parser.add_argument("--no-vad", action="store_true", help="Disable adaptive RMS silence trimming")
    parser.add_argument("--no-itn", action="store_true", help="Disable Indonesian/Islamic ITN post-processing")
    parser.add_argument("--repair-url", default="", help="Optional Akal-Nano/1B /v1/chat/completions endpoint")
    parser.add_argument("--threads", type=int, default=4, help="CPU threads")
    args = parser.parse_args()

    res = transcribe(
        args.audio,
        model_path=args.model,
        use_vad=not args.no_vad,
        use_itn=not args.no_itn,
        repair_endpoint=args.repair_url,
        threads=args.threads,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
