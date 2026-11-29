#!/usr/bin/env python3
"""cues.py — cue scene/overlay berbasis kata, bukan detik hardcoded.

Satu sumber waktu adalah ``04-audio/words.json`` schema
``{dur, offset, tail, sentences, words}``; tiap kata wajib punya ``sid``.
``04-audio/script.json`` opsional: kalau ada, teks/ID kalimat diambil dari
sana; kalau tidak, metadata ``sentences`` di ``words.json`` dipakai. Konten
produksi memanggil anchor kata atau kalimat; kalau naskah berubah dan audio
di-align ulang, cue ikut bergeser sendiri.

API:

    from cues import Cues

    C = Cues(words_path="production/<slug>/04-audio/words.json",
             script_path="production/<slug>/04-audio/script.json")

    C.T("S02", "printer")            # waktu mulai kata
    C.T("S02", "printer", end=True)  # waktu selesai kata
    C.sentence("S02")                # waktu mulai kalimat
    C.sentence("S02", end=True)      # waktu selesai kalimat
    C.phrase("Buka printer")         # frasa lintas SID
    C.dur                            # durasi audio (`words.dur`)

Normalisasi anchor: casefold, tanda baca dibuang, dan angka kata disamakan
dengan digit (``satu`` → ``1`` … ``dua puluh`` → ``20``). Jadi ``"6 juta"``
cocok dengan ``"enam juta"``, dan ``"1920"``/``"1080"`` tetap digit.

Anchor yang tidak ditemukan **gagal keras** (``CueError`` turunan ``KeyError``
dan ``SystemExit``) dengan pesan SID + kata + kalimat. Tidak ada nilai
cadangan diam-diam: perbaiki anchor atau naskahnya.

Tidak ada dependensi baru; modul ini hanya memakai stdlib dan
``align_captions.muat_words``.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


class CueError(KeyError, SystemExit):
    """Anchor tidak ditemukan.

    Mewarisi ``KeyError`` (untuk unit test) sekaligus ``SystemExit`` (pola
    script pipeline yang berhenti dengan pesan jelas).
    """

    def __str__(self) -> str:  # KeyError memberi tanda kutip; ini lebih bersih.
        return str(self.args[0]) if self.args else "cue tidak ditemukan"


# Angka yang lazim diucapkan di naskah. ``dua puluh`` dan ``dua belas``
# ditangani sebagai dua token di ``_norm_stream``.
_WORD_NUMBER = {
    "nol": 0,
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
    "sepuluh": 10,
    "sebelas": 11,
}


def _tokens(text: str) -> list[str]:
    """Casefold, buang aksen/tanda baca, pecah per spasi."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.casefold()
    # "1920×1080" dan tanda pisah panjang diperlakukan sebagai pemisah kata.
    text = text.replace("×", " ").replace("–", " ").replace("—", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    return text.split()


def _norm_stream(tokens: list[str]) -> list[tuple[str, int, int]]:
    """Normalisasi deret token; kembalikan ``(teks, idx_awal, idx_akhir)``.

    ``dua puluh`` menjadi satu entri ``20`` dengan idx_awal/akhir menunjuk
    dua token asli, supaya pencarian tetap bisa memetakan balik ke waktu kata.
    """
    result: list[tuple[str, int, int]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        number = _WORD_NUMBER.get(tok)

        if number is not None and i + 1 < len(tokens):
            lanjut = tokens[i + 1]
            if lanjut == "puluh" and 1 <= number <= 9:
                result.append((str(number * 10), i, i + 1))
                i += 2
                continue
            if lanjut == "belas" and 1 <= number <= 9:
                result.append((str(number + 10), i, i + 1))
                i += 2
                continue

        if number is not None:
            result.append((str(number), i, i))
        else:
            result.append((tok, i, i))
        i += 1
    return result


def _norm_tokens(text: str) -> list[str]:
    return [norm for norm, _, _ in _norm_stream(_tokens(text))]


def _norm_list_word(word_list: list[str]) -> list[tuple[str, int, int]]:
    """Normalisasi daftar kata per entri, bukan join-spasi.

    Tiap kata bisa berisi tanda baca atau beberapa token (mis. ``1.920``);
    index hasil tetap menunjuk kata asli di ``words.json``.
    """
    token: list[str] = []
    origin: list[int] = []
    for i, word in enumerate(word_list):
        for t in _tokens(word):
            token.append(t)
            origin.append(i)

    return [
        (norm, origin[start], origin[end_2])
        for norm, start, end_2 in _norm_stream(token)
    ]


def _find_order(stream: list[tuple[str, int, int]],
                 target: list[str]) -> tuple[int, int] | None:
    """Cari urutan target di stream; kembalikan rentang index token asli."""
    if not target:
        return None
    n = len(target)
    for i in range(len(stream) - n + 1):
        if all(stream[i + j][0] == target[j] for j in range(n)):
            return stream[i][1], stream[i + n - 1][2]
    return None


def _impor_align(production: Path):
    """Impor align_captions tanpa mewajibkan cwd di folder produksi.

    ``align_captions`` memanggil ``production_root()`` saat diimpor. Untuk
    unit test / scene Blender, folder produksi mungkin tidak aktif; patch
    sementara ini hanya menambal import, bukan membaca konfigurasi produksi.
    """
    module = sys.modules.get("align_captions")
    if module is not None:
        return module

    import prodpaths

    old_env = os.environ.get("MGP_PRODUCTION")
    old_fn = getattr(prodpaths, "production_root", None)
    kandidat = Path(production).resolve()
    os.environ["MGP_PRODUCTION"] = str(kandidat)
    prodpaths.production_root = lambda: kandidat
    try:
        import align_captions
        return align_captions
    finally:
        if old_fn is not None:
            prodpaths.production_root = old_fn
        if old_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = old_env


class Cues:
    """Cue berbasis kata untuk satu produksi.

    ``words`` boleh berupa path, objek ``{dur, sentences, words}``, atau list
    kata schema saat ini yang masing-masing punya ``sid``. ``script`` boleh
    path/dict ``script.json``; kalau tidak diberi, ``sentences`` di metadata
    ``words.json`` dipakai.
    """

    def __init__(self, words=None, script=None, *, words_path=None,
                 script_path=None, production=None):
        if words is None:
            words = words_path
        if words is None:
            raise ValueError(
                "Cues butuh words (list/objek/path) atau words_path=..."
            )

        if isinstance(words, (str, os.PathLike)):
            path = Path(words)
            self.production = (Path(production) if production
                             else path.resolve().parent.parent)
            align_data = _impor_align(self.production)
            words, meta = align_data.load_words(path)
        elif isinstance(words, dict):
            if not isinstance(words.get("words"), list):
                raise ValueError("objek words harus punya kunci 'words' (list)")
            meta = {k: v for k, v in words.items() if k != "words"}
            words = [dict(w) for w in words["words"]]
            self.production = Path(production).resolve() if production else Path.cwd()
        else:
            words = [dict(w) for w in words]
            meta = {}
            self.production = Path(production).resolve() if production else Path.cwd()

        if script is None:
            script = script_path
        if isinstance(script, (str, os.PathLike)):
            script = json.loads(Path(script).read_text(encoding="utf-8"))

        if script is None and meta.get("sentences"):
            script = {
                "sentences": [
                    {"sid": s["sid"], "text": s["text"]}
                    for s in meta["sentences"]
                ],
            }

        self.words: list[dict] = words
        self.meta: dict = dict(meta)
        self.script: dict | None = script
        self._prepare()

    # ------------------------------------------------------------
    # Penyiapan
    # ------------------------------------------------------------
    def _prepare(self) -> None:
        if any("sid" not in w for w in self.words):
            raise ValueError(
                "words.json wajib punya 'sid' di setiap kata; "
                "jalankan ulang tahap 2 untuk membuat schema saat ini."
            )

        self._kata_per_sid: dict[str, list[dict]] = {}
        for w in self.words:
            self._kata_per_sid.setdefault(str(w["sid"]), []).append(w)

        if self.script is None and self._kata_per_sid:
            self.script = {
                "sentences": [
                    {
                        "sid": sid,
                        "text": " ".join(str(w["word"]) for w in daftar),
                    }
                    for sid, daftar in self._kata_per_sid.items()
                ],
            }

        meta_sent = {
            str(s["sid"]): s
            for s in (self.meta.get("sentences") or [])
        }
        self.sentences: dict[str, dict] = {}
        for sid, daftar in self._kata_per_sid.items():
            info = meta_sent.get(sid, {})
            self.sentences[sid] = {
                "text": info.get("text")
                        or " ".join(str(w["word"]) for w in daftar),
                "start": float(info.get("start", daftar[0]["start"])),
                "end": float(info.get("end", daftar[-1]["end"])),
            }

        # SID yang ada di script tapi tidak punya kata (mis. kalimat kosong)
        # tetap dikenali supaya pesan errornya jelas.
        for s in (self.script or {}).get("sentences", []):
            sid = str(s.get("sid", ""))
            if sid and sid not in self.sentences and "start" in s:
                self.sentences[sid] = {
                    "text": s.get("text", ""),
                    "start": float(s["start"]),
                    "end": float(s.get("end", s["start"])),
                }

        self._stream = _norm_list_word(
            [str(w.get("word", "")) for w in self.words]
        )

    # ------------------------------------------------------------
    # API publik
    # ------------------------------------------------------------
    def T(self, sid: str, word: str, end: bool = False):
        """Waktu kata ``kata`` di kalimat ``sid`` (mulai/akhir)."""
        sid = str(sid).strip().upper()
        daftar = self._kata_per_sid.get(sid)
        if daftar:
            stream = _norm_list_word([str(w["word"]) for w in daftar])
            rentang = _find_order(stream, _norm_tokens(word))
            if rentang:
                start, akhir = rentang
                return float(daftar[akhir]["end"] if end
                             else daftar[start]["start"])
        return self._gagal(sid, word)

    def sentence(self, sid: str, end: bool = False):
        """Waktu mulai/selesai kalimat ``sid``."""
        sid = str(sid).strip().upper()
        info = self.sentences.get(sid)
        if info is None:
            return self._gagal_sid(sid)
        return float(info["end"] if end else info["start"])

    def phrase(self, text: str, end: bool = False):
        """Waktu frasa, boleh melintasi batas SID."""
        target = _norm_tokens(text)
        if not target:
            raise ValueError("frasa cue tidak boleh kosong")

        rentang = _find_order(self._stream, target)
        if rentang:
            start, akhir = rentang
            return float(self.words[akhir]["end"] if end
                         else self.words[start]["start"])

        raise CueError(
            f"cue frasa tidak ditemukan: {text!r} "
            f"(word count {len(self.words)})"
        )

    @property
    def dur(self) -> float:
        """Durasi audio: ``words.dur`` atau akhir kata terakhir."""
        if "dur" in self.meta:
            return float(self.meta["dur"])
        if self.words:
            return float(self.words[-1]["end"])
        return 0.0

    # ------------------------------------------------------------
    # Error
    # ------------------------------------------------------------
    def _text_sentence(self, sid: str) -> str:
        info = self.sentences.get(sid)
        if info:
            return str(info["text"])
        for s in (self.script or {}).get("sentences", []):
            if str(s.get("sid", "")).strip().upper() == sid:
                return str(s.get("text", ""))
        return "(kalimat tidak diketahui)"

    def _gagal(self, sid: str, word: str):
        message = (
            f"cue tidak ditemukan: SID {sid}, kata {word!r}, "
            f"kalimat {self._text_sentence(sid)!r}"
        )
        raise CueError(message)

    def _gagal_sid(self, sid: str):
        message = f"cue tidak ditemukan: SID {sid} tidak ada di words.json/script.json"
        raise CueError(message)
