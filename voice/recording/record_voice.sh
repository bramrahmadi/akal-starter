#!/usr/bin/env bash
# record_voice.sh - rekam 4 sampel suara untuk voice cloning Akal-Voice-ID (Pokka)
# Pemakaian:
#   bash recording/record_voice.sh                       # rekam untuk pembicara default (bram)
#   AKAL_SPEAKER=aluna bash recording/record_voice.sh     # pembicara lain -> samples/aluna/
#   bash recording/record_voice.sh --check               # cek durasi/level berkas yang sudah ada
#   bash recording/record_voice.sh --list                # lihat daftar sumber suara (perangkat input)
# Butuh: pw-record atau arecord (PipeWire/PulseAudio), ffmpeg.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SPEAKER="${AKAL_SPEAKER:-bram}"
OUT="$HERE/samples/$SPEAKER"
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
  echo "Pemeriksaan berkas di $OUT (pembicara $SPEAKER):"; check_files; exit $?
fi

command -v ffmpeg >/dev/null 2>&1 || { echo "ffmpeg tidak ada di PATH"; exit 1; }

mkdir -p "$OUT"
shopt -s nullglob
texts=("$HERE"/0*.txt)
[ ${#texts[@]} -gt 0 ] || { echo "Tidak ada berkas naskah 0*.txt di $HERE"; exit 1; }

TMPWAV=""
cleanup_tmp() { [ -n "$TMPWAV" ] && rm -f "$TMPWAV"; }
trap cleanup_tmp EXIT
# Ctrl+C di terminal ditangkap supaya bash tidak ikut mati; hanya pw-record yang dihentikan.
trap ':' INT

rec_pw() {
  # Ctrl+C hanya diurus pw-record: ia berhenti, lalu kita proses berkasnya.
  pw-record --format s16 --rate 48000 --channels 1 ${SRC:+--target "$SRC"} "$1" &
  local pid=$!
  # batas atas durasi; kirim INT ke pw-record saja
  ( sleep "$LIMIT_SEC"; kill -INT "$pid" 2>/dev/null ) &
  local lim=$!
  wait "$pid" 2>/dev/null
  local rc=$?
  kill "$lim" 2>/dev/null
  wait "$lim" 2>/dev/null
  return $rc
}

rec_alsa() {
  arecord -f S16_LE -r 48000 -c 1 ${SRC:+-D "$SRC"} "$1" &
  local pid=$!
  ( sleep "$LIMIT_SEC"; kill -INT "$pid" 2>/dev/null ) &
  local lim=$!
  wait "$pid" 2>/dev/null
  local rc=$?
  kill "$lim" 2>/dev/null
  wait "$lim" 2>/dev/null
  return $rc
}

if command -v pw-record >/dev/null 2>&1; then
  REC=rec_pw
elif command -v arecord >/dev/null 2>&1; then
  REC=rec_alsa
else
  echo "pw-record / arecord tidak ditemukan"; exit 1
fi

echo "Pembicara: $SPEAKER  ->  $OUT"
echo "Rekaman memakai sumber: ${SRC:-default}"
echo "Tekan Enter untuk mulai merekam, lalu Ctrl+C bila sudah selesai. Batas otomatis ${LIMIT_SEC} dtk."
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
  TMPWAV="$tmp"
  rm -f "$tmp"
  "$REC" "$tmp" || true
  # berkas kosong? (pw-record kadang tidak sempat menulis data kalau terlalu cepat)
  if ! ffprobe -v error -show_entries format=duration -of csv=p=0 "$tmp" 2>/dev/null | awk '{exit !($1 > 0.5)}'; then
    rm -f "$tmp" "$wav"; TMPWAV=""; echo "  !! rekaman kosong atau terlalu pendek, ulangi"; continue
  fi
  # normalisasi ke mono 24 kHz wav, potong hening awal dan akhir saja.
  # Jangan pakai stop_periods=1: itu memotong di hening PERTAMA di tengah kalimat
  # (napas, koma) sehingga take 15 detik menyusut jadi 3-7 detik. areverse memotong dari ujung.
  ffmpeg -y -hide_banner -loglevel error -i "$tmp" -ac 1 -ar 24000 \
    -af "silenceremove=start_periods=1:start_threshold=-45dB:start_duration=0.1,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_duration=0.1,areverse" \
    "$wav"
  rm -f "$tmp"; TMPWAV=""
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$wav" 2>/dev/null || echo 0)
  [ "$dur" = "N/A" ] && dur=0
  rms=$(ffmpeg -hide_banner -i "$wav" -af volumedetect -f null - 2>&1 | awk '/mean_volume/ {print $5}')
  echo "Tersimpan: $wav  (${dur} dtk, mean ${rms} dB)"
  awk -v d="$dur" 'BEGIN{exit !(d < 5.0)}' && echo "  !! audio di bawah 5 dtk; ulangi dengan membaca sampai selesai."
done

echo
echo "Selesai. Cek ulang dengan: bash $0 --check"
echo "Lalu buat profil suara:"
echo "  cd $(dirname "$HERE") && .venv/bin/python akal_voice_cli.py \"Tes suara.\" -v recording/samples/$SPEAKER/01-sapaan.wav --save-voice $SPEAKER -o /tmp/tes_$SPEAKER.wav"
