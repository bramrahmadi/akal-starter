"""Automated unit tests for Akal-STT-ID (ITN + Adaptive VAD)."""

from __future__ import annotations

import array
import math
import tempfile
import wave
from pathlib import Path

from itn_id import normalize_stt_id
from vad_gate import trim_silence_adaptive


def test_itn_currency_and_numbers() -> None:
    raw = "kak harga paket keluarga dua ratus lima puluh ribu rupiah ya"
    out = normalize_stt_id(raw)
    assert "Rp 250.000" in out, f"Unexpected currency output: {out}"


def test_itn_islamic_citations_and_phonetics() -> None:
    raw = "asalamualaikum ustadz bagaimana hukum solat dan wudu menurut quran surat al bakoroh ayat dua ratus lima puluh lima dan hadis riwayat buhori"
    out = normalize_stt_id(raw)
    assert "Assalamu'alaikum" in out, out
    assert "shalat" in out and "wudhu" in out, out
    assert "QS. Al-Baqarah: 255" in out, out
    assert "HR. Bukhari" in out, out


def test_itn_time_percent_temp() -> None:
    raw = "pengiriman pukul delapan tiga puluh wib suhu ruangan dua puluh delapan derajat celcius diskon lima belas persen"
    out = normalize_stt_id(raw)
    assert "08:30 WIB" in out, out
    assert "28°C" in out, out
    assert "15%" in out, out


def test_vad_adaptive_trim() -> None:
    sr = 16000
    silence = [0] * (sr * 2)
    speech = [int(math.sin(2 * math.pi * 440 * i / sr) * 12000) for i in range(sr)]
    combined = array.array("h", silence + speech + silence)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = Path(tf.name)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(combined.tobytes())

    trimmed_path, stats = trim_silence_adaptive(wav_path)
    assert stats["trimmed"] is True, stats
    assert stats["clean_sec"] < 2.0, stats
    wav_path.unlink(missing_ok=True)
    trimmed_path.unlink(missing_ok=True)


if __name__ == "__main__":
    test_itn_currency_and_numbers()
    test_itn_islamic_citations_and_phonetics()
    test_itn_time_percent_temp()
    test_vad_adaptive_trim()
    print("ALL_AKAL_STT_ID_TESTS_PASSED")
