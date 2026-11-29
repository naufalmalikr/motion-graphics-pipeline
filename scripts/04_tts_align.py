#!/usr/bin/env python3
"""
04_tts_align.py — generate narasi TTS + timestamp per kata.

Pakai:
    cd production/<judul>
    python ../../scripts/04_tts_align.py                       # edge-tts
    python ../../scripts/04_tts_align.py --engine openrouter   # OpenRouter
    python ../../scripts/04_tts_align.py --engine google       # Google Cloud
    python ../../scripts/04_tts_align.py --engine piper        # Piper offline

Format naskah (01-research/narration.txt):
    S01|Coba dekatkan mata ke layar.
    S02|Titiknya cuma merah, hijau, biru.

    Satu baris = satu kalimat, prefix S01|, S02|, ... opsional. Tanpa
    prefix, teks dipecah per kalimat (. ? !) dan ID dibuat otomatis.
    Baris komentar yang diawali # diabaikan. Paragraf tanpa ID juga
    didukung (dipecah per kalimat).

    ID dan teks kalimat ditulis ke 04-audio/script.json:
        {"sentences": [{"sid": "S01", "text": "..."}], "text": "..."}
    ``text`` adalah gabungan tanpa ID yang dipakai untuk TTS (sudah
    melewati spelling.json). Pakai --no-script-json untuk melewatinya.
    Pakai --script-only untuk hanya menulis script.json dari naskah (mis.
    produksi yang words.json-nya sudah disetujui); narasi dan words.json
    tidak disentuh.

Output:
    04-audio/narration.wav
    04-audio/narration-clean.wav    (jeda dipangkas)
    04-audio/script.json        (kalimat + SID)
    04-audio/words.json         schema:
        {
          "dur": 59.999, "offset": 0.0, "tail": 0.4,
          "sentences": [{"sid": "S01", "text": "...", "start": 0.0, "end": 3.2}],
          "words": [{"sid": "S01", "word": "Coba", "start": 0.0, "end": 0.48}]
        }

Environment:
    TARGET_DUR   target durasi narasi dalam detik (default 60)
    AUDIO_PREP   default aktif (1): pangkas jeda ke 0.12/0.30 dtk, atempo
                 maks 1.10x kalau > TARGET_DUR, lalu loudnorm satu pass ke
                 -16 LUFS. Set AUDIO_PREP=0/false/no/off untuk mematikan
                 prep: pangkas jeda 0.15/0.4 tanpa atempo/loudnorm.
                 Kalau setelah prep masih >65 dtk, script berhenti dan
                 meminta manusia memangkas naskah — tempo tidak dipaksa.
    OFFSET       metadata offset di words.json (default 0.0)
    TAIL         metadata tail di words.json (default 0.4)

    AUDIO_PREP/TARGET_DUR/OFFSET/TAIL dibaca dari job.env lewat
    `scripts/jobcfg.py`; environment menang atas file. `run.py` meneruskan
    nilai job.env yang sudah digabung ke environment script tahap, jadi
    menjalankan script langsung dan lewat `run.py` memakai angka yang sama.
    Default di atas hanya kalau job.env tidak ada.

    Catatan loudness: prep ini satu pass. Finalisasi tahap 8 tetap dua
    pass (lihat scripts/06_finalize.sh); jangan menganggap satu pass di
    sini sudah setara QA final.

OpenRouter:
    API key dibaca dari OPENROUTER_API_KEY, atau file tts/openrouter/api-key.
    Model default: heygen/heygen-voice-1-turbo
    Voice: nadine, tabitha, bram, gareth, noelle, meredith, sabrina,
           lucian, weston, vincent

Butuh:
    pip install faster-whisper
    pip install edge-tts            (kalau --engine edge)
    pip install google-cloud-texttospeech  (kalau --engine google)
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import REPO_ROOT, production_root  # noqa: E402
from align_captions import (  # noqa: E402
    normalize, align, transcript_tokens,
)
from jobcfg import load as load_jobcfg  # noqa: E402

ROOT = production_root()
AUDIO_DIR = ROOT / "04-audio"
NARRATION_TEXT = ROOT / "01-research" / "narration.txt"
SPELLING_FILE = ROOT / "01-research" / "spelling.json"
OPENROUTER_KEY = REPO_ROOT / "tts" / "openrouter" / "api-key"

NARRATION = AUDIO_DIR / "narration.wav"
NARRATION_CLEAN = AUDIO_DIR / "narration-clean.wav"
SCRIPT_JSON = AUDIO_DIR / "script.json"
WORDS_JSON = AUDIO_DIR / "words.json"

OPENROUTER_DEFAULT_MODEL = "heygen/heygen-voice-1-turbo"
OPENROUTER_DEFAULT_VOICE = "bram"

LIMIT_HARD_DUR = 65.0
MIN_DURATION_WORD = 0.04
GAP_MAX = 0.12

# Kontrak naskah untuk film ~60 dtk (AGENTS.md). Peringatan di bawah hanya
# informasi untuk manusia; script tidak menghentikan TTS karena jumlah kata.
TARGET_WORD_MIN = 150
TARGET_WORD_MAX = 158
LIMIT_HARD_WORD = 165

# Pace 154 WPM diukur pada naskah contoh 150 kata: 58,34 dtk. Kalau terlalu
# cepat setelah Gate 1, turunkan ke +10% dan ukur ulang; jangan menambah take.
EDGE_RATE = "+15%"
GOOGLE_SPEAKING_RATE = 1.15

# Istilah yang wajar digabung/dipecah Whisper. Selisih kata hanya dari
# istilah ini dianggap INFO, bukan kegagalan.
ALLOWLIST_JOIN = {
    "1920×1080×3", "full hd", "cmyk", "rgb", "nm", "khz", "dbtp", "lufs",
}

SINGKATAN = {
    "dll", "dsb", "dst", "dkk", "no", "nomor", "hlm", "hal", "vol", "th",
    "jl", "prof", "dr", "drs", "ir", "a.n", "u.p", "s.d", "d.a", "d.h",
}

PREFIX_SENTENCE = re.compile(r"^\s*(S\d{1,3})\s*\|\s*(.*)$")


# ------------------------------------------------------------
# 1. Naskah & ejaan
# ------------------------------------------------------------
def split_sentences(text: str) -> list[str]:
    """Pecah teks per . ? ! yang diikuti spasi/akhir, kecuali singkatan."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    result = []
    start_2 = 0
    for m in re.finditer(r"[.?!]+", text):
        end_2 = m.end()
        if end_2 < len(text) and not text[end_2].isspace():
            continue
        if m.group() == ".":
            previous = re.search(r"(\S+)$", text[:m.start()])
            if previous:
                word = previous.group(1).casefold().strip("\"'([{")
                if word.rstrip(".") in SINGKATAN:
                    continue
        cut = text[start_2:end_2].strip()
        if cut:
            result.append(cut)
        start_2 = end_2

    remaining = text[start_2:].strip()
    if remaining:
        result.append(remaining)
    return result


