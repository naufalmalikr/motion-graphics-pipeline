# Storyboard — "Gimana AC inverter ngatur daya?"

Kontrak visual untuk Gate 0. Satu baris = satu beat. Beat adalah niat sutradara,
bukan kode: `02-three/shots/*.js` yang mengubahnya jadi objek, gerak, dan
keyframe.

## Set

Kamar tidur cutaway malam hari. Dinding bersama ada di `y=+2.0`: kamar di
`y<2`, unit luar di `y>2`. Di dalam kamar ada tempat tidur, nakas, lampu meja
yang menyala hangat, karpet, tanaman, jendela dengan tirai, dan unit AC dalam
putih modern yang dipasang di dinding. Di luar, unit luar duduk di braket dengan
pipa tembaga menembus dinding. Sisi potongan dinding di `x=+2.4` sengaja
terbuka, jadi wide section dari kanan bisa memperlihatkan unit dalam di sisi
kamar dan unit luar di sisi luar sekaligus.

Dunia komponen ada di balik panel servis unit luar: ruang servis logam dengan
kisi kipas samar, pipa tembaga, dan lampu servis dingin. Di dalamnya ada papan
AC biasa (relai, kontaktor, kapasitor) dan papan inverter (modul, kapasitor
bank, reaktor, heatsink, IPM), serta kompresor BLDC cutaway di plinth. Ruang ini
memakai skala cutaway yang lebih besar dari unit luar asli; itu konvensi film,
bukan klaim ukuran.

Bahasa ilustrasi: merah = listrik AC dari PLN, biru = DC / dingin, kuning =
bagian yang sedang dijelaskan, oranye = panas / kerja kompresor, hijau = sinyal
sensor. Semua kamera perspektif 26°, vertikal 9:16; subjek diangkat supaya 10%
atas dan 20% bawah tetap kosong untuk teks. Malam: lampu kamar hangat, luar
lebih dingin dan gelap, dunia komponen diterangi lampu servis yang dingin.

## Tabel beat

