# Panduan Menjalankan Model Akal di Laptop (Tanpa Terminal)

Jika Anda tidak ingin menyentuh Terminal/Command Prompt sama sekali, gunakan aplikasi desktop gratis seperti **LM Studio** atau **Jan.ai**.

---

## Opsi A: Menggunakan LM Studio (Windows / macOS / Linux)

1. Unduh dan pasang **LM Studio** dari [lmstudio.ai](https://lmstudio.ai).
2. Buka LM Studio, lalu klik ikon **Kaca Pembesar (Discover / Search)** di sidebar kiri.
3. Ketik **`akal-lm`** di kotak pencarian:
   - Pilih **`akal-lm/Akal-1B-GGUF`** untuk penggunaan umum.
   - Pilih **`akal-lm/Akal-Islamic-1B`** untuk tanya-jawab dasar keislaman.
4. Di panel kanan, pilih file **`akal-1b-v3-q4_k_m.gguf`** (~768 MB), lalu klik **Download**.
5. Setelah selesai, pindah ke tab **Chat** (ikon gelembung pesan di kiri), klik **Select a model to load** di bagian atas, pilih **Akal-1B**, dan mulai mengobrol!

---

## Opsi B: Menggunakan Jan.ai (Open Source)

1. Unduh dan pasang **Jan** dari [jan.ai](https://jan.ai).
2. Buka menu **Hub** → ketik URL model Hugging Face:
   `https://huggingface.co/akal-lm/Akal-1B-GGUF`
3. Unduh varian `Q4_K_M`, lalu klik **Start** untuk mulai chat secara lokal.

---

## Rekomendasi Pengaturan (Jika Diminta)
- **Temperature**: `0.2` – `0.3` (agar jawaban tetap fokus dan tidak mengarang).
- **Context Length**: `2048`.
- **Threads**: Setengah dari jumlah thread CPU Anda (misalnya `4` pada laptop Core i5/i7 standar).