def parse_narration(text: str) -> list[dict]:
    """Return [{"sid", "text"}] dari naskah prefixed atau paragraf tanpa ID."""
    line = [
        b.strip() for b in text.splitlines()
        if b.strip() and not b.strip().startswith("#")
    ]
    if not line:
        sys.exit(f"ERROR: {NARRATION_TEXT} kosong.")

    berprefix = [bool(PREFIX_SENTENCE.match(b)) for b in line]
    sentence = []

    if all(berprefix):
        for b in line:
            m = PREFIX_SENTENCE.match(b)
            number = int(m.group(1)[1:])
            sid = f"S{number:02d}"
            content = m.group(2).strip()
            if not content:
                sys.exit(f"ERROR: kalimat {sid} kosong di {NARRATION_TEXT}.")
            sentence.append({"sid": sid, "text": content})
    elif any(berprefix):
        sys.exit(
            f"ERROR: {NARRATION_TEXT} mencampur baris ber-ID dan tanpa ID.\n"
            "Pakai S01|... untuk semua baris, atau tanpa ID sama sekali."
        )
    else:
        join = " ".join(line)
        for i, content in enumerate(split_sentences(join), start=1):
            sentence.append({"sid": f"S{i:02d}", "text": content})

    if not sentence:
        sys.exit(f"ERROR: tidak ada kalimat yang terbaca di {NARRATION_TEXT}.")

    sids = [k["sid"] for k in sentence]
    if len(set(sids)) != len(sids):
        sys.exit(f"ERROR: SID duplikat di {NARRATION_TEXT}: {sids}")

    return sentence


