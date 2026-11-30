# Facts — "Kenapa belakang AC jendela panas?"

Film: ~60 s, vertical 1080×1920, 30 fps. Narasi tidak memuat angka; angka di
bawah ini adalah dasar klaim dan dipakai untuk label/cover bila perlu.
Label: **RESMI** (spesifikasi/manual/standar), **MEDIA** (ulasan pihak ketiga),
**DIMODELKAN** (hitungan sendiri, harus tampil bersama rumusnya).

## Core answer

AC tidak membuat dingin. Ia memindahkan panas: refrigeran menyerap panas dari
udara kamar di evaporator, kompresor menaikkan tekanan dan suhunya, lalu
kondensor membuang panas itu ke udara luar. Karena itu sisi belakang unit
(yang menghadap ke luar jendela) selalu lebih panas daripada udara kamar.

## Facts

| Fact | Number / value | Label | Source |
|---|---|---|---|
| AC memindahkan panas dari dalam ruangan ke luar, bukan menghasilkan udara dingin | — | RESMI | U.S. DOE Energy Saver, "Air Conditioning" — https://www.energy.gov/energysaver/air-conditioning |
| Siklus refrigerasi kompresi uap memakai empat komponen: kompresor, kondensor, katup ekspansi, evaporator | 4 komponen | RESMI | Danfoss, "Refrigeration – an introduction to the basics" — https://assets.danfoss.com/documents/latest/49699/AX000086437108en-000202.pdf |
| Panas yang dibuang kondensor = panas yang diserap evaporator + kerja kompresor | — | RESMI | Danfoss, §3.4 (Condenser) |
| Penurunan tekanan di katup ekspansi menurunkan suhu refrigeran (flash evaporation) | — | RESMI | ASHRAE Handbook—Refrigeration, ch. 5; Danfoss §3.5 |
| Kapasitas pendinginan AC 1 PK di pasar Indonesia | 9.000 BTU/h | RESMI | Ariston Kios 1 PK (COP 3,21; 822 W) — https://www.ariston.com/id-id/the-comfort-way/tips-dan-solusi/ac-1-pk-berapa-watt-panduan-lengkap-memahami-daya-listrik-dan-efisiensi ; REIWA CW-0901RA 9.000 BTU (775 W) — https://www.bhinneka.com/reiwa-ac-window-1-pk-cw-0901ra-sku3341705970 |
| Daya listrik AC window 1 PK non-inverter | 775–822 W | RESMI | REIWA CW-0901RA 775 W (Bhinneka); Ariston Kios 822 W |
| Refrigeran AC window 1 PK saat ini | R32 | RESMI | REIWA CW-0901RA (Bhinneka); Sharp AF-A9CCA — https://www.sharp-home.com.hk/en/products/9-air-conditioner |
| Kalor buang teoretis 1 PK: 9.000 BTU/h ≈ 2.640 W, ditambah daya kompresor 822 W ≈ 3.460 W | 2.640 W + 822 W ≈ 3.460 W | DIMODELKAN | 9.000 × 0,293071 = 2.637,6 W; 2.637,6 + 822 ≈ 3.459,6 W. Hanya tampil bila rumusnya ikut terlihat |

## Accuracy notes

- "Freon" sengaja tidak dipakai: itu merek dagang. Narasi memakai
  "refrigeran", dan R32 adalah salah satu jenis refrigeran yang dipakai unit
  1 PK di Indonesia.
- Angka 2.640 W / 3.460 W adalah hasil hitung kami (DIMODELKAN), bukan
  spesifikasi pabrikan; angka ini tidak muncul di layar.
- "Belakang AC selalu lebih panas" berlaku saat kompresor bekerja. Saat
  kompresor berhenti (suhu tercapai), sisi belakang bisa mendekati suhu luar.
- Suhu permukaan kisi belakang bisa sangat panas; jangan menyentuhnya saat
  unit menyala.
