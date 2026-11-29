# AGENTS.md — Runbook AI

Repo: pipeline explainer vertikal 1080×1920, 30 fps, Bahasa Indonesia. Render lokal: Blender EEVEE + HyperFrames + ffmpeg. Tanpa video generator, render cloud, atau auto-post.

Dokumen ini cukup untuk menjalankan produksi berikutnya: peran, 8 tahap, 6 tahap kreatif, aturan keras, Gate 0–4, dan kapan berhenti. Detail teknis ada di `TUTORIAL.md`; batas angka dan pitfall di `docs/RUNBOOK.md`.

Semua `python` di bawah = `.venv/bin/python` dari root repo. Path produksi = `production/<slug>/`.

## 1. Peran

| Pihak | Tugas |
|---|---|
| **AI** | Operator: menyiapkan produksi, menulis/menjalankan script tahap, mengukur output, merender, melaporkan. Boleh mengusulkan; tidak memutuskan. |
| **Manusia** | (1) memilih topik dan menyetujui pertanyaan inti; (2) menyetujui fakta/angka dan label sumber; (3) mendengar narasi, menonton film, memutuskan tayang. |

**AI tidak bisa mendengar audio dan tidak bisa menonton video.** Yang bisa diperiksa AI: angka (`ffprobe`, `ebur128`, `words.json`), frame still, lint, dan log. Pace, ejaan, jeda, rasa, komposisi, timing label, dan loop milik manusia. Jangan menulis "sudah enak didengar" atau "sudah enak ditonton".

## 2. Urutan baca

1. `AGENTS.md` (file ini).
2. `production/<slug>/job.env` — satu sumber angka; baca lewat `scripts/jobcfg.py`.
3. `production/<slug>/01-research/` — naskah, fakta, caption, ejaan, labels.
4. `TUTORIAL.md` — cara kerja tiap tahap.
5. `docs/RUNBOOK.md` — batas angka, gate, pitfall, troubleshooting.
6. `docs/MODEL3D.md` — schema `models.json`, lisensi, impor model, kredit caption.

## 3. Peta 8 tahap

```mermaid
flowchart TD
  S1["1 · Riset & naskah<br/>naskah · fakta · caption · ejaan · labels"] --> A["storyboard.md<br/>rencana beat — bagian tahap 1"]
  S1 --> G0{"Gate 0<br/>cek_naskah · cek_adegan"}
  A --> G0
  G0 --> S2["2 · TTS + alignment"]
  S2 --> G1{"Gate 1 · wajib"}
  G1 --> S3["3 · Scene Blender"]
  G1 --> S6["6 · Build overlay"]
  G1 --> S8["8 · Mux + cover + caption"]
  A -->|acuan menulis scene.py| S3
  S3 --> G2{"Gate 2"}
  G2 --> S4["4 · Render plat"]
  S4 --> S5["5 · Encode plat"]
  S5 --> S6
  S6 --> G3{"Gate 3"}
  G3 --> S7["7 · Render HyperFrames"]
  S7 --> S8
  S8 --> G4{"Gate 4 · wajib"}
```

Gate adalah titik persetujuan manusia; tanda **wajib** berarti AI tidak boleh melewatinya.

| # | Aksi | Output |
|---|---|---|
| **1** | Riset & naskah (manual/LLM, tidak otomatis) | `01-research/narration.txt`, `facts.md`, `storyboard.md` (beat detail: benda, gerak, ilustrasi, kamera, sekitar), `caption.txt`, `spelling.json`, `labels.json`, `models.json` |
| **2** | TTS + alignment | `04-audio/narration.wav`, `narration-clean.wav`, `words.json`, `script.json` |
| **3** | Scene Blender; durasi ikut narasi; `scene.frame_end` = FRAMES+1 | `02-blender/scene.blend`, `preview.png` |
| **4** | Render plat N+1 frame | `03-plate/f_0001.png` … `f_N+1.png` (N video + 1 guard), 1080×1920, `manifest.json` |
| **5** | Encode plat (N frame; guard tidak diencode) | `05-overlay/assets/plate.mp4` |
| **6** | Build overlay | `05-overlay/index.html` |
| **7** | Render HyperFrames | `06-output/film-silent.mp4` (tanpa audio) |
| **8** | Mux + cover + caption + versi | `film-final.mp4`, `<slug>-vN.mp4`, `-phone.mp4`, `-nomusic.mp4` (opsional), `cover.jpg`, `caption.txt`, baris `history.md`; SFX default (tick label + thump punchline) untuk produksi |

