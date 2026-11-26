"""align_captions.py — selaraskan naskah tertulis dengan words.json.

Whisper sering menulis "sian" untuk "cyan", "cel" untuk "sel",
"pixel" untuk "piksel", dan angka sebagai digit. Modul ini
mengembalikan waktu per kata untuk kata-kata NASKAH ASLI, supaya
caption di layar tetap ejaan yang benar.

words.json punya dua schema yang sama-sama dibaca di sini:

- lama: list datar ``[{word, start, end}, ...]``
- baru: objek ``{dur, offset, tail, sentences, words}``; tiap kata
  membawa ``sid`` (ID kalimat).

Pakai ``muat_words(path)`` kalau butuh metadata. ``muat()`` tetap
mengembalikan ``(kata_naskah, teks_naskah)`` untuk kedua schema.
"""

import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import production_root  # noqa: E402

ROOT = production_root()
NASKAH = ROOT / "01-riset" / "naskah.txt"
WORDS_JSON = ROOT / "04-audio" / "words.json"

NUMBER_WORDS = {
    "1": "satu", "2": "dua", "3": "tiga", "4": "empat",
    "5": "lima", "6": "enam", "7": "tujuh", "8": "delapan",
    "9": "sembilan", "10": "sepuluh",
}

VARIANTS = {
    "sian": "cyan",
    "ka": "k",
    "pixel": "piksel",
    "supixel": "subpiksel",
    "cel": "sel",
    "receptor": "reseptor",
    "diga": "tiga",
}


def normalisasi(kata: str) -> str:
    kata = unicodedata.normalize("NFKD", kata)
    kata = kata.encode("ascii", "ignore").decode("ascii")
    kata = kata.lower().strip()
    kata = re.sub(r"[^\w\-]", "", kata)
    kata = NUMBER_WORDS.get(kata, kata)
    return VARIANTS.get(kata, kata)


def token_naskah(teks: str) -> list[str]:
    return [w for w in teks.split() if w.strip()]


