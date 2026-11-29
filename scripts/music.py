#!/usr/bin/env python3
"""music.py — music bed + SFX for one production (P2-3).

One data file, one mixer. No assets are bundled in the repo: audio files live
in `production/<slug>/05-overlay/assets/{music,sfx}/` and **must be
licensed** (note it in `report.md`). This script never downloads assets.

Data: `production/<slug>/05-overlay/music.json`

    {
      "music": {"file": "assets/music/bed.mp3", "gain_db": -18,
                "ducking_db": -8, "fade_in": 0.5, "fade_out": 1.0,
                "loop": true},
      "sfx": [
        {"file": "assets/sfx/klik.wav", "at": 0.4, "gain_db": -6},
        {"file": "assets/sfx/nging.wav", "anchor": "S01 printer",
         "offset": 0.0, "gain_db": -8}
      ]
    }

- `file` is relative to `05-overlay/`, without `..` (portability + must not
  leave the production folder). The file must exist; otherwise it fails hard
  with a clear message. `allow_missing=True` is only for schema tests (not
  used in production).
- `music` is optional. `gain_db` defaults to **-18 dB** and must not be louder
  than that — the narration stays dominant (see AGENTS.md section 5).
- `ducking_db` ≤ 0: how many dB the music drops while the narration speaks
  (default -8).
- `sfx` is optional. Each cue has **exactly one** of:
    * `at`   — absolute seconds from the start of the film,
    * `anchor` — `"SID"` (sentence start, e.g. `"S01"`) or `"SID word"`
      (e.g. `"S01 printer"`), resolved via `scripts/cues.py`; a missing anchor
      **fails hard** (CueError).
  `offset` (seconds) is added to the anchor result, `gain_db` defaults to -6.

Ducking uses **deterministic volume automation**, not `sidechaincompress`.
The reason: sidechain ducking depth depends on the sidechain level, so
"-8 dB" is only an estimate and can pump; the `volume` expression built from
the sentence intervals in `words.json` gives exactly `ducking_db` of
reduction, with no extra filter dependency, and can be tested without ffmpeg.

Pure API (no ffmpeg):

    data = load(path)                      # None if the file does not exist yet
    norm = validate(data, root)            # defaults + absolute paths
    sfx  = resolve_sfx(norm, cues)         # at / anchor → start seconds
    iv   = speech_intervals(cues, duration)  # when the narration speaks
    mix  = filter_graph(norm["music"], sfx, duration,
                        duck_intervals=iv)  # input/ffmpeg graph/map

CLI (used by `06_finalize.sh` and `overlay_engine.py`):

    python scripts/music.py mode --production production/<slug>
    python scripts/music.py present --production production/<slug>
    python scripts/music.py validate --production production/<slug> [--allow-missing]
    python scripts/music.py graph --production production/<slug> \
        --duration 60.13 --graph-out /tmp/mix.filter --shell [--nomusic]

`mode` prints `tidak` (no music.json), `music` (there is a music bed), or
`sfx` (SFX only). `music_present()` means there is a music bed — one
definition used by finalize, overlay, and tests, so `-nomusic` is never
created when it would be identical to the main version.
"""

from __future__ import annotations

import argparse
import json
import math
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MUSIC_REL = Path("05-overlay") / "music.json"

# Deliberate default: music well below the narration.
MUSIC_GAIN_DB = -18.0
MUSIC_GAIN_MAX = -18.0
DUCKING_DB = -8.0
FADE_IN = 0.5
FADE_OUT = 1.0
SFX_GAIN_DB = -6.0
GAIN_MIN = -60.0

# Filter graph length limit so a typo does not leave ffmpeg hanging.
_MAX_SFX = 24


class MusikError(ValueError, SystemExit):
    """music.json is invalid / an asset is missing.

    Inherits ``ValueError`` (unit tests) as well as ``SystemExit`` (pipeline
    script pattern: stop with a clear message, not a traceback).
    """

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else "music.json invalid"


# ------------------------------------------------------------
# Location + load
# ------------------------------------------------------------
def music_path(root) -> Path:
    """`production/<slug>/05-overlay/music.json`."""
    return Path(root).resolve() / MUSIC_REL


