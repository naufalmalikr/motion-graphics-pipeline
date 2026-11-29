# Prompt Analisa Referensi

Prompt untuk membahas video referensi menjadi **angka dan grammar format**,
lalu memutuskan apa yang layak ditiru secara struktur. Bukan untuk menyalin
isi.

Referensi bisa video sendiri (mis. potongan film yang sudah ada) atau video pihak
ketiga. Untuk pihak ketiga, aturan lisensi di bawah wajib dibaca lebih dulu.

---

## Aturan keras

1. **Yang diambil hanya grammar/format.** Contoh: urutan hook, jumlah beat,
   durasi per bab, pace, pola caption, palet warna, jenis transisi, irama cut,
   cara loop. Bukan kalimat, judul, footage, musik, karakter, atau fakta.
2. **Jangan salin teks apa pun.** Jangan menyalin kalimat narasi, caption,
   headline, angka, nama merek, atau lelucon dari referensi ke naskah.
   Tulis ulang dari nol dengan topik sendiri.
3. **Jangan pakai footage/audio referensi.** Tidak ada unduh ulang, potong,
   tempel, atau reupload. File referensi tidak masuk repo.
4. **Fakta dicek ulang.** Fakta yang terlihat di referensi bukan sumber.
   Setiap angka yang akan dipakai wajib dilacak ke sumber primer dan diberi
   label repo: **RESMI / MEDIA / DIMODELKAN**. Kalau tidak bisa dicek, jangan
   dipakai di naskah.
5. **AI tidak bisa mendengar dan tidak bisa menonton.** Yang boleh diklaim:
   angka dari tool dan isi still frame. Yang tidak boleh: "pace-nya enak",
   "musiknya bikin tegang", "transisinya halus". Itu tugas manusia.
6. **Bedakan bukti.** Setiap baris di dokumen diberi status:
   `TERUKUR` (ada angka + alat), `TERLIHAT` (terbaca di contact sheet/still),
   `DUGAAN` (hipotesis, belum dicek), `BELUM` (tidak diperiksa).
7. **Jangan mengarang angka.** Kalau tool tidak dijalankan, tulis
   "belum diukur". Kalau OCR tidak ada, tulis "OCR tidak tersedia".
8. **Referensi bukan target produksi.** Video 8 detik bukan film 60 detik.
   Catat perbedaan durasi/konteks sebelum menyimpulkan struktur.

---

## Alat

Semua angka berasal dari `scripts/ref_teardown.py`. Output ditulis ke folder
kerja di luar repo (mis. `/tmp/opencode/ref-<slug>/`); jangan commit video,
frame, atau hasil OCR.

```bash
# 1. Ringkasan teknis + duplikasi frame
.venv/bin/python scripts/ref_teardown.py probe REF.mp4 --json > OUT/probe.json

# 2. Contact sheet berlabel waktu (baca still, bukan menonton)
.venv/bin/python scripts/ref_teardown.py sheets REF.mp4 OUT/sheets --fps 1

# 3. Band caption + OCR opsional (kalau pytesseract/tesseract ada)
.venv/bin/python scripts/ref_teardown.py captions REF.mp4 OUT/captions \
    --top 1300 --height 500 --fps 2

# 4. Pace dari ocr.json, atau dari transkrip + durasi
.venv/bin/python scripts/ref_teardown.py pace OUT/captions/ocr.json
.venv/bin/python scripts/ref_teardown.py pace transkrip.txt --video REF.mp4

# 5. Gerak: 60 frame merata, diff, freeze
.venv/bin/python scripts/ref_teardown.py motion REF.mp4 --json > OUT/motion.json

# 6. Audio: loudness, true peak, silence, RMS, segmen energi
.venv/bin/python scripts/ref_teardown.py audio REF.mp4 --json > OUT/audio.json

# 7. Semua sekaligus (captions opsional)
.venv/bin/python scripts/ref_teardown.py all REF.mp4 OUT \
    --captions --top 1300 --height 500
```

