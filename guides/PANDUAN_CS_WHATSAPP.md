# Panduan Standar Akal-1B untuk CS WhatsApp (RAG + GOWA)

Panduan ini merangkum pola standar resmi untuk mengubah model ringan **Akal-1B** menjadi asisten **Customer Service (CS) WhatsApp** berbasis dokumen lokal (`.md`/`.txt`) tanpa GPU mahal dan tanpa *fine-tuning* ulang.

---

## 3 Standar Wajib CS untuk Model 1B (`Akal-1B`)

Model berukuran 1 miliar parameter sangat sensitif terhadap struktur prompt dan kualitas potongan dokumen (*chunks*). Agar respons CS akurat dan natural:

### 1. Gunakan *System Prompt* Positif (Hindari Larangan Negatif)
Model 1B mudah memicu *false refusal* (menolak menjawab meski datanya ada) jika diberi kalimat larangan seperti *"Jika tidak ada di dokumen, katakan tidak tahu"* atau *"Jangan pernah menyebut..."*.

**Standar Prompt Positif (`whatsapp-cs/bridge.py`):**
```text
Kamu adalah CS ramah dari {STORE_NAME}. Jawab pertanyaan pelanggan dalam Bahasa Indonesia yang jelas, ramah, dan langsung ke inti menggunakan informasi pada REFERENSI TOKO yang diberikan. Sebutkan nama produk beserta harganya jika pelanggan menanyakan produk atau jualan.
```

### 2. Ekspansi Sinonim Query Bahasa Sehari-hari (`whatsapp-cs/rag_cs.py`)
Pelanggan WhatsApp sering memakai kata non-baku seperti *"jualan apa?"*, *"tokonya dimana?"*, atau *"ongkir berapa?"*, sedangkan katalog biasanya memakai kata *"Daftar Produk"*, *"Alamat Kantor"*, atau *"Pengiriman"*.
Gunakan pemetaan sinonim ringan di `rag_cs.py` (`_SYNONYMS`) agar chunk yang tepat selalu masuk ke `top_k=4`.

### 3. *Post-Processing* Deterministik (`_clean_cs_reply`)
Daripada memaksa model 1B lewat larangan prompt, pangkas frasa pembuka robotik (*"Berdasarkan informasi di dalam referensi toko,"*, *"Menurut dokumen,"*) langsung di kode Python (`_clean_cs_reply`) agar balasan terasa seperti CS manusia (0 ms *overhead*).

---

## Cara Menjalankan Starter `whatsapp-cs/`

1. **Jalankan Akal-1B** (pilih salah satu):
   - **Via Ollama**:
     ```bash
     export LLM_CHAT_URL="http://127.0.0.1:11434/v1/chat/completions"
     export LLM_MODEL="akal-1b"
     ```
   - **Via `llama-server` (`llama.cpp`)**:
     ```bash
     llama-server -m akal-1b-v3-q4_k_m.gguf --host 127.0.0.1 --port 8085 -c 2048 -t 4
     ```

2. **Sesuaikan Data Toko** di `whatsapp-cs/knowledge/*.md` (katalog, harga, FAQ, alamat).

3. **Unduh Binary GOWA** ([`go-whatsapp-web-multidevice`](https://github.com/aldinokemal/go-whatsapp-web-multidevice/releases)) ke `whatsapp-cs/bin/gowa`, lalu jalankan:
   ```bash
   cd whatsapp-cs
   bash start.sh
   ```
   Buka `http://localhost:3001` untuk scan QR WhatsApp, lalu langsung tes kirim pesan!
