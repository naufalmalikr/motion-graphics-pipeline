# Titik Periksa — "Kenapa layar pakai RGB, printer pakai CMY?"

File ini dipakai `run.py --pause`. Setelah tahap N selesai, `run.py` mencetak
checklist Gate yang cocok, menunggu keputusan manusia, lalu menulis
`06-output/.checkpoint-N.json`.

**AI tidak bisa mendengar audio dan tidak bisa menonton video.**
Gate 1 dan Gate 4 wajib diperiksa manusia. Jangan mengklaim gate lulus tanpa
manusia yang benar-benar mendengar/menonton.

Status 27 Nov 2026: film **v2** sudah finalisasi; **Gate 4 belum dijalankan
manusia**. Jangan posting sebelum Gate 4 dan penilaian juri v4 disetujui.

| Pause | Gate | Kapan |
|---|---|---|
| — | Gate 0 | Sebelum tahap 2 (kontrak naskah/fakta) |
| `--pause 2` | Gate 1 | Setelah suara + alignment |
| `--pause 3` | Gate 2 | Setelah model 3D |
| `--pause 6` | Gate 3 | Setelah build overlay |
| `--pause 8` | Gate 4 | Setelah finalisasi |

`--pause all` berhenti setelah semua tahap 2–8. Tahap 4, 5, dan 7 tidak punya
Gate di file ini; `run.py` memakai checklist bawaan ringkas. Gate 0 tidak
dipicu `run.py`; periksa manual sebelum menjalankan tahap 2.

## Gate 0 — sebelum tahap 2 (kontrak produksi)

Gate ini tidak dipicu `run.py --pause`; periksa manual sebelum menjalankan
tahap 2. Kalau ada yang berubah setelah Gate 0, ulangi pemeriksaan ini.

- [ ] Naskah 115–135 kata dan satu pertanyaan inti yang disetujui manusia.
- [ ] Semua angka di naskah ada di `01-riset/fakta.md` dengan label
      RESMI / MEDIA / DIMODELKAN.
- [ ] Rencana label on-screen sudah ditulis dan punya kata anchor.
- [ ] `01-riset/caption.txt` memakai pola hook → penjelasan → pertanyaan →
      hashtag, tanpa ajakan follow/like.
- [ ] `01-riset/ejaan.json` sudah memuat istilah yang sering salah dibaca TTS.
- [ ] `cek_naskah.py --strict` sudah dijalankan dan FAIL/WARN-nya dibaca.

Alat (dari root repo):
`.venv/bin/python scripts/cek_naskah.py --production production/<slug> --strict`,
`wc -w`, mata manusia. FAIL = jangan lanjut ke TTS; WARN tidak otomatis aman.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |

## Gate 1 — setelah tahap 2 (suara + alignment)

Dengarkan narasi sebelum render mahal. AI hanya bisa memeriksa angka dan teks
`words.json`; pace, ejaan, dan jeda harus dinilai telinga manusia.

- [ ] Dengarkan narasi di HP, bukan speaker laptop.
- [ ] Pace terasa wajar untuk film ~60 detik.
- [ ] Ejaan istilah teknis sesuai `01-riset/ejaan.json`.
- [ ] Jeda antarkalimat tidak terlalu panjang atau terpotong.
- [ ] Jumlah kata `04-audio/words.json` cocok dengan `naskah.txt`.
- [ ] `words.json` disetujui sebelum tahap 3.

Alat: telinga manusia, pemutar audio HP, `04-audio/words.json`.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |

## Gate 2 — setelah tahap 3 (model 3D)

Periksa komposisi sebelum render plat yang mahal. AI tidak bisa menilai rasa
visual; frame still harus dilihat manusia.

- [ ] Buka `02-blender/preview.png` dan 3–5 frame still.
- [ ] Komposisi dan kamera pas; tidak ada bagian penting terpotong.
- [ ] Label dan teks tidak masuk top 10% / bottom 20%. Untuk RGB, caption
      300 px/topbar 54 px adalah exception yang disetujui manusia (masih di
      area UI); cek still dan jangan klaim safe-area penuh.
- [ ] Warna dan pencahayaan tidak membuat teks sulit dibaca.
- [ ] `qa_scene.py --strict` lulus dan `preview_cues.py` sudah membuat still.

Alat (dari root repo):
`.venv/bin/python scripts/qa_scene.py --production production/<slug> --strict`,
`.venv/bin/python scripts/preview_cues.py --production production/<slug>`,
`preview_frames.py`, mata manusia.

Sebelum tahap 5 (encode), `run.py` menjalankan `qa_frames.py`. Periksa
`06-output/qa/scan.json`; suspect harus diselesaikan sebelum encode:
`.venv/bin/python scripts/qa_frames.py --production production/<slug>`.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |

## Gate 3 — setelah tahap 6 (build overlay)

Periksa overlay sebelum render final. Waktu label harus ikut kata anchor, bukan
detik hardcoded.

- [ ] `cek_label.py --strict` sudah lulus (run.py menjalankannya sebelum build overlay).
- [ ] Buka overlay/preview di HyperFrames.
- [ ] Label muncul tepat saat kata anchor diucapkan, tidak lebih awal.
- [ ] Caption maksimal 6 kata / 34 karakter per blok.
- [ ] Tidak ada caption atau label yang saling menimpa.
- [ ] Tes render 3 detik: caption dan label ikut bergerak.
- [ ] `hyperframes lint` tidak melaporkan error.

Alat (dari root repo):
`.venv/bin/python scripts/cek_label.py --production production/<slug> --strict`,
`hyperframes preview`, `hyperframes lint`, tes render 3 detik.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |

## Gate 4 — setelah tahap 8 (finalisasi)

Tonton film final dua kali. Sekali untuk hook/tempo, sekali untuk loop, angka,
caption, dan cover.

- [ ] Tonton `06-output/film-final.mp4` dua kali sampai habis.
- [ ] Hook 3 detik terasa, bukan judul atau sapaan.
- [ ] Loop: kalimat akhir menyambung ke kalimat pertama.
- [ ] Loudness −16 LUFS ±1 dan true peak ≤ −1,5 dBTP.
- [ ] Semua angka di layar ada di `01-riset/fakta.md` dengan label sumber.
- [ ] Cover dan caption posting sudah dicek di ukuran kecil.
- [ ] `qa_final.py --sync --colour` sudah dijalankan dan hasilnya dibaca.

Alat (dari root repo):
`.venv/bin/python scripts/qa_final.py --production production/<slug> --sync --colour`,
`ebur128`, telinga dan mata manusia.

Tanpa `--colour` atau `--sync`, `qa_final.py` mencetak **PASS (partial)** —
warna final vs plat dan/atau sinkron kata belum diperiksa. Jangan menulis PASS
penuh atau menganggap warna sudah dicek.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |
