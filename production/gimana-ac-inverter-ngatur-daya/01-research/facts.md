# Facts — "Gimana AC inverter ngatur daya?"

Film: ~60 s, vertical 1080×1920, 30 fps. Narasi tidak memuat angka; angka di
bawah ini adalah dasar klaim dan dipakai untuk kartu/label bila perlu.
Label: **RESMI** (spesifikasi/manual/standar), **MEDIA** (ulasan pihak ketiga),
**DIMODELKAN** (hitungan sendiri, harus tampil bersama rumusnya).

## Core answer

AC inverter tidak mengatur kapasitas dengan menyalakan dan mematikan kompresor.
Ia mengubah frekuensi listrik yang dikirim ke motor kompresor. Di unit luar,
arus bolak-balik dari PLN disearahkan menjadi arus searah oleh penyearah,
ditampung kapasitor sebagai DC bus, lalu modul inverter memotong arus searah
itu menjadi pulsa tiga fase. Di dalam modul ada IPM (intelligent power module),
kumpulan saklar elektronik yang menyusun pulsa tersebut. Frekuensi pulsa
menentukan kecepatan putar motor kompresor; kecepatan motor menentukan aliran
refrigeran dan kapasitas pendinginan. Papan kontrol menghitung frekuensi target
dari selisih suhu ruangan (dibaca termistor) dengan suhu setelan.

## Facts

| Fact | Number / value | Label | Source |
|---|---|---|---|
| AC non-inverter memakai kompresor satu kecepatan yang bekerja penuh saat menyala lalu mati saat suhu tercapai | — | RESMI | ENERGY STAR, "Room Air Conditioners" — https://www.energystar.gov/products/room_air_conditioners ; U.S. Federal Register, "Energy Conservation Program: Test Procedure for Room Air Conditioners" (2021), §C — https://www.federalregister.gov/documents/2021/03/29/2021-05415/energy-conservation-program-test-procedure-for-room-air-conditioners |
| AC inverter menyesuaikan kecepatan kompresor terus-menerus untuk mengikuti beban pendinginan | — | RESMI | Daikin, "Inverter Technology" — https://www.daikin-ksa.com/content/dam/DameaWebsite/AboutUs/DaikinInnovation/InverterTechnology/Pro%20Inverter%20Catalogue.pdf ; Toshiba, "Air conditioning technology" — https://www.toshiba-aircondition.com/app.php/en/news/air-conditioning-technology |
| AC inverter dapat menurunkan konsumsi energi dibanding sistem on/off | hingga 30% (klaim produsen) | RESMI | Daikin, "Inverter Technology" leaflet, §"Energy efficient" — https://www.daikin.eu/content/dam/global-assets/DameaWebsite/AboutUs/DaikinInnovation/InverterTechnology/ProInverter%20Leaflet%20Final.pdf |
| Rangkaian inverter terdiri dari tiga bagian: penyearah (AC→DC), DC bus (penyimpan energi), dan inverter (membuat AC baru dengan frekuensi yang sesuai) | 3 bagian | RESMI | Daikin, "ProInverter" leaflet, §"What is Inverter Technology?" — https://www.daikin.eu/content/dam/global-assets/DameaWebsite/AboutUs/DaikinInnovation/InverterTechnology/ProInverter%20Leaflet%20Final.pdf |
| Penyearah mengubah arus bolak-balik menjadi arus searah; DC bus menyimpan energi sementara; inverter menghasilkan AC tiga fase dengan frekuensi yang bisa diatur | — | RESMI | Daikin, "The Daikin Difference" training guide, §"Inverter Drive" — https://apps.goodmanmfg.com/training/files/54aeb0683a735TB-C102-The-Daikin-Difference.pdf |
| IPM berisi tiga IGBT komplementer; saklar ini dikendalikan PWM dan mengalirkan tegangan DC bus ke belitan stator kompresor secara bergantian, menghasilkan medan magnet berputar yang mendorong rotor | 3 IGBT komplementer | RESMI | Gree, "DC Inverter Multi VRF System II Service Manual", §4.2 "Main Electric Parts" — https://gree.gr/wp-content/uploads/2025/07/SM_GMV5-Mini-Slim.pdf |
| IGBT menyala-mati ribuan kali per detik untuk membentuk gelombang sinusoidal; frekuensi switching menentukan kecepatan kompresor | — | RESMI | GREE Comfort, "How Inverter Driven Compressors Work" — https://www.greecomfort.com/news-and-events/how-inverter-driven-compressors-work |
| Motor kompresor inverter memakai magnet permanen; kecepatan putarnya dikendalikan oleh frekuensi yang dikirim inverter | — | RESMI | Toshiba, "Air conditioning technology", §Motor — https://www.toshiba-aircondition.com/app.php/en/news/air-conditioning-technology ; Daikin, "The Daikin Difference", §"Inverter Technology" |
| Frekuensi target kompresor dihitung dari suhu termistor ruangan dibanding suhu setelan, ditambah batas perlindungan dan suhu luar | — | RESMI | Gree, "Service Manual" (JF00305975), §1.2 "Frequency Principle" — https://gree.gr/wp-content/uploads/2026/06/JF00305975-Service-manual-9k-12k-18k-24k.pdf |
| Contoh rentang frekuensi operasi kompresor inverter | 30–130 Hz | RESMI | Daikin, "The Daikin Difference" training guide (contoh grafik frekuensi 30–130 Hz) — https://apps.goodmanmfg.com/training/files/54aeb0683a735TB-C102-The-Daikin-Difference.pdf |
| Perlindungan IPM menurunkan frekuensi saat suhu IPM tinggi, lalu menghentikan unit bila terlalu panas | 87 °C / 95 °C | RESMI | Breez, "Perfetto DC Inverter Service Manual", §6.1.10.4 — https://docs.breez.ru/catalog/royal-clima/perfetto-dc-eu-inverter-2024/perfetto-dc-eu-inverter-2024-service-manual-or.pdf |