def word_count_message(count: int) -> tuple[str, str]:
    """Level + pesan jumlah kata naskah; sengaja non-fatal.

    Kontrak film ~60 dtk: target 150–158 kata, hard fail >165. Manusia yang
    memutuskan; script hanya memberi peringatan/informasi.
    """
    if count < TARGET_WORD_MIN:
        return (
            "warn",
            f"{count} kata — di bawah target {TARGET_WORD_MIN}–"
            f"{TARGET_WORD_MAX} kata (60 dtk).",
        )
    if count > LIMIT_HARD_WORD:
        return (
            "warn",
            f"{count} kata — di atas hard fail {LIMIT_HARD_WORD} kata; "
            "jangan lanjut tanpa persetujuan manusia.",
        )
    if count > TARGET_WORD_MAX:
        return (
            "info",
            f"{count} kata — di atas target {TARGET_WORD_MIN}–"
            f"{TARGET_WORD_MAX} kata, masih di bawah hard fail "
            f"{LIMIT_HARD_WORD}.",
        )
    return (
        "info",
        f"{count} kata — di dalam target {TARGET_WORD_MIN}–"
        f"{TARGET_WORD_MAX} kata (60 dtk).",
    )


def read_script() -> dict:
    """Baca naskah, kembalikan {"sentences", "text"} (teks asli)."""
    if not NARRATION_TEXT.exists():
        sys.exit(
            f"ERROR: {NARRATION_TEXT} tidak ada. Tulis naskah 150-158 kata dulu."
        )

    sentence = parse_narration(NARRATION_TEXT.read_text(encoding="utf-8"))
    text = " ".join(k["text"] for k in sentence)
    word_count = len(text.split())

    print(f"→ Naskah: {word_count} kata, {len(sentence)} kalimat")
    for k in sentence:
        if len(split_sentences(k["text"])) > 1:
            print(f"  ⚠️  {k['sid']} berisi lebih dari satu kalimat; "
                  "pecah jadi baris sendiri kalau ingin cue terpisah.")
    level, message = word_count_message(word_count)
    ikon = "⚠️" if level == "warn" else "i️"
    print(f"  {ikon}  {message}")

    return {"sentences": sentence, "text": text}


def write_script_json(script: dict, text_tts: str) -> None:
    data = {
        "sentences": script["sentences"],
        "text": text_tts,
    }
    SCRIPT_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"→ Script: {len(script['sentences'])} kalimat → {SCRIPT_JSON}")


def apply_spelling(text: str) -> str:
    """Ganti istilah yang sering salah dibaca TTS."""
    if not SPELLING_FILE.exists():
        return text

    peta = json.loads(SPELLING_FILE.read_text(encoding="utf-8"))
    for ditulis, diucap in peta.items():
        # case-insensitive, whole-word
        text = re.sub(
            rf"\b{re.escape(ditulis)}\b",
            diucap,
            text,
            flags=re.IGNORECASE,
        )

    print(f"→ Ejaan: {len(peta)} istilah diganti")
    return text


# ------------------------------------------------------------
# 2. TTS
# ------------------------------------------------------------
def tts_edge(text: str) -> None:
    """edge-tts — gratis, butuh internet."""
    print("→ TTS: edge-tts (id-ID-ArdiNeural)")

    try:
        import edge_tts  # noqa: F401
    except ImportError:
        sys.exit("ERROR: pip install edge-tts")

    mp3 = AUDIO_DIR / "narasi.mp3"
    subprocess.run(
        [
            sys.executable, "-m", "edge_tts",
            "--voice", "id-ID-ArdiNeural",
            "--rate", EDGE_RATE,
            "--pitch", "-2Hz",
            "--text", text,
            "--write-media", str(mp3),
        ],
        check=True,
    )

    # konversi ke wav 48kHz mono
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(mp3),
            "-ar", "48000", "-ac", "1",
            str(NARRATION),
        ],
        check=True,
    )
    mp3.unlink(missing_ok=True)