def load(path) -> dict | None:
    """Read music.json. None if the file does not exist yet; clear error if broken."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise MusikError(
            f"{path}: JSON tidak valid ({e.msg}, baris {e.lineno})."
        ) from None
    if not isinstance(data, dict):
        raise MusikError(
            f"{path}: isi harus objek JSON dengan kunci 'music' dan/atau "
            f"'sfx', bukan {type(data).__name__}."
        )
    return data


def music_present(root) -> bool:
    """True kalau ada music bed yang benar-benar dikonfigurasi.

    Hanya `sfx` tanpa `music` bukan "ada musik": versi utama sudah tanpa
    musik, jadi `-nomusic` tidak perlu dibuat. Definisi ini satu-satunya yang
    dipakai `06_finalize.sh`, overlay, dan test.
    """
    data = load(music_path(root))
    if data is None:
        return False
    return isinstance(data.get("music"), dict) and bool(
        str(data["music"].get("file", "")).strip()
    )


def mode(root) -> str:
    """`tidak` | `musik` | `sfx` — divalidasi dulu supaya salah ketik ketahuan."""
    data = load(music_path(root))
    if data is None:
        return "tidak"
    norm = validate(data, root)
    if norm["music"] is not None:
        return "music"
    if norm["sfx"]:
        return "sfx"
    return "tidak"


# ------------------------------------------------------------
# Validasi
# ------------------------------------------------------------
def _number(value, name: str, *,
           minimum: float | None = None,
           maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MusikError(f"{name} harus angka, bukan {value!r}.")
    value = float(value)
    if not math.isfinite(value):
        raise MusikError(f"{name} harus angka berhingga, bukan {value!r}.")
    if minimum is not None and value < minimum:
        raise MusikError(f"{name}={value:g} di bawah batas {minimum:g}.")
    if maximum is not None and value > maximum:
        raise MusikError(f"{name}={value:g} di atas batas {maximum:g}.")
    return value


def _key_tak_dikenal(entri: dict, dikenal: set[str], name: str) -> None:
    """Tolak typo, kecuali kunci catatan yang diawali `_`."""
    for key in entri:
        if key in dikenal or key.startswith("_"):
            continue
        raise MusikError(
            f"{name}: kunci {key!r} tidak dikenal. "
            f"Pilihan: {', '.join(sorted(dikenal))}."
        )


def _rel_file(value, name: str) -> tuple[str, Path]:
    """Path relatif ke 05-overlay; tolak absolut dan `..`."""
    if not isinstance(value, str) or not value.strip():
        raise MusikError(f"{name}.file harus string path, bukan {value!r}.")
    rel = value.strip().replace("\\", "/")
    p = Path(rel)
    if p.is_absolute():
        raise MusikError(
            f"{name}.file harus relatif ke 05-overlay/, bukan absolut: {rel!r}."
        )
    if ".." in p.parts:
        raise MusikError(
            f"{name}.file tidak boleh keluar 05-overlay/ (ada '..'): {rel!r}."
        )
    if p.suffix.lower() not in (".mp3", ".wav", ".m4a", ".flac", ".ogg",
                                ".aac", ".opus"):
        raise MusikError(
            f"{name}.file={rel!r}: ekstensi audio tidak dikenal "
            "(mp3/wav/m4a/flac/ogg/aac/opus)."
        )
    return rel, p


def _cek_ada(path: Path, name: str, allow_missing: bool) -> None:
    if path.is_file():
        return
    if allow_missing:
        print(f"⚠️  {name}.file belum ada: {path} (allow_missing)", file=sys.stderr)
        return
    raise MusikError(
        f"{name}.file tidak ditemukan: {path}. "
        "Letakkan aset berlisensi di 05-overlay/assets/, atau hapus cue itu."
    )


def validate(data: dict, root, *, allow_missing: bool = False) -> dict:
    """Validasi + isi default. Return data ternormalisasi (path absolut).

    Gagal keras (MusikError) untuk kunci tak dikenal, nilai di luar batas,
    file hilang, atau cue tanpa `at`/`anchor`.
    """
    if not isinstance(data, dict):
        raise MusikError(
            f"music.json harus objek JSON, bukan {type(data).__name__}."
        )
    root = Path(root).resolve()
    overlay = root / "05-overlay"
    _key_tak_dikenal(data, {"music", "sfx"}, "music.json")

    result: dict = {
        "path": str(music_path(root)),
        "overlay": str(overlay),
        "music": None,
        "sfx": [],
        "catatan": str(data.get("_catatan", "")).strip(),
    }

    music_data = data.get("music")
    if music_data is not None:
        if not isinstance(music_data, dict):
            raise MusikError(
                f"'music' harus objek, bukan {type(music_data).__name__}."
            )
        _key_tak_dikenal(
            music_data,
            {"file", "gain_db", "ducking_db", "fade_in", "fade_out", "loop"},
            "music",
        )
        rel, p = _rel_file(music_data.get("file"), "music")
        _cek_ada(overlay / p, "music", allow_missing)

        gain = _number(music_data.get("gain_db", MUSIC_GAIN_DB), "music.gain_db",
                      minimum=GAIN_MIN, maximum=0.0)
        if gain > MUSIC_GAIN_MAX:
            raise MusikError(
                f"music.gain_db={gain:g} dB terlalu keras; batas {MUSIC_GAIN_MAX:g} dB "
                "supaya narasi tetap dominan."
            )
        duck = _number(music_data.get("ducking_db", DUCKING_DB), "music.ducking_db",
                      minimum=GAIN_MIN, maximum=0.0)
        fade_in = _number(music_data.get("fade_in", FADE_IN), "music.fade_in",
                         minimum=0.0, maximum=30.0)
        fade_out = _number(music_data.get("fade_out", FADE_OUT), "music.fade_out",
                          minimum=0.0, maximum=30.0)
        loop = music_data.get("loop", True)
        if not isinstance(loop, bool):
            raise MusikError(f"music.loop harus true/false, bukan {loop!r}.")

        result["music"] = {
            "file": rel,
            "path": str(overlay / p),
            "gain_db": gain,
            "ducking_db": duck,
            "fade_in": fade_in,
            "fade_out": fade_out,
            "loop": loop,
        }

    sfx = data.get("sfx", [])
    if sfx is None:
        sfx = []
    if not isinstance(sfx, list):
        raise MusikError(f"'sfx' harus daftar (list), bukan {type(sfx).__name__}.")
    if len(sfx) > _MAX_SFX:
        raise MusikError(f"terlalu banyak SFX ({len(sfx)}); maks {_MAX_SFX}.")

    for i, entri in enumerate(sfx):
        name = f"sfx[{i}]"
        if not isinstance(entri, dict):
            raise MusikError(f"{name} harus objek, bukan {type(entri).__name__}.")
        _key_tak_dikenal(
            entri, {"file", "at", "anchor", "offset", "gain_db"}, name
        )
        rel, p = _rel_file(entri.get("file"), name)
        _cek_ada(overlay / p, name, allow_missing)

        punya_at = "at" in entri
        punya_anchor = "anchor" in entri
        if punya_at == punya_anchor:
            raise MusikError(
                f"{name} harus punya tepat satu dari 'at' (detik) atau "
                f"'anchor' (\"SID\" atau \"SID kata\"); dapat "
                f"{'keduanya' if punya_at else 'tidak ada'}."
            )

        at = None
        anchor = None
        if punya_at:
            at = _number(entri["at"], f"{name}.at", minimum=0.0)
        else:
            text = entri["anchor"]
            if not isinstance(text, str) or not text.strip():
                raise MusikError(
                    f"{name}.anchor harus string \"SID\" atau \"SID kata\", "
                    f"bukan {text!r}."
                )
            part = text.strip().split(None, 1)
            if not part or not part[0].lower().startswith("s"):
                raise MusikError(
                    f"{name}.anchor={text!r} harus berbentuk \"SID\" atau "
                    "\"SID kata\", contoh \"S01\" atau \"S01 printer\"."
                )
            sid = part[0].upper()
            word = part[1].strip() if len(part) == 2 else None
            if not sid[1:].isdigit():
                raise MusikError(
                    f"{name}.anchor={text!r}: SID harus S + angka, contoh S01."
                )
            if word is not None and not word:
                raise MusikError(
                    f"{name}.anchor={text!r}: kata setelah SID kosong."
                )
            anchor = (sid, word)

        offset = _number(entri.get("offset", 0.0), f"{name}.offset",
                        minimum=-10.0, maximum=10.0)
        gain = _number(entri.get("gain_db", SFX_GAIN_DB), f"{name}.gain_db",
                      minimum=GAIN_MIN, maximum=0.0)

        result["sfx"].append({
            "file": rel,
            "path": str(overlay / p),
            "at": at,
            "anchor": anchor,
            "offset": offset,
            "gain_db": gain,
        })

    if result["music"] is None and not result["sfx"]:
        raise MusikError(
            "music.json tidak berisi apa pun. Isi 'music', 'sfx', atau hapus "
            "file itu kalau film memang tanpa musik."
        )

    return result


# ------------------------------------------------------------
# Resolusi waktu SFX + interval bicara
# ------------------------------------------------------------
def resolve_sfx(data: dict, cues=None, duration: float | None = None) -> list[dict]:
    """Ubah `at`/`anchor` jadi `start` (detik).

    `anchor` butuh `Cues` (scripts/cues.py); tanpa itu gagal keras. CueError
    dari cues.py dibiarkan naik apa adanya (pesannya sudah menyebut SID +
    kata + kalimat). Hasil urut sesuai file, bukan diurutkan ulang.
    """
    result = []
    for i, entri in enumerate(data.get("sfx") or []):
        if entri.get("at") is not None:
            start = float(entri["at"]) + float(entri.get("offset", 0.0))
        else:
            anchor = entri.get("anchor")
            if not anchor:
                raise MusikError(f"sfx[{i}] tidak punya 'at' atau 'anchor'.")
            if cues is None:
                raise MusikError(
                    f"sfx[{i}] memakai anchor {anchor!r}, tetapi cue "
                    "(04-audio/words.json) tidak tersedia."
                )
            sid, word = anchor
            time = cues.T(sid, word) if word else cues.sentence(sid)
            start = float(time) + float(entri.get("offset", 0.0))
        if start < 0:
            raise MusikError(
                f"sfx[{i}] ({entri['file']}) mulai negatif ({start:.3f}s). "
                "Perkecil offset atau pakai 'at' >= 0."
            )
        if duration is not None and start > duration:
            print(
                f"⚠️  sfx[{i}] mulai {start:.2f}s, di luar film ({duration:.2f}s); "
                "tidak akan terdengar.",
                file=sys.stderr,
            )
        result.append(dict(entri, start=start, index=i))
    return result


def speech_intervals(cues, duration: float | None = None, *,
                    padding: float = 0.05,
                    join: float = 0.20) -> list[tuple[float, float]]:
    """Rentang waktu narasi bicara, dari `Cues.sentences`.

    Jeda antar kalimat yang lebih pendek dari `gabung` dilebur supaya musik
    tidak "naik-turun" di sela napas.
    """
    if cues is None:
        return []
    rentang = sorted(
        (float(info["start"]), float(info["end"]))
        for info in getattr(cues, "sentences", {}).values()
    )
    result: list[tuple[float, float]] = []
    for a, b in rentang:
        a = max(0.0, a - padding)
        b = max(a, b + padding)
        if result and a <= result[-1][1] + join:
            result[-1] = (result[-1][0], max(result[-1][1], b))
        else:
            result.append((a, b))
    if duration is not None:
        result = [(a, min(b, duration)) for a, b in result if a < duration]
    return result


# ------------------------------------------------------------
# Filter graph ffmpeg
# ------------------------------------------------------------
_AUDIO_FMT = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
_RAMP_DUCK = 0.15


def _expr_ducking(gain_db: float, ducking_db: float,
                  intervals: list[tuple[float, float]]) -> str:
    """Ekspresi `volume` per frame: gain dasar + ducking saat bicara.

    Tiap interval diberi ramp `_RAMP_DUCK` detik di kedua sisi. Nilainya
    deterministik (tidak bergantung level sinyal), jadi hasilnya tepat
    `ducking_db` dan tidak memompa seperti sidechaincompress.
    """
    if not intervals or ducking_db == 0:
        return f"pow(10,{gain_db:.4f}/20)"
    part = []
    for a, b in intervals:
        r = min(_RAMP_DUCK, max(0.01, (b - a) / 2))
        up = f"min(1,max(0,(t-({a - r:.3f}))/{r:.3f}))"
        down = f"min(1,max(0,({b + r:.3f}-t)/{r:.3f}))"
        part.append(f"({up}*{down})")
    env = part[0]
    for cut in part[1:]:
        env = f"max({env},{cut})"
    return f"pow(10,({gain_db:.4f}+({ducking_db:.4f})*{env})/20)"


def filter_graph(music_data: dict | None, sfx: list[dict], duration: float, *,
                 narration_index: int = 0, first_input_index: int = 1,
                 duck_intervals: list[tuple[float, float]] | None = None,
                 post_filter: str | None = None) -> dict | None:
    """Bangun input + filter_complex + label untuk campuran audio.

    Return None kalau tidak ada musik dan tidak ada SFX: pemanggil harus
    memakai narasi apa adanya, bukan graph kosong.

    - musik : `-stream_loop -1` (kalau `loop`) + `atrim` ke durasi + fade
      in/out + `volume` (ducking dari `duck_intervals`);
    - SFX   : `adelay` sesuai `start`;
    - akhir : `amix=duration=first:normalize=0` (narasi tetap jadi acuan);
    - `post_filter` (mis. loudnorm+limiter) ditempel setelah `[mix]`, dan
      label hasilnya `out`.
    """
    if not music_data and not sfx:
        return None

    duration = float(duration)
    inputs: list[list[str]] = []
    rantai: list[str] = []
    label_mix: list[str] = []

    rantai.append(f"[{narration_index}:a]{_AUDIO_FMT}[narasi]")
    label_mix.append("[narasi]")

    index = first_input_index
    if music_data:
        path = music_data["path"]
        if music_data.get("loop", True):
            inputs.append(["-stream_loop", "-1", "-i", path])
        else:
            inputs.append(["-i", path])

        rantai_music = (
            f"[{index}:a]{_AUDIO_FMT},"
            f"atrim=duration={duration:.3f},asetpts=PTS-STARTPTS"
        )
        if music_data.get("fade_in", 0) > 0:
            rantai_music += f",afade=t=in:st=0:d={music_data['fade_in']:.3f}"
        if music_data.get("fade_out", 0) > 0:
            start_out = max(0.0, duration - float(music_data["fade_out"]))
            rantai_music += (
                f",afade=t=out:st={start_out:.3f}:d={music_data['fade_out']:.3f}"
            )
        expr = _expr_ducking(
            float(music_data["gain_db"]), float(music_data["ducking_db"]),
            duck_intervals or [],
        )
        rantai_music += f",volume=eval=frame:volume='{expr}'"
        rantai.append(rantai_music + "[musik]")
        label_mix.append("[musik]")
        index += 1

    for i, entri in enumerate(sfx or []):
        inputs.append(["-i", entri["path"]])
        delay = int(round(float(entri["start"]) * 1000))
        rantai.append(
            f"[{index}:a]{_AUDIO_FMT},adelay={delay}|{delay},"
            f"volume={float(entri['gain_db']):.2f}dB[sfx{i}]"
        )
        label_mix.append(f"[sfx{i}]")
        index += 1

    rantai.append(
        "".join(label_mix)
        + f"amix=inputs={len(label_mix)}:duration=first:normalize=0[mix]"
    )
    label = "mix"
    if post_filter:
        rantai.append(f"[mix]{post_filter}[out]")
        label = "out"

    return {
        "inputs": inputs,
        "filter_complex": ";".join(rantai),
        "label": label,
        "narasi_index": narration_index,
        "n_input": index,
    }


# ------------------------------------------------------------
# CLI
# ------------------------------------------------------------
def _cues_for(root: Path):
    """Muat Cues produksi (lazy: modul cues butuh words.json)."""
    import cues as cue_mod

    words = root / "04-audio" / "words.json"
    if not words.is_file():
        raise MusikError(
            f"{words} tidak ada. Anchor SFX butuh cue kata (tahap 2)."
        )
    script = root / "04-audio" / "script.json"
    return cue_mod.Cues(
        words_path=words,
        script_path=script if script.is_file() else None,
    )


def _cmd_graph(args) -> int:
    root = Path(args.production).resolve()
    norm = validate(load(music_path(root)) or {}, root,
                    allow_missing=args.allow_missing)
    music_data = None if args.nomusic else norm["music"]

    cues = None
    try:
        if any(entri.get("anchor") for entri in norm["sfx"]) or music_data:
            cues = _cues_for(root)
    except MusikError:
        # Anchor wajib cue; ducking boleh jatuh ke "selalu duck" daripada
        # menghentikan finalisasi hanya karena words.json belum ada.
        if any(entri.get("anchor") for entri in norm["sfx"]):
            raise
        print("⚠️  words.json tidak ada: musik di-duck sepanjang film.",
              file=sys.stderr)

    sfx = resolve_sfx(norm, cues, duration=args.duration)

    intervals = None
    if music_data and args.duck:
        intervals = speech_intervals(cues, args.duration) or [(0.0, args.duration)]

    graph = filter_graph(
        music_data, sfx, args.duration,
        narration_index=0, first_input_index=1,
        duck_intervals=intervals,
        post_filter=args.post_filter or None,
    )
    if graph is None:
        print("MIX_ADA=0")
        return 0

    if not args.graph_out:
        raise MusikError("graph butuh --graph-out FILE.")
    Path(args.graph_out).write_text(graph["filter_complex"] + "\n",
                                    encoding="utf-8")

    argument = " ".join(shlex.quote(a) for inp in graph["inputs"] for a in inp)
    print("MIX_ADA=1")
    print(f"MIX_INPUTS=( {argument} )")
    print(f"MIX_LABEL={shlex.quote(graph['label'])}")
    print(f"MIX_INPUT_COUNT={graph['n_input']}")
    print(f"MIX_MUSIK={1 if music_data else 0}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Validasi music.json dan bangun filter campuran audio.",
    )
    parser.add_argument("--production", metavar="DIR",
                        help="Folder produksi (default: folder aktif)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_mode = sub.add_parser("mode", help="cetak tidak|musik|sfx")
    p_mode.add_argument("--production", metavar="DIR", default=argparse.SUPPRESS)

    p_ada = sub.add_parser("present", help="cetak 1 kalau ada music bed, 0 kalau tidak")
    p_ada.add_argument("--production", metavar="DIR", default=argparse.SUPPRESS)

    p_val = sub.add_parser("validate", help="validasi + ringkas isi music.json")
    p_val.add_argument("--production", metavar="DIR", default=argparse.SUPPRESS)
    p_val.add_argument("--allow-missing", action="store_true",
                       help="jangan gagal kalau file audio belum ada (uji)")

    p_graph = sub.add_parser("graph", help="bangun filter_complex campuran")
    p_graph.add_argument("--production", metavar="DIR", default=argparse.SUPPRESS)
    p_graph.add_argument("--duration", type=float, required=True,
                         help="durasi film (detik), untuk atrim/fade/ducking")
    p_graph.add_argument("--graph-out", metavar="FILE",
                         help="tulis filter_complex ke file ini")
    p_graph.add_argument("--nomusic", action="store_true",
                         help="buang music bed, sisakan narasi + SFX")
    p_graph.add_argument("--no-duck", dest="duck", action="store_false",
                         help="matikan ducking (debug saja)")
    p_graph.add_argument("--allow-missing", action="store_true",
                         help="jangan gagal kalau file audio belum ada (uji)")
    p_graph.add_argument("--post-filter", metavar="CHAIN", default=None,
                         help="rantai ffmpeg yang ditempel setelah [mix]")

    args = parser.parse_args(argv)

    if not getattr(args, "production", None):
        from prodpaths import production_root
        args.production = str(production_root())

    root = Path(args.production).resolve()
    try:
        if args.cmd == "mode":
            print(mode(root))
        elif args.cmd == "present":
            print(1 if music_present(root) else 0)
        elif args.cmd == "validate":
            data = load(music_path(root))
            if data is None:
                print(f"i️  {music_path(root)} belum ada (tanpa musik).")
                return 0
            norm = validate(data, root, allow_missing=args.allow_missing)
            music = norm["music"]
            label = "music" if music else ("sfx" if norm["sfx"] else "tidak")
            print(f"OK: music.json valid ({label})")
            if music:
                print(f"  music: {music['file']} gain {music['gain_db']:g} dB, "
                      f"ducking {music['ducking_db']:g} dB, "
                      f"loop={str(music['loop']).lower()}")
            for entri in norm["sfx"]:
                if entri["at"] is not None:
                    cue = f"at {entri['at']}s"
                elif entri["anchor"][1]:
                    cue = f"anchor {entri['anchor'][0]} {entri['anchor'][1]!r}"
                else:
                    cue = f"anchor {entri['anchor'][0]}"
                print(f"  sfx: {entri['file']} {cue} "
                      f"gain {entri['gain_db']:g} dB")
        elif args.cmd == "graph":
            return _cmd_graph(args)
        else:  # pragma: no cover - argparse sudah menolak
            raise MusikError(f"perintah tidak dikenal: {args.cmd}")
    except MusikError as e:
        sys.exit(f"ERROR: {e}")
    return 0


if __name__ == "__main__":
    main()