## Accuracy notes

- "Kompresor AC biasa digerakkan relai, saklar listrik, dan kapasitor" adalah
  penyederhanaan untuk jalur daya kompresor. Unit nyata juga punya termostat,
  proteksi arus, dan komponen lain; narasi membatasi klaim pada penggerak
  kompresor.
- Klaim "lebih hemat" di narasi bersifat kualitatif. Angka 30% adalah klaim
  produsen di leaflet Daikin, bukan hasil uji independen; angka itu tidak
  muncul di narasi atau di layar. Jangan menaikkan klaim menjadi "pasti hemat"
  atau menyebut persentase tanpa pengujian sendiri.
- "Kompresornya nyala-mati" di S01 adalah penyederhanaan dari kompresor satu
  kecepatan yang bekerja penuh saat menyala lalu berhenti saat suhu tercapai.
  Unit tetap mendapat listrik; yang berhenti adalah kompresornya.
- Tidak semua AC inverter identik. Sebagian memakai PFC aktif, reaktor, atau
  motor reluctance DC; film menampilkan topologi umum IPM + motor BLDC.
- "Tiga gelombang" berarti keluaran tiga fase. Kompresor inverter umumnya
  motor BLDC tiga fase; jumlah fase dan jenis motor bisa berbeda antar model.
- Rentang 30–130 Hz adalah contoh dari materi training Daikin, bukan angka
  universal. Angka ini tidak muncul di narasi atau di layar.
- Suhu perlindungan 87 °C / 95 °C adalah contoh dari satu service manual; angka
  ini tidak muncul di narasi atau di layar.
- Kata "freon" tidak dipakai; narasi memakai "gas pendingin" agar netral.
- "Daya listrik ikut turun" berlaku saat frekuensi turun dan beban pendinginan
  turun; bukan klaim bahwa daya selalu turun linear.