def _read_key_openrouter(path: Path) -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key

    path = path if path.is_absolute() else ROOT / path
    if not path.exists():
        sys.exit(
            f"ERROR: API key OpenRouter tidak ada di {path}.\n"
            "Taruh key di file itu, atau set OPENROUTER_API_KEY."
        )

    key = path.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"ERROR: file API key kosong: {path}")
    return key


def tts_openrouter(text: str, model: str, voice: str, key_path: Path,
                   language: str | None = None) -> None:
    """OpenRouter /api/v1/audio/speech — default HeyGen Voice Turbo (free)."""
    print(f"→ TTS: OpenRouter ({model}, voice={voice})")
    key = _read_key_openrouter(key_path)

    payload = {
        "model": model,
        "input": text,
        "voice": voice,
        # HeyGen hanya mengembalikan PCM. Model lain bisa mp3.
        "response_format": "pcm",
    }
    if language:
        payload["provider"] = {"options": {"heygen": {"language": language}}}

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/audio/speech",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost/motion-graphics-pipeline",
            "X-OpenRouter-Title": "motion-graphics-pipeline",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            audio = resp.read()
            ctype = resp.headers.get("Content-Type", "audio/pcm")
            generation = resp.headers.get("X-Generation-Id")
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        if err.code == 429:
            reset = err.headers.get("X-RateLimit-Reset") if err.headers else None
            if reset and reset.isdigit():
                when = datetime.fromtimestamp(int(reset) / 1000, timezone.utc)
                when_local = when.astimezone()
                print(f"  Batas gratis harian habis. Reset: {when_local:%d %b %H:%M} lokal.")
            print("  Tunggu reset, atau pakai model berbayar:")
            print("    --openrouter-model heygen/heygen-voice-1-turbo")
        sys.exit(f"ERROR: OpenRouter HTTP {err.code}: {detail[:800]}")
    except urllib.error.URLError as err:
        sys.exit(f"ERROR: tidak bisa menghubungi OpenRouter: {err.reason}")

    if not audio:
        sys.exit("ERROR: OpenRouter mengembalikan audio kosong.")

    # Content-Type: audio/pcm;rate=44100;channels=1
    params = {}
    for part in ctype.split(";")[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            params[k.strip().lower()] = v.strip()
    rate = int(params.get("rate", "44100"))
    channels = int(params.get("channels", "1"))

    if "mpeg" in ctype or "mp3" in ctype:
        temporary = AUDIO_DIR / "narasi-openrouter.mp3"
        temporary.write_bytes(audio)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(temporary)]
    else:
        temporary = AUDIO_DIR / "narasi-openrouter.pcm"
        temporary.write_bytes(audio)
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "s16le", "-ar", str(rate), "-ac", str(channels),
            "-i", str(temporary),
        ]

    subprocess.run(cmd + ["-ar", "48000", "-ac", "1", str(NARRATION)], check=True)
    temporary.unlink(missing_ok=True)

    if generation:
        print(f"  Generation ID: {generation}")
    if "mpeg" not in ctype and "mp3" not in ctype:
        print(f"  PCM {rate} Hz × {channels} ch → narration.wav 48 kHz mono")


def tts_google(text: str) -> None:
    """Google Cloud TTS — paling natural, berbayar."""
    print("→ TTS: Google Cloud (id-ID-Wavenet-A)")

    try:
        from google.cloud import texttospeech
    except ImportError:
        sys.exit("ERROR: pip install google-cloud-texttospeech")

    client = texttospeech.TextToSpeechClient()
    response = client.synthesize_speech(
        input=texttospeech.SynthesisInput(text=text),
        voice=texttospeech.VoiceSelectionParams(
            language_code="id-ID",
            name="id-ID-Wavenet-A",
        ),
        audio_config=texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            sample_rate_hertz=48000,
            speaking_rate=GOOGLE_SPEAKING_RATE,
            pitch=-1.0,
        ),
    )

    NARRATION.write_bytes(response.audio_content)


