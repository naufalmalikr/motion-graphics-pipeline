# Kit SFX lokal

File audio di folder ini **tidak di-commit** (lihat `template/.gitignore`).
Yang di-commit hanya README ini. Setiap produksi baru menyalin folder ini
lewat `run.py --new`.

Default produksi baru: tanpa musik, dengan SFX label + punchline. SFX dibuat
oleh `scripts/sfx_default.py` setelah `words.json` ada; cue bisa diedit di
`05-overlay/musik.json`. Set `SFX_DEFAULT=0` di `job.env` untuk mematikan.

Semua file: WAV 48 kHz mono, 16-bit, peak **−6 dBFS**, sudah dipotong dan
diberi fade 1–30 ms. Nama file sengaja deskriptif, bukan nama asli. Hash
SHA-256, durasi, judul asli, dan URL sumber ada di `manifest.json`.

| File | Durasi | Pakai | Sumber | Lisensi |
|---|---:|---|---|---|
| `tick-label.wav` | 0,14 s | tick label overlay | Mixkit — *Interface device click* | Mixkit SFX Free License |
| `thump-punch.wav` | 0,30 s | punchline / impact rendah | Mixkit — *Wood hard hit* | Mixkit SFX Free License |
| `pop-hook.wav` | 0,18 s | hook / reveal | Mixkit — *Explainer video pops whoosh light pop* | Mixkit SFX Free License |
| `whoosh-short.wav` | 0,32 s | transisi pendek | Mixkit — *Fast transition swoosh* | Mixkit SFX Free License |
| `sweep-transition.wav` | 0,68 s | transisi lebih panjang | Mixkit — *Fast small sweep transition* | Mixkit SFX Free License |
| `servo-move.wav` | 1,42 s | gerak mekanisme | Mixkit — *Mechanical technology movements* | Mixkit SFX Free License |
| `metal-lock.wav` | 0,38 s | kunci / klik logam | Mixkit — *Gear metallic lock sound* | Mixkit SFX Free License |
| `type-tick.wav` | 0,16 s | teks / angka muncul | Mixkit — *Typewriter single mechanical hit* | Mixkit SFX Free License |
| `switch-select.wav` | 0,50 s | pilih / toggle | Mixkit — *Modern technology select* | Mixkit SFX Free License |
| `click-soft.wav` | 0,10 s | klik UI lembut | Kenney — *Interface Sounds / click_001* | CC0 1.0 |
| `impact-wood.wav` | 0,26 s | impact kayu | Kenney — *Impact Sounds / impactWood_light_001* | CC0 1.0 |
| `impact-metal.wav` | 0,25 s | impact logam | Kenney — *Impact Sounds / impactMetal_light_001* | CC0 1.0 |

Sumber:

- Mixkit: <https://mixkit.co/free-sound-effects/> — lisensi
  <https://mixkit.co/license/#sfxFree>. Boleh dipakai di video komersial,
  tanpa atribusi. **Tidak boleh** didistribusikan ulang sebagai stok,
  template, atau file sumber. Karena itu file ini tidak di-commit dan tidak
  boleh dimasukkan ke paket/repo publik.
- Kenney: <https://kenney.nl/assets/interface-sounds> dan
  <https://kenney.nl/assets/impact-sounds> — CC0 1.0,
  <https://creativecommons.org/publicdomain/zero/1.0/>.

Kalau file hilang (mis. clone baru), ambil ulang dari sumber di atas dan
potong seperti tabel. Jangan mengganti nama file tanpa memperbarui
`scripts/sfx_default.py` dan dokumentasi.
