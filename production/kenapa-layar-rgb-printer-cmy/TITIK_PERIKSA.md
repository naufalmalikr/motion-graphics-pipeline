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
- [ ] `cek_naskah.py` sudah dijalankan (kalau tersedia).

Alat: `cek_naskah.py` (kalau tersedia), `wc -w`, mata manusia.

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
- [ ] Label dan teks tidak masuk top 10% / bottom 20%.
- [ ] Warna dan pencahayaan tidak membuat teks sulit dibaca.
- [ ] `qa_scene.py` sudah dijalankan (kalau tersedia).

Alat: `preview_frames.py`, `qa_scene.py` (kalau tersedia), mata manusia.

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |

## Gate 3 — setelah tahap 6 (build overlay)

Periksa overlay sebelum render final. Waktu label harus ikut kata anchor, bukan
detik hardcoded.

- [ ] Buka overlay/preview di HyperFrames.
- [ ] Label muncul tepat saat kata anchor diucapkan, tidak lebih awal.
- [ ] Caption maksimal 6 kata / 34 karakter per blok.
- [ ] Tidak ada caption atau label yang saling menimpa.
- [ ] Tes render 3 detik: caption dan label ikut bergerak.
- [ ] `hyperframes lint` tidak melaporkan error.

Alat: `hyperframes preview`, `hyperframes lint`, tes render 3 detik.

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
- [ ] `qa_final.py` sudah dijalankan (kalau tersedia).

Alat: telinga dan mata manusia, `ebur128`, `qa_final.py` (kalau tersedia).

| Tanggal | Inisial | Catatan |
|---|---|---|
|  |  |  |