`run.py` mulai dari tahap 2; tahap 1 manual. `--from 1` = `--from 2`.
Audio sengaja sebelum render 3D: durasi plat = `words.json` + audio, jadi tidak ada freeze di akhir.
`film-silent.mp4` dihapus setelah mux (kecuali `KEEP_SILENT=1`). Yang diposting: master final (`film-final.mp4`/versi hardlink-nya), bukan `film-silent.mp4`.

## 4. Enam tahap kreatif

Kontrak naskah ada di `prompts/NASKAH.md`. Naskah adalah kontrak, bukan saran.

| # | Tahap | Isi |
|---|---|---|
| 1 | **Satu pertanyaan** | Satu pertanyaan yang bisa dijawab tuntas dalam ~60 detik; disetujui manusia sebelum menulis. |
| 2 | **Hook 3 detik** | Momen konkret yang pernah dialami penonton; sebut bunyinya kalau ada. Bukan judul, sapaan, atau logo. |
| 3 | **Sebab** | Kenapa terjadi. Satu istilah teknis per kalimat, dijelaskan di kalimat yang sama. |
| 4 | **Mekanisme/angka** | Cara bagian-bagian bekerja; angka asli dan nama bagian asli. Angka wajib ada di `facts.md`. |
| 5 | **Akibat/punchline** | Hasil akhir, satu kalimat. Ini yang diingat penonton. |
| 6 | **Loop + caption** | Kalimat terakhir menyambung ke kalimat pertama. Loop visual: objek hook kembali di beat terakhir (`01-research/storyboard.md`). Caption karaoke ikut `words.json`; caption posting: hook → penjelasan → pertanyaan → hashtag. |

Tanpa "hai guys", "jadi gini", "oke", "nah"; tanpa "sangat", "sekali", "banget"; kalimat pendek; tanpa CTA di naskah/film.

## 5. Aturan keras

| Aturan | Nilai |
|---|---|
| Durasi final | **58–62 dtk**. **>65 dtk = gagal**; perbaiki, jangan tayangkan. |
| Naskah | **150–158 kata**. **>165 kata = gagal**. |
| Kata brand | **Kata "bedah" dan turunannya dilarang** di naskah, caption, label overlay, cover, dan teks 3D untuk produksi (`BRAND_GUARD=1`). Pakai kata netral: dibongkar, dibuka, dijelaskan. |
| Model 3D | Benda utama wajib dari model open source (CC0/CC BY/Public Domain) kalau tersedia; primitif hanya untuk set, teks, dan grafis. Metadata di `01-research/models.json`; kredit otomatis di caption. |
| Caption karaoke | Maks **6 kata / 34 karakter per blok**. Jangan ganti style (`cards`/`phrases` dilarang). |
| Narator | **Satu narator, satu request TTS**. Maks **2 take** tanpa persetujuan manusia. |
| CTA | Tanpa follow/like/subscribe di naskah dan film; tanpa kartu logo di akhir. |
| Angka di layar | Semua ada di `facts.md` dengan label **RESMI / MEDIA / DIMODELKAN**. DIMODELKAN hanya sebagai hasil hitung dengan rumus terlihat. |
| Label on-screen | Muncul hanya saat kata anchor diucapkan; tidak lebih awal atau terlambat. |
| Rencana adegan | `01-research/storyboard.md` wajib: satu baris per beat (SID, objek, aksi, peran). Beat harus detail — benda, gerakan, ilustrasi, bagian yang bergerak, kamera, dan objek sekitar — supaya Gate 0 bisa membayangkan frame-nya. Objek hook wajib muncul lagi di beat terakhir; beat terakhir juga harus menyebut kamera/pose kembali ke frame pertama. Dicek `check_storyboard.py --strict`. |
| Loudness | **−16 LUFS ±1**; true peak **≤ −1,5 dBTP**. |
| Area aman | Top 10% dan bottom 20% bukan tempat teks kritis. |
| Audio | Default produksi: **tanpa musik, dengan SFX** tick label + thump punchline (`SFX_DEFAULT=1`). Aset audio **tidak di-commit**; kit lokal ada di `template/05-overlay/assets/sfx/` (gitignored) dengan provenance/lisensi di README-nya. Jangan menambah aset tanpa lisensi jelas dan keputusan manusia. |
| Frame rate | **30 fps**. Jangan ubah ke 24 fps. |
| Loop | Scene merender **N+1 frame**; frame N+1 = guard, harus identik dengan frame 1, tidak diencode. `plate.mp4` tepat N frame. Tanpa still frame, tanpa `LOOP_MODE`. Scene harus siklik dalam nilai **dan** kecepatan. |
| Rahasia | API key/kata sandi tidak boleh di prompt, commit, atau file tracked. `tts/openrouter/api-key` di-ignore. |
| Posting | **Tidak ada auto-post.** Manusia yang memposting. |
| Render | Lokal, **satu proses**, EEVEE, GTX 1050 Ti. Tanpa Cycles, GPU rental, atau render paralel. |
| Arsitektur | Jangan merombak alur render yang sudah terbukti. |

