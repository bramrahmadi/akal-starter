# Rekaman suara untuk voice cloning (Akal-Voice-ID)

Panduan singkat membuat profil suara, dari merekam sampai profil `.npy` tersimpan.
Naskahnya sama untuk semua pembicara; yang dibedakan hanya nama pembicara (`AKAL_SPEAKER`).

## 1. Rekam 4 naskah

```bash
cd voice
bash recording/record_voice.sh --list                  # lihat mikrofon (default: webcam C310 mono)
bash recording/record_voice.sh                         # pembicara default -> recording/samples/bram/
AKAL_SPEAKER=aluna bash recording/record_voice.sh      # pembicara lain  -> recording/samples/aluna/
bash recording/record_voice.sh --check                 # cek bram
AKAL_SPEAKER=aluna bash recording/record_voice.sh --check
```

Satu naskah satu berkas, disimpan di `recording/samples/<pembicara>/01..04-*.wav`.
Tekan Enter untuk mulai, lalu Ctrl+C begitu selesai membaca; skrip menghentikan perekam saja,
memotong hening awal/akhir, lalu lanjut ke naskah berikutnya.

Baca dengan tempo bicara biasa, jangan terlalu cepat, dan berhenti setelah kalimat terakhir.
Tiap naskah sekitar 16 sampai 18 detik pada kecepatan normal. Pokka hanya mengambil sampai
10 detik pidato aktif paling bersih dari tiap berkas, jadi satu take yang bersih lebih penting
daripada total durasi panjang.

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

Pakai `make_profile.py` (encode 10 detik pidato aktif, sama seperti `bram.npy`):

```bash
cd voice
.venv/bin/python recording/make_profile.py aluna recording/samples/aluna/01-sapaan.wav
# atau tanpa path:
.venv/bin/python recording/make_profile.py aluna --take 01-sapaan
```

`make_profile.py aluna ...` menyimpan `voice/voices/aluna.npy` (latent 125×32, ~15 KB).
Pakai berulang dengan `-v aluna`:

```bash
.venv/bin/python akal_voice_cli.py "Teks baru apa saja." -v aluna -o hasil.wav
```

Untuk pemakaian temp/seed penuh (CLI Akal membatasi temp ke 0.35 dan mengunci seed):

```bash
.venv/bin/pokka -o hasil.wav --temp 0.25 --seed 470 -l id -v voices/aluna.npy "Teks..."
```

Lewat Web UI: `bash run_voice.sh` lalu buka `http://localhost:8010`, unggah salah satu
berkas sampel. Profil lokal otomatis muncul di daftar suara.

## 3. Pilih take terbaik

Bandingkan beberapa take pada kalimat yang sama, lalu pilih dengan telinga (intonasi tanya,
tempo, kejernihan). Contoh dari profil Bram: take `03-ekonomi` dipilih pemilik suara karena
intonasi tanda tanya-nya paling jelas.

```bash
for t in 01-sapaan 02-angka 03-ekonomi 04-tanya; do
  .venv/bin/python recording/make_profile.py aluna --take $t
  cp voices/aluna.npy /tmp/aluna_$t.npy
done
# lalu synth kalimat uji dengan tiap npy, pilih yang paling mirip, simpan ulang:
.venv/bin/python recording/make_profile.py aluna --take 03-ekonomi
```

## Daftar naskah

| Berkas | Isi | Fungsi |
|---|---|---|
| `01-sapaan.txt` | pembuka santai, menyebut sedang merekam | kalimat sehari-hari, banyak vokal terbuka |
| `02-angka.txt` | ekonomi, "lima koma lima persen" | angka dan desimal, kalimat panjang |
| `03-ekonomi.txt` | PPN, paylater, gajian | kalimat majemuk, kata serapan |
| `04-tanya.txt` | antrean bank dengan seruan | intonasi bertanya dan seru, ritme cepat |

Semua naskah lolos `metrik.py --preset semiformal` (humanizer-indonesia versi 1.8.0):
rerata panjang kalimat di pita 13 sampai 17 kata, simpangan baku minimal 6,4, tanpa em dash.
Naskah netral gender: tidak ada kata seperti "saya laki-laki" atau sapaan bergender.

## Aturan singkat

- Pakai suara sendiri atau suara orang yang sudah memberi izin.
- Jangan pakai suara penyiar, aktor, atau tokoh publik tanpa izin tertulis.
- Profil `.npy` tidak berisi audio, hanya representasi suara. Berkasnya tetap pribadi.
