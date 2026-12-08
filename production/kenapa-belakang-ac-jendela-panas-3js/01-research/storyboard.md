# Storyboard — "Kenapa belakang AC jendela panas?" (Three.js)

The visual contract for Gate 0. One row = one beat. The plan follows the
approved core question ("kenapa belakang AC panas?") and the 15 narration
sentences. The narration and audio are inherited unchanged from the previous
production; only the camera language changes.

Set: silver studio plate (`#e9ebee`), one dividing wall with a window opening.
The window AC sits in the opening, its indoor vent facing **+Z** and its round
outdoor fan facing **−Z** (the glTF frame keeps `+Z` = the front face the
camera reads as "into the room"). Every shot is a **perspective** camera with a
lens shift (not an orthographic camera): subject height in frame is set by
`rig(height, fill)`, and the subject is lifted by a pure lens shift so text
areas stay clear. Illustration language: blue emission = cold air path, orange
emission = hot refrigerant / hot air, blue/orange tube = refrigerant loop by
leg, obsidian arrowheads = flow direction.

Main object: window AC model from Poly Pizza (CC BY 3.0, J-Toastie —
`01-research/models.json`), split by material into shell, fan blade, fan cage,
and inner liner so the shell can be ghosted for the cutaway.

## Beat table

| SID | Object | Action | Role |
|---|---|---|---|
| S01 | Unit_Body, Unit_Cage, Unit_Fan, Wall_Left | Close-up tiga perempat dari sisi luar: kisi bundar kipas memenuhi dua pertiga frame, kamera menahan di kanan-belakang unit, kipas berputar pelan, dinding krem memotong tepi kiri | Hook |
| S02 | Unit_Body, Vent_Frame, Unit_Cage, Wall_Right | Kamera orbit 40 derajat ke sisi dalam jendela: kisi ventilasi dalam terlihat, panah biru pendek keluar dari celah, ekor panah oranye masih terlihat di belakang unit, kamera bergerak pelan | Hook |
| S03 | Unit_Body, Vent_Slat, Wall_Left | Kamera berhenti di sudut samping, unit membelah frame jadi dua, panah biru di sisi dalam dan panah oranye di sisi luar bergerak berlawanan arah, kamera menahan | Hook |
| S04 | Wall_Left, Wall_Right, Trim, Unit_Body | Kamera mundur: dinding tebal dengan bukaan jendela terlihat utuh, unit menembusnya, panah biru dan oranye mengalir melewati dinding, kamera mundur pelan | Sebab |
| S05 | Vent_Frame, Vent_Slat, Unit_Inner | Semua panah memudar; unit utuh membeku di tengah frame, kamera menahan dekat pada ventilasi dalam, memberi jeda satu tarikan napas | Sebab |
| S06 | Unit_Body, Unit_Cage, Unit_Fan | Panah oranye besar mengalir dari kisi belakang ke luar jendela, panah biru tipis masuk ke kisi depan, kamera mundur sedikit agar keduanya masuk frame | Sebab |
| S07 | Evaporator_Coil, Compressor, Condenser_Coil, Expansion_Valve, Pipe_Cold_Gas, Pipe_Hot_Gas, Pipe_Liquid, Pipe_Cold_In | Cutaway langsung: kamera memotong ke meja terbuka tanpa tutup yang diangkat, empat komponen tersusun kiri ke kanan, satu sirkuit pipa bersambung, panah obsidian di tiap kaki, kamera menahan lebar | Mekanisme |
| S08 | Evaporator_Coil, Pipe_Cold_In, Vent_Slat | Kamera masuk ke koil evaporator di sisi dalam: sirip aluminium biru, panah biru dari udara kamar menembus sirip, gelembung kecil muncul di dalam pipa, kamera menahan | Mekanisme |
| S09 | Compressor, Pipe_Cold_Gas | Kamera bergeser ke kompresor silinder hitam, badan kompresor berdenyut pelan dan pipa hisap bergetar, warna panah berubah dari biru ke oranye di mulut kompresor, kamera menahan | Mekanisme |
| S10 | Compressor, Pipe_Hot_Gas | Pipa keluar kompresor menyala oranye terang, lima garis panas naik dari pipa, kamera menahan dekat pada sambungan pipa | Mekanisme |
| S11 | Condenser_Coil, Unit_Cage, Unit_Fan | Kamera pindah ke koil kondensor di sisi luar: kipas bundar berputar lebih cepat, sirip melepas panas oranye ke udara, kamera menahan | Mekanisme |
| S12 | Expansion_Valve, Pipe_Hot_Gas, Pipe_Cold_In | Close-up pada badan katup dan dua sambungan pipa, warna refrigeran berubah dari oranye ke biru tepat setelah katup, kabut dingin tipis keluar, kamera menahan | Mekanisme |
| S13 | Wall_Left, Wall_Right, Unit_Body, Vent_Slat, Room_Floor | Kamera kembali ke sisi dalam: ruangan biru dingin, AC di jendela, panah oranye keluar menembus dinding, kamera menahan lebar dari dalam kamar | Akibat |
| S14 | Unit_Body, Unit_Cage, Unit_Fan, Wall_Left | Kamera kembali ke sisi luar seperti frame pertama, kisi bundar memenuhi dua pertiga frame, garis panas oranye naik, kipas berputar pelan, kamera kembali ke posisi awal | Akibat |
| S15 | Unit_Body, Unit_Cage, Unit_Fan, Wall_Left | Kamera mundur sedikit ke posisi pembuka film, unit utuh di jendela, panah biru dan oranye seimbang lalu memudar, frame terakhir sama dengan frame pertama | Loop |

## Rules that are checked

- Every narration SID has one beat (S01–S15).
- The hook object (`Unit_Body`, `Unit_Cage`, `Unit_Fan`) appears again in the
  last beat; the last beat returns the camera to the first frame pose.
- Six shots: `s1`=S01–S03, `s2`=S04–S06, `s3`=S07, `s4`=S08–S10, `s5`=S11–S12,
  `s6`=S13–S15 (see `02-three/beats.json`).
- Motion is cyclic in value and velocity over the film; periodic effects use an
  integer number of cycles so the guard frame (t=0) matches frame 1.
