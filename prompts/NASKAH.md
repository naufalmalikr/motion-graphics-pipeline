# Prompt Naskah

Prompt untuk menghasilkan naskah explainer 60 detik.

| Film | Target kata | Hard fail |
|---|---|---|
| **60 detik** | **150–158 kata** | **>165 kata** |

## Cek cepat sebelum TTS

Jalankan dari root repo:

```bash
python scripts/cek_naskah.py --production production/<slug>
python scripts/cek_naskah.py --production production/<slug> --strict   # produksi baru
python scripts/cek_naskah.py --production production/<slug> --legacy   # hanya film lama
```

`--strict` menggagalkan CTA, pembuka bukan hook, dan angka bersatuan yang tidak
ada di `fakta.md`. `--legacy` hanya untuk produksi lama saat migrasi; output-nya
menyatakan bahwa gate dilonggarkan. Script ini tidak menilai loop; loop dicek
manusia di Gate 4. Angka durasi di script adalah **estimasi** kata/pace, bukan
hasil render.

---

## Prompt riset + naskah (satu tembakan)

Target: **film 60 detik, 150–158 kata**. Pace target ~154 WPM (edge-tts
`--rate +15%`).

```
Kamu penulis naskah video pendek edukasi berbahasa Indonesia. Gaya: padat,
konkret, tanpa basa-basi. Audiens: orang awam yang penasaran "kok bisa?".

TOPIK: {topik}

TUGAS:

1. RISET. Cari fakta teknis tentang topik ini. Untuk tiap angka, tentukan
   sumbernya dan beri label:
   - RESMI: buku manual, datasheet, standar (SNI, IEC), brosur pabrikan
   - MEDIA: artikel, review, video (kurang kredibel)
   - DIMODELKAN: perhitunganmu sendiri (TIDAK boleh ditulis sebagai fakta di layar)

2. PILIH SATU PERTANYAAN. Bukan "segala hal tentang X". Satu pertanyaan yang
   bisa dijawab tuntas dalam 60 detik.

3. TULIS NASKAH 150-158 kata untuk film 60 detik. Struktur:
   - HOOK (1-2 kalimat, maksimal 8 kata pertama): pilih satu dari
     (a) pertanyaan "kok bisa / kenapa / gimana caranya" tentang benda konkret,
     (b) pengalaman yang pernah dialami penonton, (c) "bayangkan jika ...".
     Bukan judul, bukan sapaan.
   - SEBAB (2-3 kalimat): kenapa ini terjadi. Satu istilah teknis per kalimat,
     langsung dijelaskan.
   - MEKANISME (2-3 kalimat): bagaimana bagian-bagiannya bekerja. Sebut nama
     bagian asli dan angka asli kalau ada.
   - AKIBAT (1 kalimat): hasil akhirnya.
   - LOOP (1 kalimat): reframe "bukan X, tapi Y", lalu kaitkan ke objek di
     hook. Harus bisa disambung mulus ke kalimat pertama.

GAYA:
- Satu objek, satu mekanisme. Jangan membuat daftar fakta.
- Ritme pendek-panjang: setiap 2-3 kalimat penjelas, sisipkan satu kalimat
  pendek (<=8 kata). Kalimat penjelas umumnya 10-15 kata, maksimal 18 kata.
- Kata sambung sebab-akibat: karena, ketika/saat, sehingga, tapi.
- Nama bagian asli lebih penting daripada angka. Maksimal 1-2 angka per
  naskah, dan hanya kalau angka itu mengejutkan atau menjelaskan skala.
- Tone impersonal, percaya diri. Tanpa "sangat", "banget", "sekali".

ATURAN KERAS:
- Tanpa "hai guys", "jadi gini", "oke", "nah". Langsung.
- Tanpa kata "bedah" dan turunannya (dibedah, membedah, bedahwarna),
  tanpa nama brand. Pakai kata netral: dibongkar, dibuka, dijelaskan.
- Setiap istilah teknis dijelaskan di kalimat yang sama.
- Tidak ada ajakan follow/like di dalam naskah.
- Kata kerja aktif, kalimat utuh.

BALAS dengan format:

## FAKTA
| Fakta | Angka | Label | Sumber |
|---|---|---|---|
| ... | ... | RESMI/MEDIA/DIMODELKAN | ... |

## NASKAH
<naskah 150-158 kata untuk 60 detik, satu paragraf>

## EJAAN TTS
```json
{
  "kata di naskah": "cara baca"
}
```

## CATATAN
- jumlah kata: <n> (target 150-158 untuk 60 detik)
- estimasi durasi: <n> detik
- istilah teknis yang dijelaskan: <list>
```

