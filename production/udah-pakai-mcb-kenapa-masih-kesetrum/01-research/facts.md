# Facts — Udah pakai MCB, kenapa masih kesetrum?

Film: ~60 s, vertical 1080×1920, 30 fps.
Every number that appears on screen must be verifiable. Label: **RESMI**,
**MEDIA**, or **DIMODELKAN** (official source, media, modeled).

## Core answer

MCB (Miniature Circuit Breaker) memutus rangkaian kalau arusnya lebih besar dari
rating — untuk overload dan short circuit. MCB tidak membandingkan arus fasa
dengan arus netral, jadi arus bocor kecil yang lewat tubuh manusia (puluhan
miliampere) tidak terdeteksi. Perlindungan arus bocor memakai RCD/RCBO/ELCB
(atau GFCI di Amerika): perangkat ini menjumlahkan arus fasa dan netral, dan
memutus kalau selisihnya melewati ambang. Di IEC, ambang umum untuk perlindungan
tambahan adalah 30 mA; RCBO menggabungkan fungsi MCB dan RCD dalam satu alat.

## Facts

| Fact | Number / value | Label | Source |
|---|---|---|---|
| MCB memutus arus lebih (overload dan short circuit); trip curve C punya magnetic trip 5–10× arus nominal dan thermal trip 1,13–1,45× arus nominal | Kurva C: 5–10× In; termal 1,13–1,45× In | RESMI | ABB, "What you need to know about miniature circuit breaker trip curves", https://library.e.abb.com/public/b5acf03b2a1f42e3b08ed2fc27672c30/What%20you%20need%20to%20know%20about%20MCB%20trip%20curves.pdf ; IEC 60898-1 |
| Contoh alat di film: MCB 2P C16, arus nominal 16 A, kurva C | 16 A | RESMI | Innerscene, "DIN-rail miniature circuit breaker MCB 2P C16", https://www.innerscene.com/tools/library/3d-parts/din-rail-miniature-circuit-breaker-mcb-2p-c16-6c5e06a6 (model generik; angka cetak bukan sertifikasi) |
| RCBO = MCB + RCD dalam satu alat; RCBO diatur IEC 61009-1 | — | RESMI | Schneider Electric, "Earth Fault Protection", https://ckm-content.se.com/ckmContent/sfc/servlet.shepherd/document/download/0691H00000FIHgfQAH ; IEC 61009-1:2024, https://webstore.iec.ch/en/publication/67981 |
| RCD/RCBO 30 mA: tidak boleh trip di 15 mA (0,5 IΔn); wajib trip di 30 mA maksimal 300 ms; di 60 mA (2 IΔn) maksimal 150 ms; di 150 mA (5 IΔn) maksimal 40 ms | 30 mA; 300 ms; 150 ms; 40 ms | RESMI | Schneider Electric, "Earth Fault Protection", https://ckm-content.se.com/ckmContent/sfc/servlet.shepherd/document/download/0691H00000FIHgfQAH ; IEC 61009-1 |
| 30 mA adalah nilai umum perlindungan tambahan untuk stopkontak sampai 32 A | 30 mA | RESMI | Schneider Electric, "Earth Fault Protection" (mengacu IEC 60364-4-41), https://ckm-content.se.com/ckmContent/sfc/servlet.shepherd/document/download/0691H00000FIHgfQAH |
| GFCI Class A (AS, UL 943) trip pada arus ke tanah 4–6 mA; contoh perangkat 120 V 60 Hz | 4–6 mA | RESMI | UL Solutions Code Authorities, "Understanding Ground Fault and Leakage Current Protection", https://code-authorities.ul.com/about/blog/understanding-ground-fault-and-leakage-current-protection ; UL 943 |
| Ambang let-go orang dewasa sekitar 5–10 mA; arus 40–50 mA selama 1–3 detik atau lebih bisa memicu fibrilasi ventrikel; 400–500 mA selama 0,1–1 detik juga bisa fatal | 5–10 mA; 40–50 mA; 400–500 mA | RESMI | IEC 60479-1:2018, dirangkum di ASSP, "Fatal Ground Fault", https://www.assp.org/docs/default-source/psj-articles/mtricketts_1021.pdf |
| Perbandingan skala MCB 16 A dengan arus bocor 30 mA: 16 A / 0,03 A = 533,3× | 533,3× | DIMODELKAN | Dihitung dari 16 A (rating contoh) dan 30 mA; rumus ditulis di layar jika angka ini dipakai |
| Tegangan rumah di Indonesia 220 V / 50 Hz | 220 V; 50 Hz | RESMI | PLN / SNI 04-0225 (konteks; tidak ditampilkan sebagai angka di film) |
| Model 3D MCB/RCBO adalah model generik CC0 dari Innerscene; angka yang tercetak di model bukan sertifikasi | — | MEDIA | Innerscene model pages: https://www.innerscene.com/tools/library/3d-parts/din-rail-miniature-circuit-breaker-mcb-2p-c16-6c5e06a6 ; https://www.innerscene.com/tools/library/3d-parts/din-rail-rcbo-c16-30-ma-a0b87b20 |

## Accuracy notes

- Angka 30 mA dan 0,3 detik yang muncul di layar adalah batas maksimum RCBO/ELCB
  tipe umum menurut IEC 61009-1, bukan jaminan bahwa setiap perangkat trip tepat
  di angka itu. Perangkat yang baik trip di antara 15–30 mA; 300 ms adalah batas
  waktu pada 30 mA.
- GFCI adalah istilah AS (UL 943, 4–6 mA, 120 V 60 Hz). ELCB/RCBO di sistem IEC
  230 V memakai 30 mA. Film menyebut ketiganya sebagai keluarga alat arus bocor;
  angka 30 mA/0,3 detik adalah contoh IEC untuk ELCB/RCBO, bukan spesifikasi GFCI.
  Di narasi, S13 menyebut 30 mA khusus untuk ELCB atau RCBO; GFCI tidak diklaim
  punya ambang 30 mA.
- RCD/RCBO adalah perlindungan tambahan, bukan pengganti grounding, isolasi ganda,
  atau pemutus arus yang benar. Alat ini membatasi durasi sengatan; tidak menjamin
  tubuh tidak merasakan apa pun.
- "Puluhan miliampere" adalah rentang arus sengatan yang mungkin; arus sebenarnya
  bergantung pada tegangan, resistansi tubuh, kelembapan kulit, luas kontak, dan
  jalur arus. Nilai 30 mA adalah ambang alat, bukan ambang aman tubuh.
- MCB "turun kalau arusnya kebesaran" mencakup overload (mis. terlalu banyak alat)
  dan short circuit; bukan hanya korsleting.
- Model 3D C16/30 mA adalah model visual generik; jangan diklaim sebagai produk
  bersertifikat atau merek tertentu.
