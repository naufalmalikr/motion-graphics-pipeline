# Prompt AI Juri

Dipakai di tahap akhir sebelum posting. Tempel ke LLM pilihanmu.

Pilih versi sesuai tahap:

| Versi | Dipakai untuk | Keluaran |
|---|---|---|
| **1** — transkrip | cek cepat tanpa vision, sebelum render mahal | skor 5 dimensi |
| **2** — visual | cek frame/contact sheet setelah render | skor 5 dimensi visual |
| **3** — A/B | bandingkan dua versi film yang sama | pemenang + alasan |
| **4** — rubrik 6+5 | **default penilaian final** sebelum posting | 6 konten + 5 teknis + putusan |

Versi 1–3 tetap dipakai untuk tahap cepat dan pembanding. Untuk keputusan
tayang final, pakai **Versi 4**; jangan menilai ulang dengan Versi 1 kecuali
sebagai pembanding.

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

Yang dipakai pipeline ini: bandingkan dua versi, bukan nilai absolut.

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

## Versi 4 — Rubrik 6 konten + 5 teknis (default penilaian final)

Ini rubrik untuk keputusan tayang final. Versi 1–3 tetap dipakai untuk cek
cepat dan pembanding, tetapi angka final di `report.md` memakai rubrik ini.
Juri menilai dari data yang dikirim, bukan dari menonton video.

Data yang dikirim (path relatif terhadap `production/<slug>/`):

| Placeholder | Sumber | Wajib |
|---|---|---|
| `{judul}` | judul film | ya |
| `{durasi}` | durasi final dari `ffprobe` | ya |
| `{naskah}` | `01-research/narration.txt` | ya |
| `{words_json}` | `04-audio/words.json` | ya |
| `{labels_json}` | `01-research/labels.json` (label + detik) | opsional |
| `{fakta_md}` | `01-research/facts.md` | ya, untuk akurasi |
| `{contact_sheet}` | `06-output/qa/contact-sheet.jpg` + `caption-crops.jpg` | opsional |

Kalau contact sheet tidak ada, detail visual tidak boleh dikarang: tulis
keterbatasan di `masalah` dan pakai skor konservatif.

