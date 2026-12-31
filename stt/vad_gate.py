"""Lightweight adaptive RMS silence trimmer & 16 kHz mono WAV preparer for Akal-STT-ID."""

from __future__ import annotations

import array
import math
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path


def ensure_wav_16k_mono(input_path: str | Path, out_wav: str | Path | None = None) -> Path:
    """Convert any audio format (.ogg, .mp3, .m4a, .wav) into 16 kHz mono PCM16 WAV."""
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Audio file not found: {src}")

    dst = Path(out_wav) if out_wav else Path(tempfile.mkstemp(suffix=".wav", prefix="akal_stt_")[1])
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run(
            [ffmpeg, "-y", "-i", str(src), "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(dst)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return dst

    if src.suffix.lower() == ".wav":
        shutil.copyfile(src, dst)
        return dst
    raise RuntimeError("ffmpeg is required to decode non-WAV audio files.")


def trim_silence_adaptive(wav_path: str | Path, frame_ms: int = 50, pad_ms: int = 180) -> tuple[Path, dict]:
    """Trim leading/trailing silence using adaptive 50 ms frame-RMS gating to save CPU decode time."""
    src = Path(wav_path)
    with wave.open(str(src), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    if sw != 2 or not raw:
        return src, {"trimmed": False, "orig_sec": 0.0, "clean_sec": 0.0}

    samples = array.array("h")
    samples.frombytes(raw)
    if ch > 1:
        mono = [sum(samples[i : i + ch]) / float(ch) for i in range(0, len(samples), ch)]
    else:
        mono = [float(x) for x in samples]

    orig_sec = len(mono) / float(sr)
    frame_len = max(1, int(sr * frame_ms / 1000))
    n_frames = len(mono) // frame_len
    if n_frames < 4:
        return src, {"trimmed": False, "orig_sec": round(orig_sec, 2), "clean_sec": round(orig_sec, 2)}

    rms: list[float] = []
    for f_idx in range(n_frames):
        chunk = mono[f_idx * frame_len : (f_idx + 1) * frame_len]
        mean_sq = sum((x / 32768.0) ** 2 for x in chunk) / frame_len
        rms.append(math.sqrt(mean_sq))

    sorted_rms = sorted(rms)
    p20 = sorted_rms[max(0, int(0.20 * (len(sorted_rms) - 1)))]
    peak_rms = sorted_rms[-1]
    thresh = max(0.012, 1.8 * p20, 0.12 * peak_rms)

    active = [idx for idx, val in enumerate(rms) if val >= thresh]
    if not active:
        return src, {"trimmed": False, "orig_sec": round(orig_sec, 2), "clean_sec": round(orig_sec, 2)}

    pad_frames = max(1, pad_ms // frame_ms)
    start_idx = max(0, active[0] - pad_frames) * frame_len
    end_idx = min(len(mono), (active[-1] + 1 + pad_frames) * frame_len)
    trimmed_pcm = mono[start_idx:end_idx]

    out_path = src.with_name(src.stem + "_vad.wav")
    out_arr = array.array("h", (max(-32768, min(32767, int(round(x)))) for x in trimmed_pcm))
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(out_arr.tobytes())

    clean_sec = len(trimmed_pcm) / float(sr)
    return out_path, {
        "trimmed": True,
        "orig_sec": round(orig_sec, 2),
        "clean_sec": round(clean_sec, 2),
        "saved_sec": round(max(0.0, orig_sec - clean_sec), 2),
    }