Default `CAPTION_BOTTOM=300` adalah exception yang disetujui manusia; jangan ubah tanpa persetujuan dan tinjauan still. Template hanya menampilkan progress bar di bagian atas.

Naskah produksi **150–158 kata**. Pace target ~154 WPM: edge-tts `--rate +15%` (diukur 150 kata = 58,3 dtk). `check_narration.py` memakai ambang yang sama dengan kontrak; bukan satu-satunya gate.

## 6. Gate manusia

AI menyiapkan bahan dan pengukuran; manusia menyetujui. Gate 1 dan Gate 4 tidak boleh dilewati AI.

| Gate | Kapan | Yang dicek manusia | Alat |
|---|---|---|---|
| **0** | Sebelum tahap 2 | Naskah 150–158 kata; fakta/angka; rencana adegan detail (benda, gerak, ilustrasi, kamera, sekitar; objek hook kembali di beat terakhir); rencana label + anchor; caption; ejaan; tanpa CTA. | `check_narration.py`, `check_storyboard.py`, `CHECKPOINTS.md` |
| **1** | Setelah tahap 2 | Dengar narasi di HP: pace, ejaan, jeda; jumlah kata `words.json` vs naskah. Setujui `words.json`. | telinga manusia |
| **2** | Setelah tahap 3 | `preview.png` + 3–5 still: komposisi, kamera, bagian terpotong, safe area. Baca `seam`: frame 1 vs N+1 sama, kecepatan menyambung. | `qa_scene.py`, `preview_cues.py`, `preview_frames.py` |
| **3** | Setelah tahap 6 | Label muncul saat anchor, caption aman/tidak overlap, tes render 3 detik. | `check_labels.py --strict`, `hyperframes lint/preview` |
| **4** | Setelah tahap 8 | Tonton dua kali: hook, tempo, loop, angka, caption, cover; cek loudness/format. | `qa_final.py`, `ebur128` |

`check_labels.py --strict` baru bisa jalan setelah `words.json` ada; jalankan sebelum tahap 6, bukan di Gate 0.

`run.py --pause 2,3,6,8` (default TTY) berhenti setelah tahap tersebut. `--pause none` mematikan; `--yes` melewati semua. Di non-TTY, `--pause` eksplisit gagal — pakai `--yes`. `--yes` hanya mematikan titik berhenti, bukan kewajiban manusia.

## 7. Perintah utama

| Perintah | Fungsi |
|---|---|
| `python run.py --new "judul"` | Buat `production/<slug>/` dari template. |
| `python run.py <slug>` | Jalankan tahap 2–8. |
| `python run.py <slug> --from N` / `--only N` | Mulai dari / hanya tahap N. |
| `python run.py <slug> --skip-tts` | Narasi ada; tetap realign. |
| `python run.py <slug> --only 4 --range A-B` | Render sebagian frame. |
| `python run.py <slug> --pause 2,3,6,8` (atau `--pause none`, `--yes`) | Atur titik periksa. |
| `python run.py --list` | Daftar produksi, versi terakhir, output. |
| `python scripts/check_narration.py --production production/<slug> --strict` | Gate 0. |
| `python scripts/check_storyboard.py --production production/<slug> --strict` | Gate 0: rencana adegan + loop visual + pose loop. |
| `python scripts/qa_scene.py --production production/<slug> [--strict]` | Gate 2. |
| `python scripts/preview_cues.py --production production/<slug>` | Still/contact sheet murah. |
| `python scripts/check_labels.py --production production/<slug> --strict` | Cek label + anchor. |
| `python scripts/qa_frames.py --production production/<slug>` | Scan frame sebelum encode. |
| `python scripts/check_loop.py --production production/<slug> [--strict]` | Seam: frame 1 vs guard N+1, langkah N→1. |
| `python scripts/qa_final.py --production production/<slug> --sync --colour` | Gate 4 lengkap. |
| `python scripts/jobcfg.py --production production/<slug> --key DUR` / `--key FRAMES` / `--key RENDER_FRAMES` | Angka kontrak produksi. |
| `python scripts/model_kit.py -p production/<slug> siapkan` | Unduh model 3D + verifikasi checksum. |
| `python scripts/model_kit.py -p production/<slug> kredit --caption 06-output/caption.txt` | Tulis kredit model ke caption. |
| `python scripts/check_brand.py -p production/<slug>` | Cek kata brand terlarang. |
| `python scripts/music.py validasi --production production/<slug> [--allow-missing]` | Validasi `music.json`. |
| `python scripts/sfx_default.py --production production/<slug>` | Tulis cue SFX default (tick label + thump punchline) kalau `music.json` belum ada. |
| `cd production/<slug> && VERSION=N bash ../../scripts/06_finalize.sh` | Finalisasi versi tertentu (idempoten). |
| `bash scripts/check_secrets.sh` | Scan API key/token. |
| `bash tests/selftest.sh` | Pipeline 2 detik end-to-end. |