| SID | Object | Action | Camera | Background | Role |
|---|---|---|---|---|---|
| S01–S02 | Unit_Indoor, Bed, Nightstand, Lamp, Window_Curtains | Kamar tidur cutaway malam: kamera medium dari depan-kanan menahan pada unit dalam putih yang menyala, tempat tidur dan lampu hangat di latar; di akhir S02 kamera dolly maju ke arah unit dalam dan dinding, seperti mengajak keluar | Medium ke medium close-up, dolly maju pelan | dinding kamar, tempat tidur, nakas, lampu meja, jendela | Hook |
| S03 | Unit_Outdoor, Unit_Outdoor_LED, jendela kamar | Kamera meneruskan gerak keluar: unit luar masuk frame dari kanan, kamera push-in menyusur panel servis; LED merah berdenyut; jendela kamar yang hangat tetap di kiri | Medium close-up dari kanan, push-in menyusur panel | dinding luar, braket unit luar menempel dinding, jendela hangat | Sebab / transisi |
| S04–S05 | Board_Traditional, Relay_Armature, Relay_Case, Capacitor_Can, Capacitor_Roll, Board_PCB, modul inverter, Capacitor_Bank, heatsink | Cut dari panel yang menganga ke dunia baru di baliknya: ruang servis logam unit luar; kamera mulai pada papan AC biasa, relai klik beberapa kali, kapasitor cutaway berputar pelan; kamera pan ke kanan ke papan inverter yang menyala, jalur merah-biru, kapasitor bank dan heatsink terlihat | Medium dari atas tiga perempat, pan kanan dari papan biasa ke papan inverter | dinding logam, kisi kipas samar, pipa tembaga, lampu servis | Sebab |
| S06–S07 | Board_PCB, Rectifier_D1, Rectifier_D2, Rectifier_D3, Rectifier_D4, Trace_AC, Trace_DC, Capacitor_Bank, Reactor_Coil | Makro jalur daya papan inverter: titik merah berjalan dari terminal AC ke empat dioda penyearah, lalu titik biru keluar di bus DC menuju kapasitor bank; dioda menyala bergantian, kapasitor bank berdenyut pelan; kamera tracking kiri ke kanan lalu menahan di kapasitor | Makro dari atas papan, tracking pelan kiri ke kanan | papan hijau gelap, heatsink, dinding logam, lampu servis | Mekanisme |
| S08–S11 | IPM_Heatsink, IPM_IGBT_1, IPM_IGBT_2, IPM_IGBT_3, IPM_IGBT_4, IPM_IGBT_5, IPM_IGBT_6, Compressor_Shell, Compressor_Stator, Compressor_Coils, Compressor_Rotor, Compressor_Magnet_N, Compressor_Shaft | Heatsink IPM terangkat dan enam die IGBT menyala bergantian; kamera bergerak ke kompresor cutaway, tiga gelombang fase biru-hijau-oranye melayang di depan badan kompresor dengan frekuensi yang menyapu naik-turun; rotor dan magnet berputar di dalam stator, koil berdenyut | Orbit pelan dari IPM ke kompresor, close-up pada rotor | dinding logam, kisi kipas, pipa tembaga, lampu servis | Mekanisme |
| S12–S13 | Unit_Indoor, Indoor_Display, Unit_Outdoor, jendela kamar, ring daya | Match cut dari dunia komponen ke panel box unit dalam: cincin sinyal hijau berdenyut dari area display panel (sensor ada di dalam unit); kamera mundur pelan sampai wide section dari sisi cutaway kanan, unit dalam dan unit luar terlihat; ring daya oranye menyala saat ruangan panas | Medium close-up panel box unit dalam lalu pull-back ke wide section | dinding kamar, unit dalam putih, unit luar di luar dinding, jendela | Akibat / sensor |
| S14 | Unit_Indoor, Unit_Outdoor, Compressor_Shell, Compressor_Rotor, ring daya | Wide section yang sama menahan: unit dalam dan unit luar tetap di frame; unit luar dibuat transparan sehingga kompresor BLDC terlihat di dalamnya, rotor kompresor melambat, ring daya oranye meredup, LED unit dalam stabil; kamera hanya bergeser tipis | Wide section dari kanan, kamera menahan | kamar malam, dinding potongan, unit luar, jendela | Akibat |
| S15 | Unit_Indoor, Bed, Lamp, Window_Curtains, Unit_Outdoor | Kamera meninggalkan wide section dan bergerak ke arah kamar, push kembali ke pose pertama: medium unit dalam, tempat tidur dan lampu kembali di komposisi awal; unit luar keluar frame pelan | Medium dari depan-kanan, kamera kembali ke posisi awal dan menahan | kamar tidur malam, unit dalam, jendela | Loop / Closing |

## Aturan yang dicek

- Semua SID narasi punya beat: S01–S02, S03, S04–S05, S06–S07, S08–S11,
  S12–S13, S14, S15.
- Objek hook `Unit_Indoor` muncul lagi di beat terakhir; beat terakhir
  menyebut kamera kembali ke posisi awal dan komposisi sama seperti frame
  pertama.
- Delapan shot: `s1`=S01–S02, `s2`=S03, `s3`=S04–S05, `s4`=S06–S07,
  `s5`=S08–S11, `s6`=S12–S13, `s7`=S14, `s8`=S15 (lihat
  `02-three/beats.json`).
- Gerak siklik nilai dan kecepatan; LED memakai jumlah siklus penuh, rotor
  memakai putaran penuh, kamera kembali ke pose yang sama, jadi frame N+1 sama
  dengan frame 1.
- Label: `AC BIASA` di S04, `MODUL INVERTER` di S05, `PENYEARAH` di S06,
  `KAPASITOR` di S07, `IPM` di S08, `FREKUENSI` di S10, `MOTOR BLDC` di S11,
  `TERMISTOR` di S12. Label hanya muncul saat kata jangkar diucapkan.
- Tidak ada angka di layar. Frekuensi ditampilkan sebagai gelombang dan cincin
  daya, bukan angka.
