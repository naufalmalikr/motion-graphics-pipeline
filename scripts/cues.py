#!/usr/bin/env python3
"""cues.py — cue scene/overlay berbasis kata, bukan detik hardcoded.

Satu sumber waktu adalah ``04-audio/words.json`` (schema baru dengan ``sid``
per kata dan metadata ``sentences``). ``04-audio/script.json`` opsional: kalau
ada, teks/ID kalimat diambil dari sana; kalau tidak, metadata ``sentences`` di
``words.json`` dipakai. Konten produksi memanggil anchor kata atau kalimat;
kalau naskah berubah dan audio di-align ulang, cue ikut bergeser sendiri.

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
dan ``SystemExit``) dengan pesan SID + kata + kalimat. Mode legacy boleh
memakai ``allow_fallback=True``: hasilnya ``None`` plus peringatan di stderr,
bukan cue diam-diam yang salah. Jangan pakai fallback untuk produksi baru.

Schema lama ``[{word, start, end}, ...]`` tetap bisa dipakai: SID diturunkan
dari ``script.json`` lewat ``align_captions.selaraskan``. Tanpa script, schema
lama tidak punya batas kalimat dan ditolak dengan pesan jelas.

Tidak ada dependensi baru; modul ini hanya memakai stdlib dan
``align_captions.muat_words`` / ``align_captions.selaraskan``.
"""

from __future__ import annotations