---

## Prompt validasi naskah (setelah dapat draft)

```
Kamu editor keras. Ini naskah video 60 detik:

{naskah}

Periksa, dan balas dengan daftar pelanggaran SAJA (kalau tidak ada, tulis "bersih"):

1. Ada kata pengisi? (jadi gini, nah, oke, guys, sangat, banget, sekali)
2. Ada istilah teknis yang TIDAK dijelaskan di kalimat yang sama?
3. Ada kalimat > 18 kata?
4. Ada angka tanpa satuan?
5. Ada klaim tanpa sumber yang bisa dicek?
6. Berapa kata? (150-158 untuk 60 detik; hard fail >165)
7. Apakah kalimat terakhir bisa disambung ke kalimat pertama?

Format balasan:
- [nomor] kalimat bermasalah → perbaikan yang disarankan
```

---

## Prompt pemilihan topik (kalau belum ada ide)

```
Kamu produser konten edukasi. Usulkan 5 topik video "how it works" untuk
audiens Indonesia.

KRITERIA tiap topik:
- Benda yang ada di hampir semua rumah Indonesia
- Harganya di bawah Rp500 ribu (penonton merasa ini soal dirinya)
- Ada mekanisme internal yang menarik saat dibongkar
- Bisa dijawab dalam 60 detik
- Ada satu angka mengejutkan yang bisa dicek

Untuk tiap topik, beri:
- Judul (bentuk pertanyaan, maks 8 kata)
- Pertanyaan inti (satu kalimat)
- 3 fakta kunci + label sumber
- Tingkat kesulitan model 3D (1-5, 1 = model open source sederhana sudah ada)
- Skor potensi viral (1-10) + alasan singkat

Urutkan dari yang paling mudah dibuat tapi paling besar potensinya.

Balas sebagai tabel markdown.
```

Pilih yang **kesulitan 3D rendah tapi skor viral tinggi**. Film pertama
jangan yang rumit.

### Kalau sudah ada data tayang

Kalau `production/*/kinerja.md` ada, jalankan dulu:

```bash
python scripts/kinerja.py
```

Pakai ranking **retensi** dan **average watch** sebagai masukan: bandingkan
film pada umur tayang yang sama, bukan angka absolut. Topik yang polanya mirip
dengan film beretensi tinggi boleh diprioritaskan; topik yang mirip film
beretensi rendah jangan diulang tanpa alasan baru. Data ini masukan, bukan
jaminan — jangan menjanjikan views di naskah atau caption.

---

## Catatan

- **Film 60 detik:** naskah **150-158 kata**; **hard fail >165 kata**. Estimasi
  kerja memakai pace **2,57 kata/detik** (154 WPM) + tail 0,4 detik, dan tetap
  harus diukur ulang dari audio/render sebenarnya.
- Pace 154 WPM diukur dari edge-tts `id-ID-ArdiNeural --rate +15%`: 150 kata
  menjadi 58,34 detik. Kalau audionya masih terlalu panjang, cek dulu jumlah
  kata dan `ejaan.json`; jangan langsung menaikkan tempo. Kalau terlalu
  pendek, turunkan `--rate` ke +10% setelah dicek manusia.
- Simpan semua naskah yang pernah dibuat. Setelah 20 film, kamu bisa lihat
  pola mana yang performanya bagus.