def tts_piper(text: str, model: str) -> None:
    """Piper — offline, gratis."""
    print(f"→ TTS: Piper ({model})")

    subprocess.run(
        [
            "piper",
            "--model", model,
            "--output_file", str(NARRATION),
        ],
        input=text.encode("utf-8"),
        check=True,
    )


# ------------------------------------------------------------
# 3. Rapikan jeda + audio prep
# ------------------------------------------------------------
def audio_duration(path: Path) -> float:
    return float(
        subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "csv=p=0",
                str(path),
            ],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    )


def tighten_pauses(prep: bool = False) -> None:
    stop_duration = 0.30 if prep else 0.4
    stop_silence = 0.12 if prep else 0.15
    print(f"→ Pangkas jeda > {stop_duration:.2f}s "
          f"(sisakan {stop_silence:.2f}s)")

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(NARRATION),
            "-af",
            f"silenceremove=stop_periods=-1:stop_duration={stop_duration}"
            f":stop_threshold=-35dB:stop_silence={stop_silence}",
            str(NARRATION_CLEAN),
        ],
        check=True,
    )

    print(f"  Durasi final: {audio_duration(NARRATION_CLEAN):.2f} detik")


def atempo(path: Path, faktor: float) -> None:
    temporary = path.with_name(path.stem + ".atempo.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(path),
            "-filter:a", f"atempo={faktor:.6f}",
            "-ar", "48000", "-ac", "1",
            str(temporary),
        ],
        check=True,
    )
    temporary.replace(path)


def normalize_loudness(path: Path, i_lufs: float = -16.0,
                         true_peak: float = -1.5) -> None:
    """Loudnorm satu pass untuk narasi prep (final tetap dua pass)."""
    temporary = path.with_name(path.stem + ".loudnorm.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(path),
            "-af", f"loudnorm=I={i_lufs}:TP={true_peak}:LRA=11",
            "-ar", "48000", "-ac", "1",
            str(temporary),
        ],
        check=True,
    )
    temporary.replace(path)


VALUE_PREP_OFF = {"0", "false", "no", "off"}


def prep_enabled(value: str | None) -> bool:
    """True kalau satu nilai AUDIO_PREP berarti aktif.

    Murni string, tanpa membaca environment/job.env: mudah diuji. Nilai
    kosong/None dianggap default aktif; hanya 0/false/no/off yang mematikan.
    """
    text = "" if value is None else str(value).strip().lower()
    return text not in VALUE_PREP_OFF


def audio_prep_enabled(value: str | None = None) -> bool:
    """AUDIO_PREP efektif; tanpa nilai eksplisit baca job.env lewat jobcfg.

    Environment tetap menang atas job.env karena `jobcfg.muat()` membaca
    environment lebih dulu. Default (job.env tidak menulis AUDIO_PREP) aktif.
    Kalau jobcfg gagal, jangan gagalkan TTS hanya karena saklar prep: pakai
    default aktif dengan pesan yang jelas.
    """
    if value is not None:
        return prep_enabled(value)
    try:
        value_job = load_jobcfg(ROOT).get("AUDIO_PREP", "1")
    except (Exception, SystemExit) as exc:
        print(f"⚠️  jobcfg gagal membaca AUDIO_PREP ({exc}); "
              "memakai default aktif (1).", file=sys.stderr)
        return True
    return prep_enabled(value_job)


def atempo_factor(duration: float, target: float) -> float:
    """Atempo maksimal 1.10x; 1.0 kalau sudah di dalam target."""
    if duration <= target:
        return 1.0
    return min(1.10, duration / target)


