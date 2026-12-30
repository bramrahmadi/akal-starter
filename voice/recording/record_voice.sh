#!/usr/bin/env bash
# rekam_sample.sh - rekam 4 sampel suara untuk voice cloning Akal-Voice-ID (Pokka)
# Pemakaian:
#   bash recording/rekam_sample.sh              # rekam 4 sampel ke recording/samples/
#   bash recording/rekam_sample.sh --check      # cek durasi/level berkas yang sudah ada
#   bash recording/rekam_sample.sh --list       # lihat daftar sumber suara (perangkat input)
# Butuh: pw-record atau arecord (PipeWire/PulseAudio), ffmpeg.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/samples"
SRC="${AKAL_MIC:-}"          # override: AKAL_MIC=alsa_input.usb-... bash rekam_sample.sh
LIMIT_SEC="${AKAL_MAX_SEC:-40}"   # batas atas satu take; Pokka memakai 10 dtk pidato aktif

list_sources() {
  if command -v pactl >/dev/null 2>&1; then
    pactl list short sources | awk '{print "  " $2 "  (" $4 ", " $5 ")"}'
  else
    echo "  (pactl tidak ada; pakai ALSA: arecord -l)"
  fi
}

check_files() {
  local fail=0
  for f in "$OUT"/*.wav; do
    [ -f "$f" ] || continue
    local dur rms
    dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
    rms=$(ffmpeg -hide_banner -i "$f" -af volumedetect -f null - 2>&1 | awk '/mean_volume/ {print $5}')
    printf "  %-14s %6.1f dtk  mean %s dB\n" "$(basename "$f")" "$dur" "$rms"
    awk -v d="$dur" 'BEGIN{exit !(d < 5.0)}' && { echo "    !! kurang dari 5 dtk"; fail=1; }
  done
  return $fail
}

if [ "${1:-}" = "--list" ]; then
  echo "Sumber suara yang terdeteksi:"; list_sources; exit 0
fi
if [ "${1:-}" = "--check" ]; then
  echo "Pemeriksaan berkas di $OUT:"; check_files; exit $?
fi

command -v ffmpeg >/dev/null 2>&1 || { echo "ffmpeg tidak ada di PATH"; exit 1; }

mkdir -p "$OUT"
shopt -s nullglob
texts=("$HERE"/0*.txt)
[ ${#texts[@]} -gt 0 ] || { echo "Tidak ada berkas naskah 0*.txt di $HERE"; exit 1; }

echo "Rekaman memakai sumber: ${SRC:-default}"
echo "Tekan Ctrl+C untuk berhenti. Ucapkan naskah yang tampil, berhenti saat berkas selesai direkam."
for txt in "${texts[@]}"; do
  base=$(basename "$txt" .txt)
  wav="$OUT/$base.wav"
  echo
  echo "--- $base ------------------------------------------------------"
  cat "$txt"
  echo "-----------------------------------------------------------------"
  read -r -p "Tekan Enter untuk mulai merekam $base (atau 's' untuk lewati): " ans
  [ "$ans" = "s" ] && continue
  tmp="$OUT/.$base.tmp.wav"
  if command -v pw-record >/dev/null 2>&1; then
    # 16 kHz mono, durasi dibatasi; Ctrl+C menghentikan lebih awal
    timeout --signal=INT "$LIMIT_SEC" pw-record --format s16 --rate 48000 --channels 1 ${SRC:+--target "$SRC"} "$tmp" || true
  elif command -v arecord >/dev/null 2>&1; then
    timeout --signal=INT "$LIMIT_SEC" arecord -f S16_LE -r 48000 -c 1 -t raw ${SRC:+-D "$SRC"} "$tmp" || true
  else
    echo "pw-record / arecord tidak ditemukan"; exit 1
  fi
  # berkas kosong (dewasa ini: pw-record kadang tidak sempat menulis data)
  if ! ffprobe -v error -show_entries format=duration -of csv=p=0 "$tmp" | awk '{exit !($1 > 0.5)}'; then
    rm -f "$tmp" "$wav"; echo "  !! rekaman kosong atau terlalu pendek, ulangi"; continue
  fi
  # normalisasi ke mono 24 kHz wav, potong hening awal/akhir
  ffmpeg -y -hide_banner -loglevel error -i "$tmp" -ac 1 -ar 24000 -af "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=1:stop_threshold=-45dB" "$wav"
  rm -f "$tmp"
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$wav" 2>/dev/null || echo 0)
  [ "$dur" = "N/A" ] && dur=0
  rms=$(ffmpeg -hide_banner -i "$wav" -af volumedetect -f null - 2>&1 | awk '/mean_volume/ {print $5}')
  echo "Tersimpan: $wav  (${dur} dtk, mean ${rms} dB)"
  awk -v d="$dur" 'BEGIN{exit !(d < 5.0)}' && echo "  !! audio di bawah 5 dtk; ulangi dengan membaca sampai selesai."
done

echo
echo "Selesai. Cek ulang dengan: bash $0 --check"
echo "Lalu buat profil suara:"
echo "  cd $(dirname "$HERE") && .venv/bin/python akal_voice_cli.py \"Tes suara.\" -v recording/samples/01-sapaan.wav --save-voice bram -o /tmp/tes_bram.wav"