Jangan menulis "gate lulus otomatis" kalau script pemeriksanya tidak ada. Tulis "belum tersedia; diperiksa manusia".

## 8. Berhenti dan bertanya

Berhenti, tulis pertanyaan jelas, tunggu manusia bila:

- Topik berubah atau pertanyaan inti bergeser.
- Fakta/angka diubah tanpa sumber, atau sumber tidak jelas.
- Perlu render penuh ulang karena naskah, durasi, atau scene berubah.
- Durasi di luar 58–62 dtk setelah render, atau melewati 65 dtk.
- Ada angka di layar yang tidak ada di `facts.md`, atau label sumber tidak cocok.
- Lisensi model 3D tidak jelas, NC/ND/SA, atau atribusi tidak lengkap.
- Perlu mengubah gaya caption, font, warna, atau arsitektur render.
- Perlu menghapus/menimpa output yang sudah disetujui.
- Perlu posting atau menyentuh akun/platform.
- Perlu take TTS ketiga, narator berbeda, atau mengubah `spelling.json` yang disetujui.
- Loudness/true peak gagal setelah perbaikan wajar.

Satu pertanyaan bagus lebih murah daripada render 1.801 frame yang salah.

## 9. Format laporan akhir

`report.md` wajib berisi:

1. **Hasil** — file jadi, durasi, resolusi, fps, status.
2. **Angka terukur** — durasi, kata, frame, loudness, true peak, waktu per tahap dari `06-output/timing.json`.
3. **Apa yang diperiksa** — gate, alat, hasil.
4. **Aset 3D dan audio** — model, penulis, lisensi, sumber, dan perubahan; cocokkan dengan blok kredit di caption. Untuk audio: file SFX/musik yang dipakai, sumber, lisensi (Mixkit/CC0), dan catatan bahwa aset tidak di-commit.
5. **Apa yang tidak bisa diperiksa AI** — pace, rasa, ejaan, komposisi, timing label, loop; sebut bahwa manusia sudah mendengar/menonton.
6. **Deviasi** — beda dari rencana dan alasannya.
7. **Pelajaran** — yang harus diubah di pipeline berikutnya.

Tulis angka apa adanya. QA `WARN` bukan `PASS`; jangan membulatkan atau melonggarkan ambang.

## 10. Yang tidak boleh dilakukan AI

- Memilih topik tanpa persetujuan manusia.
- Mengubah fakta, angka, atau label sumber.
- Memakai model 3D tanpa lisensi jelas atau menghapus kredit model dari caption.
- Memakai kata "bedah" di naskah, caption, label, cover, atau teks 3D.
- Memposting ke platform mana pun.
- Menghapus/menimpa output yang sudah disetujui tanpa izin.
- Mengubah caption style, font, warna, atau mekanisme karaoke.
- Menambah aset musik/SFX tanpa lisensi jelas dan persetujuan manusia.
- Merombak arsitektur render atau menambah tool/GPU/credit baru.
- Menaruh API key/kata sandi di prompt, commit, atau file tracked.
- Mengklaim sudah mendengar/menonton, atau mengklaim gate lulus tanpa alat.

## 11. Lisensi

Repo referensi `~/Projects/3d-engineering-video-claude-skills` berlisensi **GPL-3.0-or-later**. Ambil pola dan ide, tulis ulang implementasinya; jangan copy kode GPL. Aset pihak ketiga (NVIDIA SimReady, Google Scanned Objects, Poly Haven, ambientCG) wajib mencantumkan atribusi di `report.md`.
