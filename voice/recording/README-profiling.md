# Catatan: kontrol ekspresi Pokka/Akal-Voice-ID

Tidak ada fine-tuning di Akal-Voice-ID — ini zero-shot: satu klip → latent `.npy`.
Yang tersedia di inference (semua lewat `pokka` CLI, bukan `akal_voice_cli.py`):

- `--temp` (default 0.25): variasi penyampaian. Rendah = stabil.
- `--seed` (default 470): bacaan lain untuk teks yang sama.
- `--max-ref-seconds` (default 10.0): jumlah pidato aktif yang di-encode dari klip referensi.
- `--max-pause` (default 0.6): batas jeda di dalam chunk.

`akal_voice_cli.py` mengecilkan temp ke 0.35 saat jalur dwibahasa aktif dan mengunci
`max_seconds=5.0`, jadi untuk kontrol penuh pakai `pokka` CLI dengan `.npy` hasil encode.
