# Panduan Praktis Implementasi RAG Offline dengan Model Akal

Panduan ini menjelaskan cara kerja **RAG (*Retrieval-Augmented Generation*)** menggunakan ekosistem **Model Akal** (`Akal-Embed-Indo` + `Akal-1B`), lengkap dengan skrip siap pakai yang bisa langsung dijalankan di laptop/PC Anda secara **100% offline**.

---

## Mengapa Menggunakan RAG?
`Akal-1B` adalah model ringan (1 miliar parameter) yang sangat hemat RAM. Agar jawabannya **akurat, faktual, dan tidak mengarang** untuk data spesifik milik Anda (SOP kantor, katalog UMKM, catatan kuliah, PDF kitab/buku, FAQ produk), Anda tidak perlu melakukan *fine-tuning* ulang—cukup gunakan **RAG**:

1. **Chunking**: Memecah dokumen (`.txt`, `.md`, `.pdf`) menjadi potongan teks kecil (~450 karakter dengan *overlap* 80 karakter).
2. **Embedding (`passage:`)**: Mengubah setiap potongan teks menjadi vektor 384-dimensi menggunakan `Akal-Embed-Indo`.
3. **Retrieval (`query:`)**: Saat pengguna bertanya, pertanyaan diubah menjadi vektor lalu dicari *top-k* potongan paling mirip menggunakan *cosine similarity*.
4. **Grounded Generation**: Potongan relevan disisipkan ke prompt `Akal-1B` dengan instruksi ketat: **jawab hanya dari konteks dokumen**.

> [!IMPORTANT]
> **Aturan Prefix Wajib `Akal-Embed-Indo`**:
> - Saat mengindeks potongan dokumen, awali teks dengan **`passage: `**
> - Saat meng-embed pertanyaan pengguna, awali teks dengan **`query: `**
> Prefix ini menjaga akurasi pencarian semantik Bahasa Indonesia tetap tinggi.

---

## Cara 1: Jalankan Instan dengan 1 Perintah (Web UI + RAG)

Masuk ke folder `web-rag` lalu jalankan skrip otomatis sesuai sistem operasi Anda:

**Linux / macOS:**
```bash
cd web-rag
bash run_rag.sh
```

**Windows (PowerShell):**
```powershell
cd web-rag
powershell -ExecutionPolicy Bypass -File run_rag.ps1
```

Skrip akan otomatis:
1. Membuat virtual environment `.venv` (jika belum ada).
2. Memasang dependensi dari `requirements.txt` (`llama-cpp-python`, `huggingface-hub`, `numpy`, `pypdf`).
3. Menjalankan server Web UI di **`http://localhost:8000`**.

---

## Cara 2: Jalankan Skrip Praktis RAG CLI (`rag_cli.py`)

Jika Anda ingin langsung mengetes RAG lewat terminal atau membaca banyak file sekaligus dalam satu folder:

**1. Pertanyaan langsung (one-shot):**
```bash
cd web-rag
python rag_cli.py --doc contoh_dokumen/panduan_umkm.txt --q "Berapa syarat garansi pengembalian barang?"
```

**2. Mode obrolan interaktif pada satu folder dokumen:**
```bash
python rag_cli.py --doc ./contoh_dokumen
```
Anda dapat menaruh file `.txt`, `.md`, atau `.pdf` ke dalam folder tersebut, lalu langsung bertanya di terminal. Ketik `exit` untuk keluar.

---

## Cuplikan Kode Inti RAG untuk Proyek Anda

Jika Anda ingin menanamkan logika RAG ke aplikasi Python Anda sendiri, berikut pola minimalnya (selengkapnya ada di `web-rag/rag_cli.py` dan `web-rag/app.py`):

```python
import numpy as np
from llama_cpp import Llama

# 1. Muat model embedding & chat
embedder = Llama(model_path="akal-embed-indo-q4_k_m.gguf", embedding=True, n_ctx=512)
llm = Llama(model_path="akal-1b-v3-q4_k_m.gguf", n_ctx=2048)

# 2. Index dokumen (gunakan prefix "passage: ")
chunks = ["Potongan teks 1...", "Potongan teks 2..."]
doc_vecs = np.array([embedder.embed(f"passage: {c}") for c in chunks], dtype=np.float32)
doc_vecs /= np.linalg.norm(doc_vecs, axis=1, keepdims=True)

# 3. Cari konteks (gunakan prefix "query: ")
question = "Apa isi aturan garansi?"
q_vec = np.array(embedder.embed(f"query: {question}"), dtype=np.float32)
q_vec /= np.linalg.norm(q_vec)

scores = doc_vecs @ q_vec
top_idx = np.argsort(scores)[::-1][:3]
context = "\n\n".join(chunks[i] for i in top_idx if scores[i] >= 0.35)

# 4. Generate jawaban terikat konteks
prompt = (
    "<start_of_turn>user\n"
    "Jawablah HANYA berdasarkan KONTEKS berikut. Jika tidak ada di konteks, katakan tidak ditemukan.\n\n"
    f"KONTEKS:\n{context}\n\nPERTANYAAN: {question}<end_of_turn>\n"
    "<start_of_turn>model\n"
)
res = llm(prompt, max_tokens=256, temperature=0.1, stop=["<end_of_turn>"])
print(res["choices"][0]["text"].strip())
```

---

## Tips Best Practice agar Akurat
- **Gunakan `temperature` rendah (`0.1`–`0.2`)** saat RAG agar model patuh pada fakta dokumen.
- **Pasang ambang kemiripan (`min_score = 0.35`)** agar potongan yang tidak relevan tidak ikut masuk ke prompt.
- **Jaga ukuran `chunk_size` di `400–500` karakter** dengan `overlap` `80` karakter agar konteks kalimat tidak terpotong di tengah.
