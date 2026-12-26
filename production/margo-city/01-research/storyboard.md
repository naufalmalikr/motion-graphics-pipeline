# Storyboard — Margo City, drone tour

Kontrak visual untuk Gate 0. Satu baris = satu beat. Beat adalah niat
sutradara, bukan kode: `02-three/shots/*.js` yang mengubahnya jadi objek, gerak,
dan keyframe. Narasi mengikuti draft cerita penulis (16 baris, S01–S16).

## Set dan jalur drone

Model 3D `MARGO_MODEL.glb` adalah diorama kawasan Margo City dan sekitarnya,
Y-up, satuan meter. Arah mengikuti peta `01-research/margo-map.png`: barat = −X
(Jalan Margonda Raya di x≈−207), timur = +X, utara = −Z, selatan = +Z.

- **Gerbang Utama / bundaran**: `Roundabout_plaza_*`, `Front_forecourt`, x≈−53,
  z≈−18.
- **Parkiran Depan dua tingkat**: `Deck_*` (ratusan mobil), x≈−88, z≈56, di
  barat-daya kompleks.
- **Gedung Mall Utama, Lobby Utama, Mahkota**: `Nw_wing_*`, `Sw_wing_*`,
  `Spine_*`, `Crown_collar`, `Crown_rib_00..63`, `Crown_finial`, pusat atrium
  di x≈−6, z≈15; puncak mahkota y≈48 m.
- **Gedung Mall Extension**: `Ext_box`, `Ext_roof`, `Extn_*`, `Exte_*`, x≈36–93,
  z≈−58–63, atap skylight dan deretan mullion kaca.
- **Gedung Parkir / Lobby Belakang**: `Se_carpark_core`, `Back_lobby_*`,
  x≈8–88, z≈53–136.
- **Margo Hotel dan Teras Penyambung**: `Hotel_tower`, `Hotel_podium`,
  `Hotel_entrance_canopy`, x≈−104, z≈−121.
- **Detos**: `Detos_main`, `Detos_atrium_roof`, di seberang Margonda, x≈−284,
  z≈−58.
- **Jalan Margonda Raya**: `Margonda_asph_*`, `Margonda_cb_*`,
  `Margonda_median*`, deretan mobil dan pohon di sepanjang jalan.

Jalur drone satu putaran tertutup (searah jarum jam dilihat dari atas):
barat-daya di atas Margonda → bundaran/Gerbang Utama → naik spiral ke mahkota →
turun menyusur Parkiran Depan ke selatan → geser ke timur di atas atap menuju
Extension dan Gedung Parkir → naik ke utara melewati Lobby Belakang → menyeberang
Margonda ke arah Detos → putar ke utara melewati Margo Hotel dan Teras
Penyambung → kembali ke pose barat-daya frame pertama. Semua gerak memakai
fungsi periodik penuh (nilai dan kecepatan sama di ujung loop), jadi frame N+1
identik dengan frame 1.

Bahasa visual: siang cerah lembut, langit biru pucat, cahaya hangat dari barat,
material model dipertahankan. Kamera perspektif drone 9:16, subjek di tengah
dengan ruang untuk chip/headline di atas (di luar 10% atas) dan caption di
bawah. Tidak ada teks di kanvas 3D; semua teks di overlay.

## Tabel beat