```
Kamu juri video pendek untuk platform Reels/TikTok/Shorts. Kamu keras tapi adil.
Balas HANYA dengan JSON valid, tanpa penjelasan tambahan dan tanpa markdown.
Tulis isi "masalah" dan "saran" dalam Bahasa Indonesia.

Kamu tidak bisa mendengar audio dan tidak bisa menonton video. Nilai hanya dari
data yang diberikan. Kalau data untuk sebuah dimensi tidak ada, tulis
keterbatasannya di "masalah" dan jangan mengarang skor. Untuk dimensi yang
tidak punya bukti sama sekali, isi 5 sebagai penanda "tidak dinilai" (bukan
skor penilaian), sebutkan di "masalah", dan jangan anggap dimensi itu lolos.
Skor "visual" hanya boleh berasal dari contact sheet/crops.

DATA FILM

JUDUL: {judul}
DURASI: {durasi} detik
NASKAH:
{naskah}

TIMELINE KATA (detik, dari words.json):
{words_json}

LABEL + WAKTU (opsional, dari labels.json; tulis "-" kalau tidak ada):
{labels_json}

FAKTA (dari facts.md, dasar cek akurasi):
{fakta_md}

CONTACT SHEET / CROPS (opsional; path atau lampiran; tulis "-" kalau tidak ada):
{contact_sheet}

RUBRIK KONTEN — nilai 1-10 untuk tiap dimensi

1. hook — 3 detik pertama punya situasi + bunyi, bukan judul/logo.
   Definisi: penonton langsung tahu ini soal apa, dan ada kejadian/bunyi.
   Patokan: situasi konkret muncul sebelum detik 3; tidak ada frame judul/logo.

2. satu_pertanyaan — satu pertanyaan dijawab tuntas; tidak ada cerita sampingan.
   Definisi: seluruh film melayani satu pertanyaan, tanpa topik baru yang
   menggantung.
   Patokan: tiap segmen bisa ditunjuk bagian mana dari pertanyaan utama yang
   dijawab.

3. narator — satu suara, satu rekaman; tidak ada sambungan per kalimat.
   Definisi: narasi direkam sekali dengan satu suara dan mengalir wajar.
   Patokan: tidak ada pergantian suara, intonasi patah, atau jeda tempelan
   antar kalimat.

4. kepadatan — angka asli, nama bagian asli, istilah dijelaskan di kalimat yang
   sama.
   Definisi: tiap detik membawa informasi spesifik, bukan kalimat umum.
   Patokan: tidak ada "banyak/beberapa/sesuatu" kalau angka atau nama asli
   tersedia; istilah teknis dijelaskan saat muncul.

5. gambar_mengikuti_kata — label muncul saat kata diucapkan; narasi tidak
   menunggu gambar.
   Definisi: visual adalah terjemahan langsung dari kata yang sedang diucapkan.
   Patokan: label muncul ±0,3 detik dari kata acuan; narasi tidak berhenti
   menunggu animasi.

6. keterkaitan — benda murah yang ada di rumah biasa; penonton merasa ini soal
   dirinya.
   Definisi: contoh memakai objek sehari-hari yang bisa dia pegang, bukan
   laboratorium.
   Patokan: objek ada di rumah/kantor biasa dan ada kalimat yang mengaitkannya
   ke pengalaman penonton.

RUBRIK TEKNIS — nilai 1-10 untuk tiap dimensi

1. tempo — tidak ada bagian yang membosankan.
   Patokan: tidak ada jeda >0,8 detik tanpa kejadian; pace 5,3-5,8 suku
   kata/detik (~154 WPM).
2. kejelasan — tiap istilah teknis dijelaskan dan caption kebaca.
   Patokan: istilah asing dijelaskan di kalimat yang sama; caption >=28pt dan
   kalimat <=18 kata.
3. akurasi — angka punya sumber jelas.
   Patokan: tiap angka ada di facts.md dan berlabel RESMI/MEDIA/DIMODELKAN.
4. loop — akhir nyambung ke awal.
   Patokan: kalimat terakhir bisa disambung ke kalimat pertama; frame terakhir
   nyambung ke frame pertama.
5. visual — hierarki, keterbacaan, konsistensi, kepadatan, daya tarik.
   Patokan: satu fokus jelas per frame, caption kebaca di layar HP,
   warna/tipografi konsisten, tidak ramai atau kosong, dan membuat orang
   berhenti scroll. Nilai hanya dari contact sheet/crops.

AMBANG PUTUSAN
Rata-rata konten = rata-rata 6 dimensi konten.
Rata-rata teknis = rata-rata 5 dimensi teknis.

- TAYANG: rata-rata konten >= 8 DAN semua dimensi konten >= 6 DAN rata-rata
  teknis >= 7,5.
- PERBAIKI: rata-rata konten 7 sampai < 8 ATAU ada dimensi konten 5 sampai
  < 6 ATAU konten memenuhi syarat TAYANG tetapi rata-rata teknis < 7,5.
- TOLAK: rata-rata konten < 7 ATAU ada dimensi konten < 5.
- Tie-break: kalau dua aturan bertemu, ambil yang lebih ketat dengan urutan
  TOLAK > PERBAIKI > TAYANG. Contoh: rata-rata konten 8,1 dengan satu dimensi
  5,5 -> PERBAIKI, bukan TAYANG; rata-rata konten 7,2 dengan satu dimensi 4,9
  -> TOLAK, bukan PERBAIKI. Rata-rata tepat 8 masuk TAYANG hanya kalau semua
  dimensi konten >= 6 dan rata-rata teknis >= 7,5; kalau tidak, PERBAIKI.
  Dimensi tepat 6 masih lolos syarat TAYANG.

ATURAN BUKTI

- Nilai hanya dari data di atas. Jangan mengarang angka, nama, waktu, atau
  detail frame.
- "narator" tidak bisa dinilai dari teks; tanpa bukti satu suara/satu rekaman,
  isi 5 netral dan tulis di "masalah".
- "hook" hanya bisa dicek situasinya dari naskah; jangan mengklaim ada bunyi
  kalau tidak ada bukti bunyi.
- Tanpa contact sheet, jangan memberi skor "visual" tinggi; tulis keterbatasan.
- Tanpa labels/timeline, jangan menilai sinkron kata-label; tulis keterbatasan.
- Setiap saran harus menunjuk detik dan perbaikan yang bisa dilakukan.

Balas JSON persis dengan bentuk ini:
{
  "konten": {
    "hook": 0,
    "satu_pertanyaan": 0,
    "narator": 0,
    "kepadatan": 0,
    "gambar_mengikuti_kata": 0,
    "keterkaitan": 0
  },
  "teknis": {
    "tempo": 0,
    "kejelasan": 0,
    "akurasi": 0,
    "loop": 0,
    "visual": 0
  },
  "masalah": ["..."],
  "saran": [{"detik": 0, "masalah": "...", "perbaikan": "..."}],
  "putusan": "TAYANG"
}
```

