#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_DIR="${HOME}/.akal-models"
mkdir -p "${MODEL_DIR}"

echo "=========================================="
echo "   Akal Starter — Installer Ollama Lokal"
echo "=========================================="
echo ""
echo "Pilih model yang ingin dijalankan:"
echo "  1) Akal-1B          (~768 MB) [Direkomendasikan untuk Laptop/PC]"
echo "  2) Akal-Nano-270M   (~240 MB) [Super ringan untuk RAM 2-4 GB]"
echo "  3) Akal-Islamic-1B  (~768 MB) [Tanya-jawab dasar keislaman]"
echo ""
read -r -p "Masukkan pilihan [1/2/3] (default 1): " CHOICE
CHOICE="${CHOICE:-1}"

case "${CHOICE}" in
  1)
    MODEL_NAME="akal-1b"
    FILE_NAME="akal-1b-v3-q4_k_m.gguf"
    HF_URL="https://huggingface.co/akal-lm/Akal-1B-GGUF/resolve/main/${FILE_NAME}"
    MODELFILE_SRC="${SCRIPT_DIR}/ollama/Modelfile.akal-1b"
    ;;
  2)
    MODEL_NAME="akal-nano"
    FILE_NAME="akal-nano-270m-q4_k_m.gguf"
    HF_URL="https://huggingface.co/akal-lm/Akal-Nano-270M-GGUF/resolve/main/${FILE_NAME}"
    MODELFILE_SRC="${SCRIPT_DIR}/ollama/Modelfile.akal-nano"
    ;;
  3)
    MODEL_NAME="akal-islamic"
    FILE_NAME="akal-islamic-1b-q4_k_m.gguf"
    HF_URL="https://huggingface.co/akal-lm/Akal-Islamic-1B/resolve/main/${FILE_NAME}"
    MODELFILE_SRC="${SCRIPT_DIR}/ollama/Modelfile.akal-islamic"
    ;;
  *)
    echo "[ERROR] Pilihan tidak valid."
    exit 1
    ;;
esac

if ! command -v ollama >/dev/null 2>&1; then
  echo ""
  echo "[INFO] Ollama belum terpasang di perangkat ini."
  read -r -p "Apakah Anda ingin memasang Ollama otomatis sekarang? [Y/n]: " INSTALL_OLLAMA
  INSTALL_OLLAMA="${INSTALL_OLLAMA:-Y}"
  if [[ "${INSTALL_OLLAMA}" =~ ^[Yy]$ ]]; then
    curl -fsSL https://ollama.com/install.sh | sh
  else
    echo "Silakan pasang Ollama manual dari https://ollama.com lalu jalankan ulang skrip ini."
    exit 1
  fi
fi

# Pastikan daemon Ollama aktif
if ! ollama list >/dev/null 2>&1; then
  echo "[INFO] Menyalakan layanan Ollama di latar belakang..."
  nohup ollama serve >/dev/null 2>&1 &
  sleep 3
fi

TARGET_GGUF="${MODEL_DIR}/${FILE_NAME}"
echo ""
echo "[1/3] Mengunduh model ${MODEL_NAME} (${FILE_NAME})..."
echo "      Sumber: ${HF_URL}"
curl -fL -C - --progress-bar -o "${TARGET_GGUF}" "${HF_URL}"

TMP_MODELFILE="$(mktemp)"
trap 'rm -f "${TMP_MODELFILE}"' EXIT
sed "s|^FROM .*|FROM ${TARGET_GGUF}|" "${MODELFILE_SRC}" > "${TMP_MODELFILE}"

echo ""
echo "[2/3] Mendaftarkan model '${MODEL_NAME}' ke Ollama..."
ollama create "${MODEL_NAME}" -f "${TMP_MODELFILE}"

echo ""
echo "[3/3] Selesai! Untuk membuka chat kapan saja, ketik: ollama run ${MODEL_NAME}"
echo "      Ketik '/bye' untuk keluar dari chat."
echo ""
exec ollama run "${MODEL_NAME}"