def vo_prep(target: float) -> None:
    """Atempo (maks 1.10x) + loudnorm satu pass untuk narration-clean.wav."""
    if target <= 0:
        sys.exit(f"ERROR: TARGET_DUR={target} harus lebih dari 0.")

    dur_start = audio_duration(NARRATION_CLEAN)
    faktor = atempo_factor(dur_start, target)

    if faktor > 1.001:
        print(f"→ Audio prep: {dur_start:.2f}s > target {target:.2f}s, "
              f"atempo {faktor:.3f}x")
        atempo(NARRATION_CLEAN, faktor)
    else:
        faktor = 1.0

    dur_end = audio_duration(NARRATION_CLEAN)
    normalize_loudness(NARRATION_CLEAN)

    print("→ Ringkasan audio prep")
    print(f"  Durasi awal   : {dur_start:.2f} dtk")
    print(f"  Faktor atempo : {faktor:.3f}x")
    print(f"  Durasi akhir  : {dur_end:.2f} dtk")
    print(f"  Target        : {target:.2f} dtk")
    print("  Loudness      : -16.0 LUFS (satu pass)")

    if dur_end > LIMIT_HARD_DUR:
        sys.exit(
            f"ERROR: narasi masih {dur_end:.2f} dtk setelah prep "
            f"(batas keras {LIMIT_HARD_DUR:.0f} dtk).\n"
            "Minta manusia memangkas naskah; jangan paksa tempo."
        )

    if dur_end > target:
        print(f"  Verdict       : ⚠️  {dur_end - target:+.2f} dtk di atas "
              "target, masih di bawah batas keras 65 dtk.")
    else:
        print("  Verdict       : ✅ di dalam target")


# ------------------------------------------------------------
# 4. Alignment per kata
# ------------------------------------------------------------
def _key_allow(word: str) -> str:
    return word.casefold().strip(".,;:!?()[]\"'")


def _block_allow(tokens: list[str]) -> bool:
    """True kalau seluruh blok kata termasuk istilah allowlist."""
    if not tokens:
        return False
    text = " ".join(_key_allow(t) for t in tokens)
    for phrase in sorted(ALLOWLIST_JOIN, key=len, reverse=True):
        text = re.sub(
            rf"(?<!\w){re.escape(phrase)}(?!\w)",
            " ",
            text,
        )
    return not text.strip()


def print_diff(narration_text: str, whisper_words: list[dict],
               maks: int = 20) -> dict:
    """Bandingkan kata naskah vs Whisper (setelah normalisasi)."""
    asli = narration_text.split()
    trans = transcript_tokens(whisper_words)
    a = [normalize(w) for w in asli]
    b = [normalize(w["word"]) for w in trans]
    sm = SequenceMatcher(None, a, b, autojunk=False)

    allowed = 0
    tidak_allowed = 0
    dicetak = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        block_narration = asli[i1:i2]
        block_whisper = [w["word"] for w in trans[j1:j2]]
        if _block_allow(block_narration):
            allowed += 1
            continue
        tidak_allowed += 1
        if dicetak < maks:
            dicetak += 1
            print(f"  {tag:9} naskah={block_narration!r} "
                  f"whisper={block_whisper!r}")

    diff = len(asli) - len(trans)
    if tidak_allowed == 0 and diff:
        print(f"  i️  Selisih {diff:+d} kata dijelaskan allowlist "
              "(angka/akronim); bukan kegagalan.")
    elif tidak_allowed == 0 and allowed:
        print(f"  ℹ️  {allowed} selisih hanya pada istilah allowlist "
              "(angka/akronim).")
    elif tidak_allowed:
        print(f"  ⚠️  {tidak_allowed} blok kata tidak cocok "
              f"(ditampilkan maks {maks}).")

    return {
        "diizinkan": allowed,
        "tidak_diizinkan": tidak_allowed,
        "jumlah": len(trans),
    }