Kalau OCR tidak terpasang, crop caption tetap disimpan. Jangan gagal; pakai
transkrip manual atau mesin (whisper) dan tandai bahwa transkrip belum
diverifikasi telinga manusia.

---

## Prompt

```
Kamu analis format video pendek vertikal. Tugasmu membahas REFERENSI dan
menghasilkan dokumen analisa terukur untuk produksi BARU. Kamu tidak menilai
rasa, tidak mendengar audio, dan tidak menonton video.

INPUT
- Video: {path_video}
- Hasil tool: {folder_hasil}
  probe.json, motion.json, audio.json, sheets/sheet-*.jpg,
  captions/caption-*.png, captions/ocr.json (kalau ada)
- Transkrip (kalau ada): {path_transkrip}
- Durasi target produksi baru: {durasi_target}
- Batasan produksi: {batasan}

ATURAN
1. Ambil grammar/format saja: hook, urutan beat, pace, pola caption, warna,
   komposisi, jenis transisi, loop. JANGAN salin kalimat, footage, musik,
   fakta, angka, nama merek, atau karakter.
2. Fakta yang tampak di referensi BUKAN sumber. Tandai sebagai "perlu dicek";
   fakta final wajib punya sumber primer dan label RESMI/MEDIA/DIMODELKAN.
3. Setiap angka harus dari tool. Sertakan nama alat dan nilai. Tanpa alat,
   tulis "belum diukur". Jangan menebak angka.
4. Tandai status tiap temuan: TERUKUR / TERLIHAT / DUGAAN / BELUM.
5. Sebutkan batasan: video pendek bukan film penuh; OCR bisa salah;
   contact sheet hanya cuplikan; audio tidak didengar; gerak bukan rasa.
6. Pisahkan "yang diambil" dan "yang tidak diambil". Untuk tiap yang diambil,
   tulis adaptasi konkretnya di pipeline ini (tanpa mengubah arsitektur).
7. Jangan menyimpulkan kualitas ("bagus", "enak", "efektif"). Tulis bukti.

LANGKAH
1. Baca probe.json. Catat durasi, resolusi, fps, frame, codec, bitrate,
   audio, duplikasi/fps efektif.
2. Baca sheet berurutan. Catat perubahan visual per detik: subjek, ukuran
   shot, teks baru, warna, cut. Jangan mengarang yang tidak terlihat.
3. Baca crop caption. Catat posisi band, tinggi, gaya huruf, warna, pola
   highlight, kecepatan ganti. Kalau ada ocr.json, pakai teksnya dengan
   catatan OCR bisa salah.
4. Baca motion.json. Catat median/p95/max, waktu gerak besar, freeze.
   Gunakan untuk mengonfirmasi cut/zoom, bukan untuk menilai rasa.
5. Baca audio.json. Catat LUFS, true peak, silence, RMS, onset, segmen.
   Catat kalau true peak melewati batas repo (<= -1.5 dBTP).
6. Baca pace (ocr.json atau transkrip). Catat kata/detik, kata/kalimat,
   jeda. Kalau hanya transkrip, sebut jeda audio sebagai proksi.
7. Susun struktur beat dari bukti: waktu, durasi, fungsi, bukti, status.
8. Tulis grammar yang diambil dan yang ditolak, lalu rencana adaptasi.

BALAS dengan template di bawah. Jangan menambah bagian "penilaian rasa".
```

---

## Template output