def token_transkrip(words: list[dict]) -> list[dict]:
    """Pecah 'sika' jadi 'si' + 'ka' dengan waktu terbagi."""
    hasil = []
    for w in words:
        teks = w["word"].strip()
        if normalisasi(teks) == "sika":
            mid = (w["start"] + w["end"]) / 2
            hasil.append({"word": "si", "start": w["start"], "end": mid})
            hasil.append({"word": "ka", "start": mid, "end": w["end"]})
        else:
            hasil.append({
                "word": teks,
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
    return hasil


def skor_kemiripan(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if len(a) >= 3 and len(b) >= 3 and (a.startswith(b) or b.startswith(a)):
        return 0.85
    return SequenceMatcher(None, a, b).ratio()


def sejajarkan(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """Needleman-Wunsch sederhana; return pasangan index yang cocok."""
    n, m = len(a), len(b)
    gap = -1.6
    skor = [[0.0] * (m + 1) for _ in range(n + 1)]
    jejak = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        skor[i][0] = gap * i
        jejak[i][0] = "atas"
    for j in range(1, m + 1):
        skor[0][j] = gap * j
        jejak[0][j] = "kiri"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = skor_kemiripan(a[i - 1], b[j - 1])
            cocok = skor[i - 1][j - 1] + (2.2 if s >= 0.62 else -1.2)
            atas = skor[i - 1][j] + gap
            kiri = skor[i][j - 1] + gap

            if cocok >= atas and cocok >= kiri:
                skor[i][j] = cocok
                jejak[i][j] = "diagonal"
            elif atas >= kiri:
                skor[i][j] = atas
                jejak[i][j] = "atas"
            else:
                skor[i][j] = kiri
                jejak[i][j] = "kiri"

    pasangan = []
    i, j = n, m
    while i > 0 or j > 0:
        arah = jejak[i][j]
        if arah == "diagonal":
            pasangan.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif arah == "atas":
            i -= 1
        else:
            j -= 1
    pasangan.reverse()
    return pasangan


def selaraskan(naskah: str, words: list[dict],
               sids: list[str] | None = None) -> list[dict]:
    """Return [{word, start, end, display}] untuk tiap kata naskah.

    ``sids`` opsional: satu ID kalimat per token naskah. Kalau diisi,
    tiap hasil (termasuk kata interpolasi) membawa ``sid``.
    """
    asli = token_naskah(naskah)
    trans = token_transkrip(words)

    if sids is not None and len(sids) != len(asli):
        raise ValueError(
            f"jumlah SID ({len(sids)}) != jumlah kata naskah ({len(asli)})"
        )

    a = [normalisasi(w) for w in asli]
    b = [normalisasi(w["word"]) for w in trans]

    pasangan = sejajarkan(a, b)

    hasil = [None] * len(asli)
    for i, j in pasangan:
        hasil[i] = {
            "word": asli[i],
            "display": asli[i],
            "start": trans[j]["start"],
            "end": trans[j]["end"],
        }
        if sids is not None:
            hasil[i]["sid"] = sids[i]

    # Kata yang tidak punya pasangan: interpolasi dari tetangga.
    for i in range(len(hasil)):
        if hasil[i] is not None:
            continue
        kiri = next((hasil[k] for k in range(i - 1, -1, -1)
                     if hasil[k] is not None), None)
        kanan = next((hasil[k] for k in range(i + 1, len(hasil))
                      if hasil[k] is not None), None)
        if kiri and kanan:
            start = kiri["end"]
            end = kanan["start"]
        elif kiri:
            start, end = kiri["end"], kiri["end"] + 0.25
        elif kanan:
            start, end = max(0.0, kanan["start"] - 0.25), kanan["start"]
        else:
            start, end = 0.0, 0.25
        hasil[i] = {
            "word": asli[i],
            "display": asli[i],
            "start": start,
            "end": max(end, start + 0.08),
        }
        if sids is not None:
            hasil[i]["sid"] = sids[i]

    # Rapikan overlap kecil.
    for i in range(1, len(hasil)):
        if hasil[i]["start"] < hasil[i - 1]["end"]:
            mid = (hasil[i]["start"] + hasil[i - 1]["end"]) / 2
            hasil[i - 1]["end"] = mid
            hasil[i]["start"] = mid

    return hasil


def waktu_frasa(kata: list[dict], frasa: str) -> float | None:
    """Cari waktu mulai frasa (setelah normalisasi) di daftar kata."""
    target = [normalisasi(w) for w in frasa.split()]
    sumber = [normalisasi(w["display"]) for w in kata]
    for i in range(len(sumber) - len(target) + 1):
        if sumber[i:i + len(target)] == target:
            return kata[i]["start"]
    return None


def muat_words(words_path: Path = WORDS_JSON) -> tuple[list[dict], dict]:
    """Baca words.json schema lama (list) atau baru (objek).

    Return ``(words, meta)``. Untuk schema lama ``meta`` kosong; untuk
    schema baru ``meta`` berisi ``dur``, ``offset``, ``tail``, dan
    ``sentences``.
    """
    data = json.loads(words_path.read_text(encoding="utf-8"))

    if isinstance(data, list):
        words = []
        for w in data:
            words.append({
                "word": w["word"],
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
        return words, {}

    if isinstance(data, dict):
        kata = data.get("words")
        if not isinstance(kata, list):
            raise ValueError(f"{words_path}: 'words' bukan list")
        words = []
        for w in kata:
            item = {
                "word": w["word"],
                "start": float(w["start"]),
                "end": float(w["end"]),
            }
            if "sid" in w:
                item["sid"] = w["sid"]
            words.append(item)
        meta = {k: v for k, v in data.items() if k != "words"}
        return words, meta

    raise ValueError(f"{words_path}: schema tidak dikenal ({type(data).__name__})")


def muat(naskah_path: Path = NASKAH,
         words_path: Path = WORDS_JSON) -> tuple[list[dict], str]:
    naskah = naskah_path.read_text(encoding="utf-8").strip()
    words, _ = muat_words(words_path)
    return selaraskan(naskah, words), naskah


if __name__ == "__main__":
    kata, naskah = muat()
    print(f"{len(kata)} kata naskah")
    for k in kata:
        print(f"{k['start']:6.2f}-{k['end']:6.2f}  {k['word']}")
    print("---")
    for frasa in [
        "Buka printer", "Layar memancarkan", "Merah hijau biru dicampur",
        "Tinta menyerap cahaya", "Cyan menyerap merah",
        "Kenapa bukan tinta", "Tiga tinta itu", "Satu piksel berisi",
        "Jadi layar menambah", "Dua cara satu trik",
    ]:
        print(f"{waktu_frasa(kata, frasa)!s:>8}  {frasa}")