def validate_words(narration_text: str, word: list[dict],
                  whisper_words: list[dict] | None = None,
                  verbose: bool = True) -> dict:
    """Cek jumlah, monoton, durasi minimum, dan gap. Perbaiki durasi pendek."""
    count_narration = len(narration_text.split())
    word_count = len(word)

    down = []
    for i in range(1, len(word)):
        if word[i]["start"] < word[i - 1]["start"] - 0.001:
            down.append((i, word[i - 1]["start"], word[i]["start"]))

    short = []
    for i, w in enumerate(word):
        if w["end"] - w["start"] < MIN_DURATION_WORD:
            short.append((i, w["end"] - w["start"]))
            w["end"] = round(w["start"] + MIN_DURATION_WORD, 3)

    gap = []
    for i in range(1, len(word)):
        distance = word[i]["start"] - word[i - 1]["end"]
        if distance > GAP_MAX:
            gap.append((distance, i))
    gap.sort(reverse=True)

    if verbose:
        print(f"→ Validasi: {word_count} kata aligned, "
              f"{count_narration} kata naskah")
        if word_count != count_narration:
            print(f"  ⚠️  Jumlah kata aligned {word_count} != "
                  f"naskah {count_narration}.")
        else:
            print("  ✅ Jumlah kata aligned = naskah.")

        if down:
            print(f"  ⚠️  Waktu tidak monoton di {len(down)} titik: "
                  f"{down[:5]}")
        else:
            print("  ✅ Waktu monoton naik.")

        if short:
            print(f"  ⚠️  {len(short)} kata < {MIN_DURATION_WORD:.2f} dtk; "
                  "durasi dirapikan.")
        else:
            print(f"  ✅ Semua kata >= {MIN_DURATION_WORD:.2f} dtk.")

        if gap:
            print(f"  ⚠️  {len(gap)} gap > {GAP_MAX:.2f} dtk; "
                  "10 teratas:")
            for distance, i in gap[:10]:
                print(f"     {distance:.3f}s  "
                      f"{word[i - 1]['word']} → {word[i]['word']}")
        else:
            print(f"  ✅ Tidak ada gap > {GAP_MAX:.2f} dtk.")

    report = {
        "jumlah_naskah": count_narration,
        "word_count": word_count,
        "monoton": not down,
        "turun": down,
        "durasi_pendek": len(short),
        "gap_besar": len(gap),
        "gap": gap,
        "diff": {},
    }

    if whisper_words is not None:
        count_didengar = len(transcript_tokens(whisper_words))
        if verbose:
            print(f"→ Diff Whisper vs naskah "
                  f"({count_didengar} kata didengar):")
        report["diff"] = print_diff(narration_text, whisper_words)
        report["jumlah_didengar"] = count_didengar

    return report


def _sids_from_script(script: dict, word_count: int) -> list[str]:
    sids = []
    for sentence in script["sentences"]:
        sids.extend([sentence["sid"]] * len(sentence["text"].split()))
    if len(sids) != word_count:
        print(f"  ⚠️  Peta SID ({len(sids)}) != kata naskah "
              f"({word_count}); kata sisa memakai SID terakhir.")
        sids = (sids + ["S01"] * word_count)[:word_count]
    return sids


