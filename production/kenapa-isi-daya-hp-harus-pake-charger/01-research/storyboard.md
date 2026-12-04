# Storyboard — "Kenapa isi daya HP harus pake charger?"

The visual contract for Gate 0. One row = one beat. This plan follows the 15
narration sentences exactly and uses real-world proportions.

## Set

Silver floor (`#c9ced6`-ish), light grey wall behind the desk, a wooden desk
standing on the floor with its back edge touching the wall. On the desk: a
6.7-inch generic smartphone lying flat with the screen up, a white USB charger
with the cable attached, a black 10,000 mAh power bank, a coiled spare cable,
and an industrial desk lamp. The wall socket is above the desk, higher than the
table top. Everything is authored at real size: table 1.134 × 0.706 × 0.800 m,
phone 78.45 × 9.71 × 160.9 mm, charger 52 × 36 × 40 mm, power bank 140 × 70 ×
15.3 mm, socket 70 × 115 mm, lamp 364 mm tall. The phone is the main object
(Innerscene, CC0); the desk and lamp are Poly Haven (CC0).

Diagram language: **orange** = AC (arah bolak-balik), **blue** = DC (satu
arah), **gold beads** = aliran muatan, **red/orange glow** = panas, **green** =
aman/penuh. The wave lines are thin emissive tubes floating above the desk;
they are diagrams, not physical cables. The camera is perspective, 26° lens,
with a lens shift so the caption area stays clear.

## Beat table

