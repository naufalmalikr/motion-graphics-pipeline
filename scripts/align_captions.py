"""align_captions.py — selaraskan naskah tertulis dengan words.json.

Whisper sering menulis "sian" untuk "cyan", "cel" untuk "sel",
"pixel" untuk "piksel", dan angka sebagai digit. Modul ini
mengembalikan waktu per kata untuk kata-kata NASKAH ASLI, supaya
caption di layar tetap ejaan yang benar.

words.json selalu berbentuk objek
``{dur, offset, tail, sentences, words}``; tiap kata membawa ``sid``
(ID kalimat). Pakai ``muat_words(path)`` kalau butuh metadata. ``muat()``
mengembalikan ``(kata_naskah, teks_naskah)``.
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
NARRATION_TEXT = ROOT / "01-research" / "narration.txt"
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


def normalize(word: str) -> str:
    word = unicodedata.normalize("NFKD", word)
    word = word.encode("ascii", "ignore").decode("ascii")
    word = word.lower().strip()
    word = re.sub(r"[^\w\-]", "", word)
    word = NUMBER_WORDS.get(word, word)
    return VARIANTS.get(word, word)


def narration_tokens(teks: str) -> list[str]:
    return [w for w in teks.split() if w.strip()]


def transcript_tokens(words: list[dict]) -> list[dict]:
    """Pecah 'sika' jadi 'si' + 'ka' dengan waktu terbagi."""
    hasil = []
    for w in words:
        teks = w["word"].strip()
        if normalize(teks) == "sika":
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


def similarity_score(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if len(a) >= 3 and len(b) >= 3 and (a.startswith(b) or b.startswith(a)):
        return 0.85
    return SequenceMatcher(None, a, b).ratio()


def align_pairs(a: list[str], b: list[str]) -> list[tuple[int, int]]:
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
            s = similarity_score(a[i - 1], b[j - 1])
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


def align(narration: str, words: list[dict],
               sids: list[str] | None = None) -> list[dict]:
    """Return [{word, start, end, display}] untuk tiap kata naskah.

    ``sids`` opsional: satu ID kalimat per token naskah. Kalau diisi,
    tiap hasil (termasuk kata interpolasi) membawa ``sid``.
    """
    asli = narration_tokens(narration)
    trans = transcript_tokens(words)

    if sids is not None and len(sids) != len(asli):
        raise ValueError(
            f"jumlah SID ({len(sids)}) != jumlah kata naskah ({len(asli)})"
        )

    a = [normalize(w) for w in asli]
    b = [normalize(w["word"]) for w in trans]

    pasangan = align_pairs(a, b)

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


def phrase_time(word: list[dict], phrase: str) -> float | None:
    """Cari waktu mulai frasa (setelah normalisasi) di daftar kata."""
    target = [normalize(w) for w in phrase.split()]
    sumber = [normalize(w["display"]) for w in word]
    for i in range(len(sumber) - len(target) + 1):
        if sumber[i:i + len(target)] == target:
            return word[i]["start"]
    return None


def load_words(words_path: Path = WORDS_JSON) -> tuple[list[dict], dict]:
    """Baca words.json schema objek.

    Return ``(words, meta)``; ``meta`` berisi ``dur``, ``offset``, ``tail``,
    dan ``sentences``.
    """
    data = json.loads(words_path.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError(
            f"{words_path}: words.json harus objek "
            "{dur, offset, tail, sentences, words}"
        )

    word = data.get("words")
    if not isinstance(word, list):
        raise ValueError(f"{words_path}: 'words' bukan list")
    words = []
    for w in word:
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


def load(naskah_path: Path = NARRATION_TEXT,
         words_path: Path = WORDS_JSON) -> tuple[list[dict], str]:
    narration = naskah_path.read_text(encoding="utf-8").strip()
    words, _ = load_words(words_path)
    return align(narration, words), narration


if __name__ == "__main__":
    word, narration = load()
    print(f"{len(word)} kata naskah")
    for k in word:
        print(f"{k['start']:6.2f}-{k['end']:6.2f}  {k['word']}")
    print("---")
    for phrase in [
        "Buka printer", "Layar memancarkan", "Merah hijau biru dicampur",
        "Tinta menyerap cahaya", "Cyan menyerap merah",
        "Kenapa bukan tinta", "Tiga tinta itu", "Satu piksel berisi",
        "Jadi layar menambah", "Dua cara satu trik",
    ]:
        print(f"{phrase_time(word, phrase)!s:>8}  {phrase}")