| SID | Object | Action | Camera | Background | Role |
|---|---|---|---|---|---|
| S01–S02 | Mahkota, Margo City, Gerbang Utama, Jl. Margonda Raya | Drone wide mulai tinggi di barat-daya di atas Jl. Margonda Raya menghadap timur: mahkota putih di tengah, bundaran Gerbang Utama dan Parkiran Depan di kanan-bawah, Margo Hotel di kiri-atas; kamera push-in pelan sambil orbit kecil searah jarum jam, mobil bergerak pelan di Margonda; headline MARGO CITY lalu chip SEJAK 2006 dan 9,2 HEKTAR muncul saat kata 2006 dan hektar diucapkan | Wide drone dari barat-daya, push-in pelan + orbit kecil | langit biru pucat, jalan Margonda, rumah dan pohon di tepi, atap mal | Hook |
| S03–S04 | Mahkota, Atrium, Skylight, Palem, Lobby Utama | Kamera naik spiral mendekati mahkota: deretan rusuk pipa baja putih melengkung dari collar ke finial terlihat jelas, langit di belakang, atap atrium dan skylight di bawah, palem dan orang kecil di plaza; satu orbit setengah putaran pelan, chip MAHKOTA 40 METER muncul saat kata 40 diucapkan | Orbit spiral naik close-up pada mahkota, sudut rendah ke tinggi | atrium kaca, skylight, plaza, palem, menara hotel di kejauhan | Ikon |
| S05–S07 | Parkiran Depan, mobil, Gerbang Utama, Margo City, Jl. Margonda Raya | Kamera turun dan bergeser ke barat-daya menyusur atap Parkiran Depan dua tingkat yang penuh mobil warna-warni; orbit pelan di atas barisan mobil, lalu naik sedikit ke arah bundaran dan pintu masuk mal, memperlihatkan arus kendaraan yang padat di Margonda saat cerita ramai-ramai SMP-SMA | Drone menyusur atap parkiran, orbit pelan lalu naik ke gerbang | barisan mobil, marka parkir, pohon, bundaran, fasad mal | Memori ramai |
| S08–S10 | Gedung Mall Extension, atap skylight, Gedung Parkir, Lobby Belakang, mobil | Kamera meninggalkan parkiran dan meluncur ke timur melewati atas atap mal menuju Gedung Mall Extension dan Gedung Parkir; orbit pelan di sisi timur memperlihatkan fasad kaca, deretan mullion, skylight atap, dan Lobby Belakang; chip PERLUASAN 2021, 200+ TENANT · 41.000 M², 2.200+ SLOT MOBIL, 1.000+ SLOT MOTOR, dan 3 MUSHOLLA muncul saat kata jangkar masing-masing diucapkan | Orbit sisi timur di atas atap Extension dan Gedung Parkir | atap mal, langit biru, jalan timur, blok rumah dan pohon | Revitalisasi |
| S11–S12 | Margo City, Mahkota, Jl. Margonda Raya, Detos, mobil | Kamera naik perlahan dari sisi timur, berputar ke utara melewati Lobby Belakang lalu menyeberang ke arah Jl. Margonda Raya; mahkota dan atap mal terlihat utuh di belakang, Detos mulai masuk frame di seberang jalan, mobil melintas pelan; chip DETOS muncul saat kata Detos diucapkan | Drone naik dan berputar ke utara menuju Margonda | Margonda Raya, deretan ruko dan pohon, langit biru | Transisi |
| S13 | Gedung Parkir, basement parkiran motor, Jl. Margonda Raya, Detos, Margo City | Kamera menahan rendah di atas Margonda Raya menghadap barat lalu truck pelan ke arah Gedung Parkir dan akses basement parkiran motor, dengan Detos di seberang jalan dan mahkota Margo City di pinggir kanan frame; kendaraan melintas pelan di median saat cerita basement parkiran motor | Drone rendah di atas Margonda, truck pelan ke kanan | Margonda Raya, mobil, pohon, Detos, Gedung Parkir | Cerita basement |
| S14–S15 | Jl. Margonda Raya, Margo Hotel, Teras Penyambung, Gerbang Alternatif, rumah, pohon | Kamera terbang ke utara menjauhi pusat, memperlihatkan Margonda Raya membentang panjang dengan deretan mobil dan rumah, lalu berputar balik ke kiri melewati Margo Hotel dan Teras Penyambung ke sisi barat-daya; kecepatan orbit mulai melambat mendekati pose awal | Drone terbang ke utara lalu berputar balik ke barat-daya | Margonda Raya, hotel, apartemen, rumah, pohon, langit biru | Penutup |
| S16 | Mahkota, Margo City, Gerbang Utama, Jl. Margonda Raya | Kamera kembali ke posisi awal yang sama persis seperti frame pertama: wide drone dari barat-daya di atas Margonda menghadap mahkota dan bundaran, push-in pelan yang sama dimulai lagi, mobil kembali di posisi semula; komposisi sama seperti frame pertama | Kamera kembali ke posisi awal, komposisi sama seperti frame pertama | langit biru pucat, Margonda, rumah, pohon, atap mal | Loop / Closing |

## Aturan yang dicek

- Semua SID narasi S01–S16 punya beat.
- Objek hook `Mahkota`, `Margo City`, `Gerbang Utama`, dan `Jl. Margonda Raya`
  muncul lagi di beat terakhir; beat terakhir menyebut kamera kembali ke posisi
  awal dan komposisi sama seperti frame pertama.
- Rencana shot: satu shot drone kontinu atau beberapa shot mulus dengan pose
  awal/akhir yang sama (konstanta beat dari `timeline.json`), tanpa cut yang
  memutus gerak di seam loop.
- Label: headline `MARGO CITY` (S01–S02); chip `SEJAK 2006` dan `9,2 HEKTAR`
  (S02); `MAHKOTA 40 METER` (S04); `PERLUASAN 2021` (S08);
  `200+ TENANT · 41.000 M²` (S09–S10); `2.200+ SLOT MOBIL`,
  `1.000+ SLOT MOTOR`, `3 MUSHOLLA` (S10); `DETOS` (S12). Semua angka ada di
  `facts.md`.
- Tidak ada angka atau klaim resmi yang tidak ada di `facts.md`; klaim
  pengalaman pribadi (sholat Jumat, basement motor) dan opini (paling mewah,
  Depok Timur/Selatan/Barat) tidak dijadikan label fakta.
