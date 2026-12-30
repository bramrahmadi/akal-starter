#!/usr/bin/env python3
"""Buat profil suara .npy dari satu berkas rekaman.

Pemakaian:
    .venv/bin/python recording/make_profile.py aluna recording/samples/aluna/01-sapaan.wav
    .venv/bin/python recording/make_profile.py aluna --take 03-ekonomi

Profil disimpan di voice/voices/<nama>.npy.
Memakai max_seconds=10.0 (pidato aktif dari klip referensi), sama seperti bram.npy.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICE_DIR = HERE.parent
sys.path.insert(0, str(VOICE_DIR))

from akal_voice_cli import AkalVoiceEngine  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Buat profil suara Akal-Voice-ID dari rekaman.")
    ap.add_argument("speaker", help="nama profil (mis. aluna) -> voices/<nama>.npy")
    ap.add_argument("wav", nargs="?", help="berkas rekaman .wav")
    ap.add_argument("--take", help="nama take tanpa .wav di samples/<speaker>/, mis. 03-ekonomi")
    ap.add_argument("--max-seconds", type=float, default=10.0,
                    help="pidato aktif maksimum yang di-encode (default 10.0)")
    args = ap.parse_args()

    if args.wav and args.take:
        ap.error("pilih salah satu: wav atau --take")
    if not args.wav and not args.take:
        ap.error("butuh wav atau --take")

    wav = Path(args.wav) if args.wav else HERE / "samples" / args.speaker / f"{args.take}.wav"
    if not wav.is_file():
        print(f"berkas tidak ada: {wav}", file=sys.stderr)
        return 1

    eng = AkalVoiceEngine()
    import numpy as np

    # CLI Akal mengunci max_seconds=5.0 di encode_and_save_voice; di sini 10 dtk.
    w, sr = __import__("soundfile").read(str(wav), dtype="float32")
    latent = eng.tts.encode_voice(w, max_seconds=args.max_seconds, sample_rate=sr)
    out = VOICE_DIR / "voices" / f"{args.speaker}.npy"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.save(out, latent)
    print(f"tersimpan: {out}  latent {latent.shape}  ({latent.nbytes // 1024} KB)  dari {wav.name} ({len(w)/sr:.1f} dtk)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
