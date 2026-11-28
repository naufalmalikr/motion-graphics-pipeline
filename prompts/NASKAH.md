# Prompt Naskah

Prompt untuk menghasilkan naskah explainer 60 detik. Ada dua target durasi:

| Film | Target kata | Hard fail | Dipakai untuk |
|---|---|---|---|
| **60 detik** (target sekarang) | **115–135 kata** | **>150 kata** | produksi baru |
| 40 detik (format lama) | 95–130 kata | — | film lama, jangan dipakai untuk produksi baru |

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

Template di bawah ditulis untuk **film 40 detik (format lama)**. Untuk film
60 detik, ganti target kata menjadi **115–135 kata** dan durasi jawaban menjadi
60 detik; aturan gaya tetap sama.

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
   bisa dijawab tuntas dalam durasi target (40 detik format lama, 60 detik
   produksi baru).

3. TULIS NASKAH 95-130 kata untuk film 40 detik, atau 115-135 kata untuk film
   60 detik. Struktur:
   - HOOK (1-2 kalimat): momen yang pernah dialami penonton. Sebut bunyinya
     kalau ada ("klik", "ngiiing", "tes"). Bukan judul, bukan sapaan.
   - SEBAB (2-3 kalimat): kenapa ini terjadi. Satu istilah teknis per kalimat,
     langsung dijelaskan.
   - MEKANISME (2-3 kalimat): bagaimana bagian-bagiannya bekerja. Sebut angka
     asli dan nama bagian asli.
   - AKIBAT (1 kalimat): hasil akhirnya.
   - LOOP (1 kalimat): harus bisa disambung mulus ke kalimat pertama.

ATURAN KERAS:
- Tanpa "hai guys", "jadi gini", "oke", "nah". Langsung.
- Tanpa kata "sangat", "sekali", "banget". Pakai angka.
- Tanpa kata "bedah" dan turunannya (dibedah, membedah, bedahwarna),
  tanpa nama brand. Pakai kata netral: dibongkar, dibuka, dijelaskan.
- Setiap istilah teknis dijelaskan di kalimat yang sama.
- Tidak ada ajakan follow/like di dalam naskah.
- Kata kerja aktif. Kalimat pendek (maks ~12 kata).

BALAS dengan format:

## FAKTA
| Fakta | Angka | Label | Sumber |
|---|---|---|---|
| ... | ... | RESMI/MEDIA/DIMODELKAN | ... |

## NASKAH
<naskah 95-130 kata untuk 40 detik atau 115-135 kata untuk 60 detik, satu paragraf>

## EJAAN TTS
```json
{
  "kata di naskah": "cara baca"
}
```

## CATATAN
- jumlah kata: <n> (target 95-130 untuk 40 detik; 115-135 untuk 60 detik)
- estimasi durasi: <n> detik
- istilah teknis yang dijelaskan: <list>
```

---

## Prompt validasi naskah (setelah dapat draft)

```
Kamu editor keras. Ini naskah video (template lama 40 detik; target sekarang
60 detik):

{naskah}

Periksa, dan balas dengan daftar pelanggaran SAJA (kalau tidak ada, tulis "bersih"):

1. Ada kata pengisi? (jadi, nah, oke, guys, sangat, banget)
2. Ada istilah teknis yang TIDAK dijelaskan di kalimat yang sama?
3. Ada kalimat > 15 kata?
4. Ada angka tanpa satuan?
5. Ada klaim tanpa sumber yang bisa dicek?
6. Berapa kata? (95-130 untuk 40 detik; 115-135 untuk 60 detik; hard fail >150)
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
- Bisa dijawab dalam 40-60 detik (sesuai durasi target)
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

- **Film 40 detik (format lama):** naskah 95-130 kata. Hitungan lama memakai
  asumsi 2,5-3 kata/detik, jadi 130 kata bisa menjadi sekitar 50 detik. Jangan
  memakai angka ini sebagai gate produksi baru.
- **Film 60 detik (target sekarang):** naskah **115-135 kata**; **hard fail
  >150 kata**. Estimasi kerja memakai pace 2,05 kata/detik + tail 0,4 detik,
  dan tetap harus diukur ulang dari audio/render sebenarnya.
- Kalau naskah sudah sesuai target tapi audionya terlalu panjang, kecepatan
  TTS-nya kurang. Naikkan `speaking_rate` ke 1.1 setelah dicek manusia.
- Simpan semua naskah yang pernah dibuat. Setelah 20 film, kamu bisa lihat
  pola mana yang performanya bagus.
