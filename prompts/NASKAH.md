# Prompt Naskah

Prompt untuk menghasilkan naskah 95-130 kata yang mengikuti pola Kita Bedah.

---

## Prompt riset + naskah (satu tembakan)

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
   bisa dijawab tuntas dalam 40 detik.

3. TULIS NASKAH 95-130 kata. Struktur:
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
- Setiap istilah teknis dijelaskan di kalimat yang sama.
- Tidak ada ajakan follow/like di dalam naskah.
- Kata kerja aktif. Kalimat pendek (maks ~12 kata).

BALAS dengan format:

## FAKTA
| Fakta | Angka | Label | Sumber |
|---|---|---|---|
| ... | ... | RESMI/MEDIA/DIMODELKAN | ... |

## NASKAH
<naskah 95-130 kata, satu paragraf>

## EJAAN TTS
```json
{
  "kata di naskah": "cara baca"
}
```

## CATATAN
- jumlah kata: <n>
- estimasi durasi: <n> detik
- istilah teknis yang dijelaskan: <list>
```

---

## Prompt validasi naskah (setelah dapat draft)

```
Kamu editor keras. Ini naskah video 40 detik:

{naskah}

Periksa, dan balas dengan daftar pelanggaran SAJA (kalau tidak ada, tulis "bersih"):

1. Ada kata pengisi? (jadi, nah, oke, guys, sangat, banget)
2. Ada istilah teknis yang TIDAK dijelaskan di kalimat yang sama?
3. Ada kalimat > 15 kata?
4. Ada angka tanpa satuan?
5. Ada klaim tanpa sumber yang bisa dicek?
6. Berapa kata? (harus 95-130)
7. Apakah kalimat terakhir bisa disambung ke kalimat pertama?

Format balasan:
- [nomor] kalimat bermasalah → perbaikan yang disarankan
```

---

## Prompt pemilihan topik (kalau belum ada ide)

```
Kamu produser konten edukasi. Usulkan 5 topik video "bedah benda" untuk
audiens Indonesia.

KRITERIA tiap topik:
- Benda yang ada di hampir semua rumah Indonesia
- Harganya di bawah Rp500 ribu (penonton merasa ini soal dirinya)
- Ada mekanisme internal yang menarik saat dibelah
- Bisa dijawab dalam 40 detik
- Ada satu angka mengejutkan yang bisa dicek

Untuk tiap topik, beri:
- Judul (bentuk pertanyaan, maks 8 kata)
- Pertanyaan inti (satu kalimat)
- 3 fakta kunci + label sumber
- Tingkat kesulitan model 3D (1-5, 1 = cuma 3 primitif)
- Skor potensi viral (1-10) + alasan singkat

Urutkan dari yang paling mudah dibuat tapi paling besar potensinya.

Balas sebagai tabel markdown.
```

Pilih yang **kesulitan 3D rendah tapi skor viral tinggi**. Film pertama
jangan yang rumit.

---

## Catatan

- Naskah 95-130 kata ≈ 40 detik pada kecepatan bicara normal (2,5-3 kata/detik
  untuk bahasa Indonesia).
- Kalau naskah 130 kata tapi audionya 50 detik, kecepatan TTS-nya kurang.
  Naikkan `speaking_rate` ke 1.1.
- Simpan semua naskah yang pernah dibuat. Setelah 20 film, kamu bisa lihat
  pola mana yang performanya bagus.
