# Rekaman suara untuk voice cloning (Akal-Voice-ID)

Panduan singkat membuat profil suara sendiri, dari merekam sampai profil `.npy` tersimpan.

## 1. Rekam 4 naskah

```bash
cd voice
bash recording/record_voice.sh --list      # lihat mikrofon yang ada (default: webcam C310 mono)
bash recording/record_voice.sh             # rekam 01..04 ke recording/samples/
bash recording/record_voice.sh --check     # cek durasi dan level tiap berkas
```

Satu naskah satu berkas. Tekan Enter untuk mulai, lalu Ctrl+C begitu selesai membaca; skrip
menghentikan perekam saja, memotong hening, lalu lanjut menanyakan naskah berikutnya.
Baca dengan tempo bicara biasa, jangan terlalu cepat, dan berhenti setelah kalimat terakhir. Tiap naskah sekitar 16 sampai 18 detik pada kecepatan normal.
Pokka hanya mengambil sampai 10 detik pidato aktif paling bersih dari tiap berkas, jadi satu
take yang bersih lebih penting daripada total durasi panjang.

Aturan mikrofon yang menentukan hasil kloning:

- Jarak mulut ke mikrofon sekitar 15 sampai 20 cm, sedikit miring supaya tidak ada ledakan
  konsonan `p` dan `b`.
- Ruangan karpet, tirai, atau kamar tidur lebih baik daripada ruang kosong yang bergema.
- Matikan kipas atau AC kalau bisa. Kalau tidak bisa, pastikan besar suaranya tetap wajar.
- Jangan mengedit, memotong, atau memakai efek apa pun. Skrip sudah memotong hening awal
  dan akhir serta menyeragamkan ke 24 kHz mono.
- Kalau salah ucap, berhenti lalu rekam ulang berkas itu. Jangan menyambung dua take.

Kalau default mikrofon bukan yang diinginkan:

```bash
AKAL_MIC=alsa_input.pci-0000_00_1f.3.analog-stereo bash recording/record_voice.sh
```

## 2. Buat profil suara

```bash
cd voice
.venv/bin/python akal_voice_cli.py "Halo, apa kabar? Ini tes suara hasil kloning." \
  -v recording/samples/01-sapaan.wav --save-voice bram -o /tmp/tes_bram.wav
```

`--save-voice bram` menyimpan `voice/voices/bram.npy` (sekitar 8 KB). Setelah itu profil
dipakai berulang dengan `-v bram`:

```bash
.venv/bin/python akal_voice_cli.py "Teks baru apa saja." -v bram -o hasil.wav
```

CLI hanya menerima satu `-v` per panggilan, jadi pilih take yang paling bersih. Kalau
ingin menggabung beberapa take, itu belum ada di CLI ini dan harus lewat `pokka` langsung
(`tts.encode_voice()` menerima satu berkas audio).

Lewat Web UI: `bash run_voice.sh` lalu buka `http://localhost:8010`, unggah salah satu
berkas di panel unggah sampel untuk cloning. Profil lokal otomatis muncul di daftar suara.

## 3. Uji dengar

- Bandingkan hasilnya dengan rekaman asli di `recording/samples/`.
- Coba `--temp 0.55` sampai `0.75`. Lebih rendah lebih datar, lebih tinggi lebih bervariasi.
- Kalau suaranya terdengar seperti suara lain sama sekali, pakai berkas sampel lain, atau
  ulangi rekaman dengan ruangan lebih senyap.

## Daftar naskah

| Berkas | Isi | Fungsi |
|---|---|---|
| `01-sapaan.txt` | pembuka santai, menyebut sedang merekam | kalimat sehari-hari, banyak vokal terbuka |
| `02-angka.txt` | ekonomi, "lima koma lima persen" | angka dan desimal, kalimat panjang |
| `03-ekonomi.txt` | PPN, paylater, gajian | kalimat majemuk, kata serapan |
| `04-tanya.txt` | antrean bank dengan seruan | intonasi bertanya dan seru, ritme cepat |

Semua naskah lolos `metrik.py --preset semiformal` (humanizer-indonesia versi 1.8.0):
rerata panjang kalimat di pita 13 sampai 17 kata, simpangan baku minimal 6,4, tanpa em dash.

## Aturan singkat

- Pakai suara sendiri atau suara orang yang sudah memberi izin.
- Jangan pakai suara penyiar, aktor, atau tokoh publik tanpa izin tertulis.
- Profil `.npy` tidak berisi audio, hanya representasi suara. Berkasnya tetap pribadi.