| SID | Object | Action | Camera | Background | Role |
|---|---|---|---|---|---|
| S01 | HP, charger, powerbank, lampu, meja | HP tidur di atas meja dengan layar menyala merah dan ikon baterai berdenyut; charger di kiri dengan kabel terpasang tapi belum ke HP; powerbank di kanan; lampu menyala samar; kamera menahan dekat pada layar HP lalu mulai maju pelan | Close-up tiga perempat dari kanan-atas, kamera menahan lalu push-in pelan | Meja kayu, dinding abu, lantai silver, objek lain samar di belakang | Hook |
| S02 | HP, stopkontak, lampu, charger | Kamera mundur ke medium: stopkontak di dinding terlihat lebih tinggi dari meja, lampu meja di kanan, kabel charger masih menggulung di meja; kamera berhenti dengan HP dan stopkontak dalam satu frame | Medium dari depan, kamera mundur pelan lalu menahan | Dinding abu, meja kayu, bayangan lampu di meja | Hook |
| S03 | HP, Phone_Inner, Battery_Cell, DC_Wave | Layar HP memudar transparan; kamera masuk ke potongan HP, sel baterai perak-biru terlihat di dalam frame; gelombang DC biru datar muncul di atas sel, butir emas bergerak satu arah; kamera menahan overhead | Overhead makro, kamera menahan di dalam potongan HP | Rangka HP, PCB gelap, meja kayu di luar fokus | Sebab |
| S04 | Stopkontak, AC_Wave, dinding | Kamera pindah ke stopkontak di dinding; gelombang AC oranye keluar dari soket, puncak dan lembahnya bergerak naik-turun, butir oranye berbalik arah dua kali per siklus; kamera menahan frontal | Frontal close-up pada stopkontak, kamera menahan | Dinding abu, kabel AC turun ke meja, meja di bawah frame | Sebab |
| S05 | Lampu, AC_Wave, Battery_Cell, DC_Wave | Dua close-up berurutan: lampu menyala dengan gelombang AC oranye, lalu cut pada kata "baterai" ke potongan HP dengan sel baterai dan gelombang DC biru; kedua gelombang berdenyut | Close-up frontal lampu, cut ke close-up tiga perempat potongan HP | Meja kayu, dinding abu | Sebab |
| S06 | HP, Battery_Cell, AC_Wave, Heat_0–4 | Kabel diagram menghubungkan stopkontak langsung ke sel baterai; gelombang AC oranye menghantam sel, sel berdenyut merah-orange, lima garis panas naik, kamera push-in ke sel | Close-up makro pada sel, kamera maju pelan | Rangka HP, meja kayu, gelombang AC di kiri | Sebab |
| S07 | Charger, AC_Wave, DC_Wave, HP, meja | Kamera mundur ke meja: charger putih di tengah, gelombang AC oranye masuk dari kiri, gelombang DC biru keluar ke kanan menuju HP; butir emas mengalir melalui charger; kamera orbit pelan 25 derajat | Medium close-up dari kiri-atas, kamera orbit pelan | Meja kayu, dinding abu, stopkontak di atas | Mekanisme |
| S08 | Charger_Open, Charger_PCB, Diode_Bridge, AC_Wave, DC_Wave | Tutup charger terangkat dan transparan; kamera masuk ke PCB: empat dioda membentuk jembatan, gelombang AC oranye masuk, keluar menjadi DC berdenyut biru; kamera menahan makro | Makro tiga perempat dari atas, kamera menahan | PCB hijau gelap, komponen lain samar, meja kayu | Mekanisme |
| S09 | Capacitor, DC_Wave, Charger_PCB | Kamera bergeser ke kapasitor silinder biru; gelombang DC berdenyut masuk, keluar lebih rata; kapasitor berdenyut pelan; kamera slide pendek lalu menahan | Makro dari samping, kamera slide 4 cm lalu menahan | PCB, trafo di belakang, meja kayu | Mekanisme |
| S10 | Transformer, Switch_IC, DC_Wave, Charger_PCB | Kamera pindah ke trafo: arus dipotong menjadi pulsa cepat, trafo bergetar halus, tegangan turun, keluaran menjadi garis DC datar 5 V; kamera orbit kecil | Makro tiga perempat, kamera orbit 15 derajat | PCB, kapasitor, kabel keluaran | Mekanisme |
| S11 | HP, Phone_Inner, Charge_IC, Battery_Cell, DC_Wave | Kamera kembali ke potongan HP: 5 V masuk lewat USB-C, IC pengisian menurunkan tegangan, sel mulai terisi dari bawah; kamera menahan overhead | Overhead makro, kamera menahan | Rangka HP, PCB, meja kayu | Mekanisme |
| S12 | Battery_Cell, Charge_IC, Flow_Beads | Butir emas mengalir cepat di awal, lalu melambat saat sel makin penuh; IC berdenyut pelan; kamera push-in sangat pelan ke permukaan sel | Overhead makro, kamera push-in pelan | Rangka HP, PCB, meja kayu | Mekanisme |
| S13 | Battery_Cell, Charge_Switch, Green_Ring | Sel mencapai penuh; sakelar pengisian terbuka, butir emas berhenti, cincin hijau menyala, panas hilang; kamera menahan lalu mundur sedikit | Makro, kamera menahan lalu pull-back pendek | Rangka HP, PCB, meja kayu | Akibat |
| S14 | Powerbank, PB_Open, PB_Cell, DC_Wave, HP | Kamera mundur ke meja: powerbank di kanan, kabel ke HP, tutup powerbank transparan memperlihatkan dua sel; gelombang DC biru mengalir ke HP; LED biru menyala; kamera orbit pelan | Medium close-up dari kanan-atas, kamera orbit pelan | Meja kayu, lampu, dinding abu | Akibat |
| S15 | HP, charger, powerbank, lampu, meja | LED powerbank padam, layar HP kembali merah dan ikon baterai berdenyut, kabel ke HP hilang, charger kembali seperti frame pertama; kamera kembali ke pose pembuka yang sama dan menahan | Close-up tiga perempat dari kanan-atas, kamera kembali ke pose frame pertama lalu menahan | Meja kayu, dinding abu, lantai silver, objek lain samar | Loop |

## Shot mapping

| Shot | SIDs | Beat |
|---|---|---|
| s1 | S01–S02 | hook + question: the low-battery phone and the wall socket |
| s2 | S03 | the cell stores electricity one way (DC) |
| s3 | S04–S05 | AC at the wall, then lamp vs battery (three close-ups, two cuts) |
| s4 | S06 | direct AC into the cell: heat and damage |
| s5 | S07–S09 | charger as translator, diode bridge, capacitor |
| s6 | S10–S11 | switching transformer → 5 V DC, phone steps down |
| s7 | S12–S13 | current tapers, charging stops at full |
| s8 | S14–S15 | power bank as DC source, then back to the hook |

## Rules that are checked

- Every narration SID has one beat (S01–S15).
- The hook object (`HP`) appears again in the last beat; the last beat returns
  the camera to the first frame pose.
- Motion is cyclic in value and velocity over the film; periodic effects use an
  integer number of cycles so the guard frame (t=0) matches frame 1.
- No text is drawn in the 3D canvas; all labels are HyperFrames.
- The 3D cutaway is a diagram of a generic charger, not a teardown of the
  Innerscene model; the exterior model is used for the desk shots.