import difflib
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
_KATA_ANGKA = {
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


def _tokens(teks: str) -> list[str]:
    """Casefold, buang aksen/tanda baca, pecah per spasi."""
    teks = unicodedata.normalize("NFKD", str(teks))
    teks = "".join(c for c in teks if not unicodedata.combining(c))
    teks = teks.casefold()
    # "1920×1080" dan tanda pisah panjang diperlakukan sebagai pemisah kata.
    teks = teks.replace("×", " ").replace("–", " ").replace("—", " ")
    teks = re.sub(r"[^\w\s]", " ", teks)
    return teks.split()


def _norm_stream(tokens: list[str]) -> list[tuple[str, int, int]]:
    """Normalisasi deret token; kembalikan ``(teks, idx_awal, idx_akhir)``.

    ``dua puluh`` menjadi satu entri ``20`` dengan idx_awal/akhir menunjuk
    dua token asli, supaya pencarian tetap bisa memetakan balik ke waktu kata.
    """
    hasil: list[tuple[str, int, int]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        angka = _KATA_ANGKA.get(tok)

        if angka is not None and i + 1 < len(tokens):
            lanjut = tokens[i + 1]
            if lanjut == "puluh" and 1 <= angka <= 9:
                hasil.append((str(angka * 10), i, i + 1))
                i += 2
                continue
            if lanjut == "belas" and 1 <= angka <= 9:
                hasil.append((str(angka + 10), i, i + 1))
                i += 2
                continue

        if angka is not None:
            hasil.append((str(angka), i, i))
        else:
            hasil.append((tok, i, i))
        i += 1
    return hasil


def _norm_tokens(teks: str) -> list[str]:
    return [norm for norm, _, _ in _norm_stream(_tokens(teks))]


def _norm_daftar_kata(kata_list: list[str]) -> list[tuple[str, int, int]]:
    """Normalisasi daftar kata per entri, bukan join-spasi.

    Tiap kata bisa berisi tanda baca atau beberapa token (mis. ``1.920``);
    index hasil tetap menunjuk kata asli di ``words.json``.
    """
    token: list[str] = []
    asal: list[int] = []
    for i, kata in enumerate(kata_list):
        for t in _tokens(kata):
            token.append(t)
            asal.append(i)

    return [
        (norm, asal[awal], asal[akhir])
        for norm, awal, akhir in _norm_stream(token)
    ]


def _cari_urutan(stream: list[tuple[str, int, int]],
                 target: list[str]) -> tuple[int, int] | None:
    """Cari urutan target di stream; kembalikan rentang index token asli."""
    if not target:
        return None
    n = len(target)
    for i in range(len(stream) - n + 1):
        if all(stream[i + j][0] == target[j] for j in range(n)):
            return stream[i][1], stream[i + n - 1][2]
    return None


def _impor_align(produksi: Path):
    """Impor align_captions tanpa mewajibkan cwd di folder produksi.

    ``align_captions`` memanggil ``production_root()`` saat diimpor. Untuk
    unit test / scene Blender, folder produksi mungkin tidak aktif; patch
    sementara ini hanya menambal import, bukan membaca konfigurasi produksi.
    """
    modul = sys.modules.get("align_captions")
    if modul is not None:
        return modul

    import prodpaths

    lama_env = os.environ.get("MGP_PRODUCTION")
    lama_fn = getattr(prodpaths, "production_root", None)
    kandidat = Path(produksi).resolve()
    os.environ["MGP_PRODUCTION"] = str(kandidat)
    prodpaths.production_root = lambda: kandidat
    try:
        import align_captions
        return align_captions
    finally:
        if lama_fn is not None:
            prodpaths.production_root = lama_fn
        if lama_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = lama_env


class Cues:
    """Cue berbasis kata untuk satu produksi.

    ``words`` boleh berupa path, objek ``{dur, sentences, words}``, atau list
    kata schema lama. ``script`` boleh path/dict ``script.json``; kalau tidak
    diberi, ``sentences`` di metadata ``words.json`` dipakai.
    """

    def __init__(self, words=None, script=None, *, words_path=None,
                 script_path=None, allow_fallback: bool = False,
                 produksi=None):
        self.allow_fallback = bool(allow_fallback)

        if words is None:
            words = words_path
        if words is None:
            raise ValueError(
                "Cues butuh words (list/objek/path) atau words_path=..."
            )

        if isinstance(words, (str, os.PathLike)):
            path = Path(words)
            self.produksi = (Path(produksi) if produksi
                             else path.resolve().parent.parent)
            align = _impor_align(self.produksi)
            words, meta = align.muat_words(path)
        elif isinstance(words, dict):
            if not isinstance(words.get("words"), list):
                raise ValueError("objek words harus punya kunci 'words' (list)")
            meta = {k: v for k, v in words.items() if k != "words"}
            words = [dict(w) for w in words["words"]]
            self.produksi = Path(produksi).resolve() if produksi else Path.cwd()
        else:
            words = [dict(w) for w in words]
            meta = {}
            self.produksi = Path(produksi).resolve() if produksi else Path.cwd()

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
        self._siapkan()

    # ------------------------------------------------------------
    # Penyiapan
    # ------------------------------------------------------------
    def _siapkan(self) -> None:
        if any("sid" not in w for w in self.words):
            self._turunan_sid()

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

        self._stream = _norm_daftar_kata(
            [str(w.get("word", "")) for w in self.words]
        )

    def _turunan_sid(self) -> None:
        kalimat = (self.script or {}).get("sentences") or []
        if not kalimat:
            raise ValueError(
                "words.json schema lama tanpa 'sid' butuh script.json "
                "(atau script=...) untuk menurunkan SID kalimat."
            )

        sids: list[str] = []
        for s in kalimat:
            sids.extend([str(s["sid"])] * len(str(s["text"]).split()))

        teks = " ".join(str(s["text"]) for s in kalimat)
        align = _impor_align(self.produksi)

        if len(sids) == len(self.words):
            for w, sid in zip(self.words, sids):
                w["sid"] = sid
            return

        # Jumlah token bisa beda karena Whisper menggabung/memecah kata.
        self.words = align.selaraskan(teks, self.words, sids=sids)

    # ------------------------------------------------------------
    # API publik
    # ------------------------------------------------------------
    def T(self, sid: str, kata: str, end: bool = False):
        """Waktu kata ``kata`` di kalimat ``sid`` (mulai/akhir)."""
        sid = str(sid).strip().upper()
        daftar = self._kata_per_sid.get(sid)
        if daftar:
            stream = _norm_daftar_kata([str(w["word"]) for w in daftar])
            rentang = _cari_urutan(stream, _norm_tokens(kata))
            if rentang:
                awal, akhir = rentang
                return float(daftar[akhir]["end"] if end
                             else daftar[awal]["start"])
        return self._gagal(sid, kata)

    def sentence(self, sid: str, end: bool = False):
        """Waktu mulai/selesai kalimat ``sid``."""
        sid = str(sid).strip().upper()
        info = self.sentences.get(sid)
        if info is None:
            return self._gagal_sid(sid)
        return float(info["end"] if end else info["start"])

    def phrase(self, teks: str, end: bool = False):
        """Waktu frasa, boleh melintasi batas SID."""
        target = _norm_tokens(teks)
        if not target:
            raise ValueError("frasa cue tidak boleh kosong")

        rentang = _cari_urutan(self._stream, target)
        if rentang:
            awal, akhir = rentang
            return float(self.words[akhir]["end"] if end
                         else self.words[awal]["start"])

        if not self.allow_fallback:
            raise CueError(
                f"cue frasa tidak ditemukan: {teks!r} "
                f"(word count {len(self.words)})"
            )

        terdekat = self._kalimat_terdekat(teks)
        if terdekat is None:
            print(
                f"⚠️  cue fallback: frasa {teks!r} tidak ditemukan dan "
                "tidak ada kalimat untuk fallback → None",
                file=sys.stderr,
            )
            return None

        _, sid, info = terdekat
        print(
            f"⚠️  cue fallback: frasa {teks!r} tidak ditemukan; "
            f"pakai kalimat terdekat {sid} {info['start']:.2f}s",
            file=sys.stderr,
        )
        return float(info["end"] if end else info["start"])

    @property
    def dur(self) -> float:
        """Durasi audio: ``words.dur`` atau akhir kata terakhir."""
        if "dur" in self.meta:
            return float(self.meta["dur"])
        if self.words:
            return float(self.words[-1]["end"])
        return 0.0

    # ------------------------------------------------------------
    # Error & fallback
    # ------------------------------------------------------------
    def _teks_kalimat(self, sid: str) -> str:
        info = self.sentences.get(sid)
        if info:
            return str(info["text"])
        for s in (self.script or {}).get("sentences", []):
            if str(s.get("sid", "")).strip().upper() == sid:
                return str(s.get("text", ""))
        return "(kalimat tidak diketahui)"

    def _gagal(self, sid: str, kata: str):
        pesan = (
            f"cue tidak ditemukan: SID {sid}, kata {kata!r}, "
            f"kalimat {self._teks_kalimat(sid)!r}"
        )
        if self.allow_fallback:
            print(f"⚠️  {pesan} → fallback None", file=sys.stderr)
            return None
        raise CueError(pesan)

    def _gagal_sid(self, sid: str):
        pesan = f"cue tidak ditemukan: SID {sid} tidak ada di words.json/script.json"
        if self.allow_fallback:
            print(f"⚠️  {pesan} → fallback None", file=sys.stderr)
            return None
        raise CueError(pesan)

    def _kalimat_terdekat(self, teks: str):
        if not self.sentences:
            return None
        target = " ".join(_norm_tokens(teks))
        terbaik = None
        for sid, info in self.sentences.items():
            sumber = " ".join(_norm_tokens(info["text"]))
            skor = difflib.SequenceMatcher(None, target, sumber).ratio()
            if terbaik is None or skor > terbaik[0]:
                terbaik = (skor, sid, info)
        return terbaik
