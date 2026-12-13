"""align_captions.py — align the written narration with words.json.

Whisper often writes "sian" for "cyan", "cel" for "sel", "pixel" for "piksel",
and numbers as digits. This module returns per-word timing for the words of
the ORIGINAL NARRATION, so the on-screen caption keeps the correct spelling.

words.json is always an object
``{dur, offset, tail, sentences, words}``; each word carries ``sid``
(sentence ID). Use ``load_words(path)`` when you need the metadata. ``load()``
returns ``(word_list, narration_text)``.
"""

import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from narration_tags import plain_narration, strip_tags  # noqa: E402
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


def narration_tokens(text: str) -> list[str]:
    """Narration words without SIDs, comments, or inline TTS tags.

    `narration.txt` may prefix each sentence with `S01|` and may carry HeyGen
    tags such as `[serious]`/`[pause]`. Stage 2 strips both before counting,
    but `load()` reads the raw file, so without this the prefix or tag would
    leak into the karaoke caption as a spoken word.
    """
    tokens = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        stripped = re.sub(r"^S\d{1,3}\s*[|:]\s*", "", stripped,
                          flags=re.IGNORECASE)
        stripped = strip_tags(stripped)
        tokens.extend(w for w in stripped.split() if w.strip())
    return tokens


def transcript_tokens(words: list[dict]) -> list[dict]:
    """Split 'sika' into 'si' + 'ka' with the timing divided."""
    result = []
    for w in words:
        text = w["word"].strip()
        if normalize(text) == "sika":
            mid = (w["start"] + w["end"]) / 2
            result.append({"word": "si", "start": w["start"], "end": mid})
            result.append({"word": "ka", "start": mid, "end": w["end"]})
        else:
            result.append({
                "word": text,
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
    return result


def similarity_score(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if len(a) >= 3 and len(b) >= 3 and (a.startswith(b) or b.startswith(a)):
        return 0.85
    return SequenceMatcher(None, a, b).ratio()


def align_pairs(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """Simple Needleman-Wunsch; return the index pairs that match."""
    n, m = len(a), len(b)
    gap = -1.6
    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    jejak = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        score[i][0] = gap * i
        jejak[i][0] = "atas"
    for j in range(1, m + 1):
        score[0][j] = gap * j
        jejak[0][j] = "kiri"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = similarity_score(a[i - 1], b[j - 1])
            matches = score[i - 1][j - 1] + (2.2 if s >= 0.62 else -1.2)
            top = score[i - 1][j] + gap
            left = score[i][j - 1] + gap

            if matches >= top and matches >= left:
                score[i][j] = matches
                jejak[i][j] = "diagonal"
            elif top >= left:
                score[i][j] = top
                jejak[i][j] = "atas"
            else:
                score[i][j] = left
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
    """Return [{word, start, end, display}] for each narration word.

    ``sids`` is optional: one sentence ID per narration token. When given,
    every result (including interpolated words) carries ``sid``.
    """
    original = narration_tokens(narration)
    trans = transcript_tokens(words)

    if sids is not None and len(sids) != len(original):
        raise ValueError(
            f"number of SIDs ({len(sids)}) != number of narration words ({len(original)})"
        )

    a = [normalize(w) for w in original]
    b = [normalize(w["word"]) for w in trans]

    pasangan = align_pairs(a, b)

    result = [None] * len(original)
    for i, j in pasangan:
        result[i] = {
            "word": original[i],
            "display": original[i],
            "start": trans[j]["start"],
            "end": trans[j]["end"],
        }
        if sids is not None:
            result[i]["sid"] = sids[i]

    # Words with no match: interpolate from the neighbours.
    for i in range(len(result)):
        if result[i] is not None:
            continue
        left = next((result[k] for k in range(i - 1, -1, -1)
                     if result[k] is not None), None)
        right = next((result[k] for k in range(i + 1, len(result))
                      if result[k] is not None), None)
        if left and right:
            start = left["end"]
            end = right["start"]
        elif left:
            start, end = left["end"], left["end"] + 0.25
        elif right:
            start, end = max(0.0, right["start"] - 0.25), right["start"]
        else:
            start, end = 0.0, 0.25
        result[i] = {
            "word": original[i],
            "display": original[i],
            "start": start,
            "end": max(end, start + 0.08),
        }
        if sids is not None:
            result[i]["sid"] = sids[i]

    # Tidy up small overlaps.
    for i in range(1, len(result)):
        if result[i]["start"] < result[i - 1]["end"]:
            mid = (result[i]["start"] + result[i - 1]["end"]) / 2
            result[i - 1]["end"] = mid
            result[i]["start"] = mid

    return result


def phrase_time(word: list[dict], phrase: str) -> float | None:
    """Find the start time of a phrase (after normalization) in the word list."""
    target = [normalize(w) for w in phrase.split()]
    source = [normalize(w["display"]) for w in word]
    for i in range(len(source) - len(target) + 1):
        if source[i:i + len(target)] == target:
            return word[i]["start"]
    return None


def load_words(words_path: Path = WORDS_JSON) -> tuple[list[dict], dict]:
    """Read the words.json object schema.

    Returns ``(words, meta)``; ``meta`` holds ``dur``, ``offset``, ``tail``,
    and ``sentences``.
    """
    data = json.loads(words_path.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError(
            f"{words_path}: words.json must be an object "
            "{dur, offset, tail, sentences, words}"
        )

    word = data.get("words")
    if not isinstance(word, list):
        raise ValueError(f"{words_path}: 'words' is not a list")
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


def load(narration_path: Path = NARRATION_TEXT,
         words_path: Path = WORDS_JSON) -> tuple[list[dict], str]:
    narration = plain_narration(
        narration_path.read_text(encoding="utf-8")
    )
    words, _ = load_words(words_path)
    return align(narration, words), narration


if __name__ == "__main__":
    word, narration = load()
    print(f"{len(word)} narration words")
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
