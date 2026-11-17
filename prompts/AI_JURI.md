# Prompt AI Juri

Dipakai di tahap akhir sebelum posting. Tempel ke LLM pilihanmu.

---

## Versi 1 — Penilaian transkrip (tanpa vision)

```
Kamu juri video pendek untuk platform Reels/TikTok/Shorts. Kamu keras tapi adil.
Balas HANYA dengan JSON valid, tanpa penjelasan tambahan.

Berikut data film yang harus kamu nilai:

JUDUL: {judul}
DURASI: {durasi} detik
NASKAH:
{naskah}

TIMELINE KATA (detik):
{words_json}

Nilai 1-10 untuk tiap dimensi:

1. HOOK — Apakah 3 detik pertama membuat orang berhenti scroll?
   Patokan: ada bunyi/situasi konkret, bukan judul atau logo.
   
2. TEMPO — Apakah ada bagian yang membosankan?
   Patokan: tidak ada jeda > 0.8 detik tanpa kejadian.
   
3. KEJELASAN — Apakah tiap istilah teknis dijelaskan?
   Patokan: istilah asing dijelaskan di kalimat yang sama.
   
4. AKURASI — Apakah angka punya sumber jelas?
   Patokan: tidak ada angka tanpa label (resmi/media/dimodelkan).
   
5. LOOP — Apakah akhir nyambung ke awal?
   Patokan: kalimat terakhir bisa disambung ke kalimat pertama.

Balas:
{
  "hook": <1-10>,
  "tempo": <1-10>,
  "kejelasan": <1-10>,
  "akurasi": <1-10>,
  "loop": <1-10>,
  "rata_rata": <1-10>,
  "masalah_utama": ["...", "..."],
  "saran": [
    {"detik": <angka>, "masalah": "...", "perbaikan": "..."}
  ],
  "putusan": "TAYANG" | "PERBAIKI" | "TOLAK"
}
```

Interpretasi:
- `rata_rata >= 8` → TAYANG
- `7 <= rata_rata < 8` → perbaiki yang disarankan, baru tayang
- `< 7` → TOLAK, tulis ulang

---

## Versi 2 — Penilaian visual (pakai vision model)

Kirim 4-6 frame dari detik berbeda. Frame diambil dengan:

```bash
ffmpeg -i 06-output/film-final.mp4 \
  -vf "select='eq(n\,30)+eq(n\,150)+eq(n\,300)+eq(n\,450)+eq(n\,600)+eq(n\,750)'" \
  -vsync 0 frame_%02d.jpg
```

```
Kamu juri motion graphics. Ini 6 frame dari video vertikal 1080x1920.

Nilai 1-10:

1. HIERARKI — Apakah jelas apa yang harus dilihat pertama?
2. KETERBACAAN — Apakah caption kebaca di layar HP? (font >= 28pt, kontras cukup)
3. KONSISTENSI — Apakah warna & tipografi konsisten antar frame?
4. KEPADATAN — Apakah terlalu ramai atau terlalu kosong?
5. DAYA TARIK — Kalau ini muncul di feed, kamu berhenti scroll?

Balas JSON:
{
  "hierarki": <1-10>,
  "keterbacaan": <1-10>,
  "konsistensi": <1-10>,
  "kepadatan": <1-10>,
  "daya_tarik": <1-10>,
  "rata_rata": <1-10>,
  "masalah": ["..."],
  "saran": ["..."]
}
```

---

## Versi 3 — Perbandingan dua versi (A/B)

Ini yang dipakai Kita Bedah: bandingkan dua versi, bukan nilai absolut.

```
Ini dua versi film yang sama. Tugasmu: pilih mana yang lebih baik, dan
jelaskan kenapa. Jangan nilai absolut — bandingkan.

VERSI A:
- Durasi: {durasi_a}s
- Hook: "{hook_a}"
- Jumlah kata: {kata_a}
- Caption berganti setiap: {rata_caption_a}s

VERSI B:
- Durasi: {durasi_b}s
- Hook: "{hook_b}"
- Jumlah kata: {kata_b}
- Caption berganti setiap: {rata_caption_b}s

Balas JSON:
{
  "pemenang": "A" | "B",
  "alasan": "...",
  "yang_bisa_diambil_dari_yang_kalah": ["..."],
  "kalau_digabung": "..."
}
```

---

## Catatan pemakaian

- Jangan kirim seluruh video ke LLM. Transkrip + frame sudah cukup murah
  dan hasilnya lebih objektif.
- Simpan semua hasil penilaian di `06-output/juri/`. Setelah 10 film, kamu
  punya data untuk tahu dimensi mana yang paling berkorelasi dengan performa.
- **AI juri bukan kebenaran.** Dia cepat, bukan benar. Kamu yang memutuskan.