```markdown
# Analisa Referensi — <slug>

Status: DRAF | FINAL
Video: <path/namun jangan commit file>
Durasi referensi: <x,xx> s | Target produksi: <y> s
Dianalisa: <tanggal> | Alat: ref_teardown.py

## 1. Identitas & izin

- Sumber: <milik sendiri / pihak ketiga + tautan>
- Lisensi/izin: <jelas; untuk pihak ketiga: analisa saja, tidak reupload>
- File referensi disimpan di: <folder luar repo, tidak di-commit>

## 2. Angka terukur

| Item | Nilai | Alat | Status |
|---|---|---|---|
| Durasi | ... s | ffprobe (probe) | TERUKUR |
| Resolusi / rasio | ... | ffprobe (probe) | TERUKUR |
| fps / frame | ... | ffprobe (probe) | TERUKUR |
| Codec / bitrate | ... | ffprobe (probe) | TERUKUR |
| Audio | ... | ffprobe (probe) | TERUKUR |
| Duplikasi frame | ... | probe (160x284, hash) | TERUKUR |
| Loudness | ... LUFS | ffmpeg ebur128 | TERUKUR |
| True peak | ... dBTP | ffmpeg ebur128 | TERUKUR |
| Silence | ... segmen / ... s | silencedetect | TERUKUR |
| Gerak median / p95 | ... / ... | motion 60 frame | TERUKUR |
| Freeze > 3 frame | ... | motion | TERUKUR |
| Caption strip | ... file @ ... fps | captions | TERUKUR |
| Kata / detik | ... | pace | TERUKUR/ESTIMASI |

## 3. Struktur beat

| Waktu | Durasi | Fungsi | Bukti | Status |
|---|---|---|---|---|
| 0,00–... | ... | hook | sheet + motion | TERLIHAT |
| ... | ... | ... | ... | ... |

## 4. Bahasa visual (dari still)

- Rasio & komposisi: <...>
- Palet: <...>
- Tipografi/headline: <...>
- Label/bab: <...>
- Transisi/cut: <...>
- Caption: <posisi band, bentuk, warna, highlight>
- Catatan: semua dari still, bukan dari menonton gerak.

## 5. Caption & teks

- Band crop: top ... px, tinggi ... px (....%–....% tinggi frame)
- Gaya: <...>
- Kecepatan ganti: <...>
- OCR: <tersedia/tidak; bahasa; jumlah kata; catatan salah baca>
- Posisi vs aturan repo: <apakah masuk top 10%/bottom 20%? jangan klaim aman>

## 6. Pace & audio

- Kata/detik: ... (... kata/menit)
- Kata per kalimat: rata-rata ..., maks ...
- Jeda: <metode> ... segmen, total ... s
- Onset/segmen energi: <...>
- Catatan: angka mesin; pace yang dirasa belum dinilai.

## 7. Grammar yang diambil

| Elemen | Di referensi | Adaptasi di produksi | Status |
|---|---|---|---|
| Hook | ... | ... | ... |
| Beat | ... | ... | ... |
| Caption | ... | ... | ... |
| Warna | ... | ... | ... |
| Loop | ... | ... | ... |

## 8. Yang tidak diambil

- Kalimat/fakta/angka: <...>
- Footage/musik/karakter: <...>
- Posisi/ukuran yang melanggar aturan repo: <...>
- Durasi/format yang tidak cocok: <...>

## 9. Batasan & belum diverifikasi

- [ ] Manusia sudah menonton utuh (untuk pace/rasa/loop).
- [ ] Manusia sudah mendengar narasi (ejaan/jeda).
- [ ] OCR/transkrip sudah dikoreksi.
- [ ] Fakta sudah dicek ke sumber primer.
- Catatan alat: <...>

## 10. Rencana adaptasi

1. <satu perubahan konkret, terukur>
2. <...>
3. <...>
```

---

## Checklist sebelum dokumen dipakai

- [ ] Tidak ada kalimat/footage/fakta referensi yang disalin.
- [ ] Semua angka punya alat dan satuan.
- [ ] Setiap temuan punya status TERUKUR / TERLIHAT / DUGAAN / BELUM.
- [ ] Batasan ditulis, bukan disembunyikan.
- [ ] True peak dan loudness dibandingkan dengan batas repo.
- [ ] Fakta calon naskah sudah dicek ulang ke sumber primer.
- [ ] Manusia sudah menonton/mendengar sebelum keputusan produksi.
