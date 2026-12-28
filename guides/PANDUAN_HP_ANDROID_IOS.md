# Panduan Menjalankan Model Akal di HP (Android & iPhone)

Ingin mencoba AI lokal **Akal** langsung di HP tanpa internet dan tanpa koding? Anda bisa menggunakan aplikasi gratis **PocketPal AI**.

---

## Langkah 1: Pasang Aplikasi PocketPal AI
- **Android**: Cari **PocketPal AI** di Google Play Store.
- **iPhone / iPad**: Cari **PocketPal AI** di Apple App Store.

---

## Langkah 2: Unduh Model Akal
1. Buka aplikasi **PocketPal AI**.
2. Buka menu **Models** (ikon kotak/tumpukan di pojok kiri atas atau menu samping).
3. Tekan tombol **+** (Tambah Model) → pilih **Add from Hugging Face**.
4. Pada kolom pencarian, ketik salah satu nama berikut:
   - Untuk HP RAM 2–4 GB: `akal-lm/Akal-Nano-270M-GGUF` (pilih file `akal-nano-270m-q4_k_m.gguf`, ~240 MB)
   - Untuk HP RAM 6 GB ke atas: `akal-lm/Akal-1B-GGUF` (pilih file `akal-1b-v3-q4_k_m.gguf`, ~768 MB)
5. Tekan tombol **Download** dan tunggu hingga selesai.

---

## Langkah 3: Mulai Chat Offline!
1. Setelah terunduh, tekan tombol **Load** di samping nama model.
2. Kembali ke halaman **Chat**, lalu langsung ketik pertanyaan Anda dalam Bahasa Indonesia!
3. Matikan Wi-Fi / paket data jika ingin membuktikan bahwa AI berjalan **100% offline** di prosesor HP Anda.

---

## Tips Agar Nyaman di HP
- Jika HP terasa agak hangat saat pemakaian lama, beri jeda sebentar atau gunakan **Akal-Nano-270M** untuk respon lebih ringan.
- Gunakan pertanyaan yang jelas dan singkat agar jawaban cepat keluar.

---

## Menambahkan System Prompt & Data Ringkas (Fitur Pals)

Ingin **Akal-1B** di HP memiliki gaya bahasa khusus atau memahami **data ringkas** milik Anda (misalnya jam buka toko, daftar harga, atau FAQ singkat)? Gunakan fitur **Pals** di PocketPal AI:

1. Buka menu **Pals** di PocketPal AI, lalu tekan **+** untuk membuat asisten baru.
2. Pilih model **Akal-1B** (`akal-1b-v3-q4_k_m.gguf`) sebagai model utamanya.
3. Pada pengaturan parameter (jika tersedia), atur:
   - **Temperature**: `0.2`
   - **Context Length**: `2048`
   - **Repeat Penalty**: `1.08`
4. Salin salah satu template **System Prompt** di bawah ini sesuai kebutuhan Anda.

### Template A: Asisten Harian Indonesia (Ramah & Jujur)
```text
Kamu adalah Akal, asisten AI berbahasa Indonesia yang ramah, ringkas, dan jujur. Jawablah pertanyaan dengan bahasa yang mudah dipahami. Jika kamu tidak yakin atau tidak tahu jawabannya, katakan dengan jujur.
```

### Template B: Asisten + Resource Data Ringkas (Contoh Toko / UMKM)
> **Catatan Ukuran Data:** Karena berjalan di memori HP (`2048` token), jaga agar data yang ditempel ke System Prompt tetap ringkas (**maksimal sekitar 300–800 kata**). Untuk dokumen PDF/SOP puluhan halaman, gunakan mode **Web RAG** di laptop/PC.

```text
Kamu adalah asisten layanan pelanggan Toko Berkah Nusantara. Jawablah pertanyaan pembeli dengan ramah HANYA berdasarkan data resmi berikut. Jika tidak ada di data, katakan dengan jujur bahwa informasi tersebut belum tersedia.

[DATA TOKO]
- Jam buka: Senin-Sabtu pukul 08.00 - 17.00 WIB.
- Pengiriman hari sama: Pembayaran terverifikasi sebelum pukul 15.00 WIB (J&T, SiCepat, JNE).
- Layanan COD: Tersedia untuk Jawa, Bali, dan kota besar Sumatera (maksimal belanja Rp 1.000.000).
- Syarat retur: Wajib video unboxing utuh tanpa jeda maksimal 2x24 jam setelah paket diterima.
- Rekening resmi: BCA 123-456-7890 atau Mandiri 098-765-4321 a.n. CV Berkah Retail Nusantara.
```

