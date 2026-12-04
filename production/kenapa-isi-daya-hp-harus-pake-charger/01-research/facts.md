# Facts — "Kenapa isi daya HP harus pake charger?"

Film: ~62 s, vertical 1080×1920, 30 fps. Narasi memuat satu angka: **5 volt DC**.
Angka lain di layar (bila dipakai) adalah **50 Hz**. Label sumber:
**RESMI** (spesifikasi/manual/standar), **MEDIA** (dokumentasi pihak ketiga),
**DIMODELKAN** (hitungan sendiri, harus tampil bersama rumusnya).

## Core answer

Baterai HP adalah sel lithium-ion yang hanya boleh diisi dengan arus searah
(DC) yang tegangannya dibatasi. Listrik rumah adalah arus bolak-balik (AC)
220 V yang arahnya berubah 50 kali per detik. Charger berdiri di tengah:
menyearahkan AC menjadi DC, menurunkan tegangannya ke level USB 5 V, dan
meratakan gelombangnya. Rangkaian di dalam HP lalu menurunkan lagi tegangan
dan mengatur arus sesuai kondisi sel, dan berhenti mengisi saat sel penuh.
Powerbank bekerja dengan prinsip yang sama: ia menyimpan energi di sel DC dan
mengeluarkan 5 V DC.

## Facts

| Fact | Number / value | Label | Source |
|---|---|---|---|
| Listrik rumah tangga di Indonesia adalah AC 220 V, 50 Hz | 220 V; 50 Hz | RESMI | SNI 0225:2011 (PUIL 2011), §11.2 menyebut frekuensi 50 Hz; ketentuan 220 V untuk instalasi rumah. https://elemka.co.id/storage/regulation/1660112583.pdf |
| USB menyalurkan daya pada level nominal 5 V DC | 5 V | RESMI | USB 2.0 Specification, §4.2.1 dan Tabel 7-7 (VBUS nominal +5 V, rentang 4,75–5,25 V). https://www.usb.org/document-library/usb-20-specification |
| Arus AC berbalik arah setiap setengah siklus; 50 Hz berarti 50 siklus per detik | 50 siklus/detik | RESMI | SNI 0225:2011 (PUIL 2011), §11.2; definisi frekuensi AC. |
| Dioda jembatan (bridge rectifier) mengubah AC menjadi DC berdenyut | — | RESMI | Analog Devices Wiki, "Chapter 6: Diode applications", §6.1.2–6.1.3. https://wiki.analog.com/university/courses/electronics/text/chapter-6 |
| Kapasitor smoothing menekan ripple pada keluaran penyearah | — | RESMI | Analog Devices Wiki, §6.1.3; Rohm TechWeb, "Transformer System". https://techweb.rohm.com/product/power-ic/acdc/6 |
| Trafo step-down menurunkan tegangan AC sesuai rasio lilitan primer–sekunder | — | RESMI | Rohm TechWeb, "Transformer System". https://techweb.rohm.com/product/power-ic/acdc/6 |
| Charger switching memotong arus pada frekuensi tinggi, melewati trafo kecil, lalu disearahkan dan difilter menjadi DC | — | RESMI | Bel Fuse, "How Switch Mode Power Supplies Work, Block by Block" (blok: rectifier, bulk capacitor, MOSFET, transformer, output rectifier, filter capacitor). https://www.belfuse.com/resource-library/blog/how-switch-mode-power-supplies-work-block-by-block |
| Sel lithium-ion diisi dengan pola CC/CV: arus konstan di awal, lalu tegangan konstan; pengisian dihentikan saat arus turun di bawah 0,1C | 0,1C | RESMI | Texas Instruments, SLAA287B, "Li-Ion Battery Charger Solution Using an MSP430 MCU", §1. https://www.ti.com/lit/an/slaa287b/slaa287b.pdf |
| HP berhenti mengisi saat baterai penuh, dan menurunkan arus pengisian saat mendekati penuh | — | RESMI | Apple Support, "Charge and maintain your iPhone battery". https://support.apple.com/en-us/105105 |
| Powerbank 10.000 mAh menyimpan energi di sel lithium-ion 3,85 V dan mengeluarkan 5 V DC | 3,85 V; 5 V | RESMI | Anker MagGo Power Bank (10K), spesifikasi: battery capacity 10000mAh 3.85Vdc/38.5Wh; USB-C output 5V⎓3A. https://www.anker.com/products/a1654-maggo-10000mah-qi2-power-bank-magsafe-compatible |
| Tegangan sel lithium-ion penuh umumnya 4,1–4,2 V; tegangan ini dikendalikan oleh charger HP, bukan oleh stopkontak | 4,1–4,2 V | RESMI | Texas Instruments, SLAA287B, §1 (fully charged voltage 4.1 V atau 4.2 V). |

## Proporsi set (bukan klaim film)

Model memakai skala nyata; ini yang membuat HP, charger, powerbank, stopkontak,
lampu, dan meja proporsional satu sama lain.

| Objek | Ukuran | Sumber |
|---|---|---|
| HP | 78,45 × 9,71 × 160,9 mm | Innerscene, "6.7 inch slab smartphone" (CC0), dokumentasi aset |
| Charger | 52 × 36 × 40 mm | Innerscene, "USB wall charger, 3 ports" (CC0) |
| Powerbank | 140 × 70 × 15,3 mm | Innerscene, "Power bank 10000 mAh" (CC0) |
| Stop kontak | 70 × 115 × 7,4 mm | Innerscene, "Wall plate 1-gang with duplex receptacle" (CC0) |
| Kabel | ±1 m, koil 111,7 × 105 × 7,3 mm | Innerscene, "Charging cable USB-C to USB-C, coiled" (CC0) |
| Meja kayu | 1.134 × 706 × 800 mm | Poly Haven, "Wooden Table 02" (CC0) |
| Lampu meja | 183 × 262 × 364 mm | Poly Haven, "Industrial Pipe Lamp" (CC0) |

## Accuracy notes

- **5 V adalah level dasar USB**, bukan satu-satunya keluaran charger. Charger
  cepat bisa menegosiasikan 9 V/12 V lewat USB PD, lalu rangkaian di HP
  menurunkannya lagi. Narasi memakai level dasar 5 V; itu yang ditampilkan.
- **220 V vs 230 V.** PUIL 2011 memakai 220 V untuk instalasi rumah; standar
  IEC yang lebih baru mengharmonisasi 230 V. Film tidak menampilkan angka
  tegangan rumah; angka yang muncul hanya 5 V DC dan (bila dipakai) 50 Hz.
- **AC langsung merusak baterai** adalah konsekuensi mekanisme, bukan angka.
  Sel lithium-ion hanya boleh diisi dengan arus searah yang dikendalikan;
  arus AC membalik polaritas dan berada di luar spesifikasi sel, sehingga
  energi berubah menjadi panas dan sel rusak. Film tidak menampilkan suhu
  atau arus spesifik.
- **Cutaway charger adalah diagram yang disederhanakan**, bukan teardown produk
  Innerscene yang dipakai sebagai model eksterior. Komponen (dioda, kapasitor,
  trafo, IC switching) disusun agar alurnya terbaca, bukan untuk mereplikasi
  PCB charger tertentu.
- **HP generik, bukan merek nyata.** Model 6.7 inci generik mewakili smartphone
  terbaru; tidak ada logo atau merek di layar.
- **"Charger ada di tengah"** secara fisik: charger dihubungkan ke stopkontak
  dengan kabel AC terpisah, lalu kabel USB-C ke HP. Ini adalah penyederhanaan
  visual dari adapter dinding biasa; fungsinya sama.