def align_word(script: dict | None = None,
               cfg: dict | None = None) -> None:
    print("→ Alignment: faster-whisper")

    if script is None:
        script = read_script()
    if cfg is None:
        cfg = load_jobcfg(ROOT)

    narration_text = " ".join(k["text"] for k in script["sentences"])
    sids = _sids_from_script(script, len(narration_text.split()))

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("ERROR: pip install faster-whisper")

    # coba GPU dulu, fallback ke CPU
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
        _ = model.transcribe(str(NARRATION_CLEAN), language="id", word_timestamps=True)
        print("  Device: cuda")
    except Exception:
        print("  Device: cpu (cuda tidak tersedia)")
        model = WhisperModel("small", device="cpu", compute_type="int8")

    segments, _ = model.transcribe(
        str(NARRATION_CLEAN),
        language="id",
        word_timestamps=True,
        vad_filter=False,
    )

    whisper = []
    for seg in segments:
        for w in seg.words:
            word = w.word.strip()
            if word:
                whisper.append({
                    "word": word,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                })

    aligned = align(narration_text, whisper, sids=sids)
    report = validate_words(narration_text, aligned, whisper_words=whisper)

    word_out = []
    for w in aligned:
        word_out.append({
            "sid": w.get("sid", "S01"),
            "word": w["word"],
            "start": round(w["start"], 3),
            "end": round(w["end"], 3),
        })

    # Gabung kata per SID untuk rentang kalimat.
    sentence_out = []
    for sentence in script["sentences"]:
        sid = sentence["sid"]
        member = [w for w in word_out if w["sid"] == sid]
        if member:
            start = member[0]["start"]
            end = member[-1]["end"]
        else:
            start = sentence_out[-1]["end"] if sentence_out else 0.0
            end = start
        sentence_out.append({
            "sid": sid,
            "text": sentence["text"],
            "start": start,
            "end": end,
        })

    duration = audio_duration(NARRATION_CLEAN)
    data = {
        "dur": round(duration, 3),
        "offset": cfg["OFFSET"],
        "tail": cfg["TAIL"],
        "sentences": sentence_out,
        "words": word_out,
    }
    WORDS_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"  {len(word_out)} kata, {len(sentence_out)} kalimat "
          f"→ {WORDS_JSON}")
    print(f"  Durasi audio: {duration:.3f} dtk")

    if word_out:
        diff = duration - word_out[-1]["end"]
        # Audio biasanya punya ekor silence; itu wajar. Yang berbahaya kalau
        # kata terakhir "melewati" durasi audio (selisih negatif).
        if diff < -0.3 or diff > 0.8:
            print(f"  ⚠️  Selisih {diff:+.2f}s — cek hasil alignment manual.")
        else:
            print(f"  ✅ Alignment cocok (ekor audio {diff:.2f}s)")

    if report["monoton"] and not report["durasi_pendek"]:
        print("  ✅ Validasi alignment lulus.")
    else:
        print("  ⚠️  Validasi alignment lulus dengan peringatan; "
              "manusia tetap perlu mendengar narasi.")


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION atau folder aktif)",
    )
    parser.add_argument(
        "--engine", choices=["edge", "google", "piper", "openrouter"],
        default="edge",
        help="TTS engine (default: edge)",
    )
    parser.add_argument(
        "--piper-model", default="id_ID-voice.onnx",
        help="Path model Piper (kalau --engine piper)",
    )
    parser.add_argument(
        "--openrouter-model", default=OPENROUTER_DEFAULT_MODEL,
        help=f"Model OpenRouter (default: {OPENROUTER_DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--openrouter-voice", default=OPENROUTER_DEFAULT_VOICE,
        help=f"Voice OpenRouter (default: {OPENROUTER_DEFAULT_VOICE})",
    )
    parser.add_argument(
        "--openrouter-key", default=str(OPENROUTER_KEY),
        help="Path file API key OpenRouter (atau set OPENROUTER_API_KEY)",
    )
    parser.add_argument(
        "--openrouter-language", default="id",
        help="Kode bahasa untuk provider HeyGen (default: id).",
    )
    parser.add_argument(
        "--skip-tts", action="store_true",
        help="Lewati TTS, cuma realign (kalau narasi sudah ada)",
    )
    parser.add_argument(
        "--no-script-json", action="store_true",
        help="Jangan tulis 04-audio/script.json",
    )
    parser.add_argument(
        "--script-only", action="store_true",
        help="Hanya tulis 04-audio/script.json dari naskah, lalu keluar. "
             "Tidak menyentuh narasi/words.json.",
    )
    args = parser.parse_args()

    if args.script_only and args.no_script_json:
        parser.error("--script-only dan --no-script-json tidak bisa digabung")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    script = read_script()
    text_ucap = apply_spelling(script["text"])
    if not args.no_script_json:
        write_script_json(script, text_ucap)

    if args.script_only:
        print("✅ script.json selesai (narasi/words.json tidak disentuh).")
        return

    prep = audio_prep_enabled()
    kfg = load_jobcfg(ROOT)
    target = kfg["TARGET_DUR"]

    if not args.skip_tts:
        if args.engine == "edge":
            tts_edge(text_ucap)
        elif args.engine == "google":
            tts_google(text_ucap)
        elif args.engine == "openrouter":
            tts_openrouter(
                text_ucap,
                model=args.openrouter_model,
                voice=args.openrouter_voice,
                key_path=Path(args.openrouter_key),
                language=args.openrouter_language,
            )
        else:
            tts_piper(text_ucap, args.piper_model)

        tighten_pauses(prep=prep)
    else:
        if not NARRATION_CLEAN.exists():
            if NARRATION.exists():
                tighten_pauses(prep=prep)
            else:
                sys.exit("ERROR: --skip-tts tapi narasi belum ada.")

    if prep:
        vo_prep(target=target)

    align_word(script, cfg=kfg)

    print("")
    print("✅ Tahap audio selesai.")
    print("")
    print("Langkah berikutnya:")
    print("  .venv/bin/python scripts/05_build_overlay.py")


if __name__ == "__main__":
    main()