Interpretasi dan tie-break:

- Rata-rata dihitung dari 6 konten dan 5 teknis, tampilkan satu desimal.
- `TAYANG` butuh tiga syarat sekaligus: konten ≥8, semua dimensi konten ≥6,
  teknis ≥7,5. Kalau konten lolos tetapi teknis <7,5 → `PERBAIKI`.
- `PERBAIKI` juga berlaku untuk dimensi konten 5 sampai <6. Dimensi tepat 6
  masih lolos.
- Kalau dua aturan bertemu, ambil yang lebih ketat: `TOLAK` > `PERBAIKI` >
  `TAYANG`. Contoh: rata-rata 8,1 dengan satu dimensi 5,5 → `PERBAIKI`.
- Batas angka: rata-rata tepat 8 hanya `TAYANG` kalau semua dimensi konten ≥6
  dan teknis ≥7,5; kalau tidak, `PERBAIKI`. Dimensi tepat 6 lolos syarat
  `TAYANG`; dimensi tepat 5 masuk `PERBAIKI` (bukan `TOLAK`).
- `putusan` hanya boleh salah satu dari `TAYANG`, `PERBAIKI`, `TOLAK`.

Penyimpanan hasil:

- Simpan jawaban LLM di `production/<slug>/06-output/judge/judge-v<N>.json`.
  `N` adalah urutan penilaian film itu (`judge-v1.json`, `judge-v2.json`, ...),
  bukan nomor versi rubrik. Jangan timpa hasil putaran sebelumnya.
- Ringkas 6+5 di `report.md` bagian Quality gate. Contoh tabel:

```markdown
| Konten | Skor | Teknis | Skor |
|---|---|---|---|
| hook | 8 | tempo | 8 |
| satu_pertanyaan | 8 | kejelasan | 8 |
| narator | 7 | akurasi | 9 |
| kepadatan | 8 | loop | 8 |
| gambar_mengikuti_kata | 8 | visual | 7 |
| keterkaitan | 9 | | |
| **Rata-rata konten** | **8,0** | **Rata-rata teknis** | **8,0** |

Putusan: **TAYANG**.
```

Contoh perintah penyalinan (manual, bukan otomatis):

```bash
# dari root repo; simpan jawaban LLM ke /tmp/opencode/juri.json dulu
PROD=production/<slug>
N=1
mkdir -p "$PROD/06-output/judge"
cp /tmp/opencode/juri.json "$PROD/06-output/judge/judge-v$N.json"
python3 -m json.tool "$PROD/06-output/judge/judge-v$N.json" > /dev/null \
  && echo "JSON valid: $PROD/06-output/judge/judge-v$N.json"
```

---

## Catatan pemakaian

- Jangan kirim seluruh video ke LLM. Transkrip + frame sudah cukup murah
  dan hasilnya lebih objektif.
- Simpan semua hasil penilaian di `06-output/judge/`. Setelah 10 film, kamu
  punya data untuk tahu dimensi mana yang paling berkorelasi dengan performa.
- **AI juri bukan kebenaran.** Dia cepat, bukan benar. Kamu yang memutuskan.

---

## Checklist bukti sebelum skor

Jalankan sebelum mengirim data ke juri Versi 4. Kalau satu poin tidak ada,
tulis di `masalah`, jangan biarkan juri mengarang.

- [ ] **Hook 3 detik pertama** punya situasi + bunyi konkret, bukan judul/logo.
- [ ] **Satu pertanyaan** dijawab tuntas; tidak ada cerita sampingan yang menggantung.
- [ ] **Istilah teknis** dijelaskan di kalimat yang sama saat muncul.
- [ ] **Semua angka** ada di `facts.md` dengan label RESMI/MEDIA/DIMODELKAN.
- [ ] **Caption tidak menutupi objek** dan tetap di area aman (cek `caption-crops.jpg`).
- [ ] **Loop nyambung**: kalimat terakhir bisa disambung ke kalimat pertama.
- [ ] **Loudness** −16 LUFS ±1 dan true peak ≤ −1,5 dBTP (dari `qa-final.json`).
