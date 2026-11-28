#!/usr/bin/env python3
"""
04_tts_align.py — generate narasi TTS + timestamp per kata.

Pakai:
    cd production/<judul>
    python ../../scripts/04_tts_align.py                       # edge-tts
    python ../../scripts/04_tts_align.py --engine openrouter   # OpenRouter
    python ../../scripts/04_tts_align.py --engine google       # Google Cloud
    python ../../scripts/04_tts_align.py --engine piper        # Piper offline

Format naskah (01-riset/naskah.txt):
    S01|Coba dekatkan mata ke layar.
    S02|Titiknya cuma merah, hijau, biru.

    Satu baris = satu kalimat, prefix S01|, S02|, ... opsional. Tanpa
    prefix, teks dipecah per kalimat (. ? !) dan ID dibuat otomatis.
    Baris komentar yang diawali # diabaikan. Format paragraf lama
    (satu paragraf tanpa ID) tetap didukung.

    ID dan teks kalimat ditulis ke 04-audio/script.json:
        {"sentences": [{"sid": "S01", "text": "..."}], "text": "..."}
    ``text`` adalah gabungan tanpa ID yang dipakai untuk TTS (sudah
    melewati ejaan.json). Pakai --no-script-json untuk melewatinya.
    Pakai --script-only untuk hanya menulis script.json dari naskah (mis.
    produksi lama yang words.json-nya sudah disetujui); narasi dan
    words.json tidak disentuh.

Output:
    04-audio/narasi.wav
    04-audio/narasi-rapi.wav    (jeda dipangkas)
    04-audio/script.json        (kalimat + SID)
    04-audio/words.json         schema baru:
        {
          "dur": 59.999, "offset": 0.0, "tail": 0.4,
          "sentences": [{"sid": "S01", "text": "...", "start": 0.0, "end": 3.2}],
          "words": [{"sid": "S01", "word": "Coba", "start": 0.0, "end": 0.48}]
        }
        Schema lama ([{word, start, end}, ...]) masih bisa dibaca oleh
        align_captions.muat_words().

Environment:
    TARGET_DUR   target durasi narasi dalam detik (default 60)
    AUDIO_PREP   default aktif (1): pangkas jeda ke 0.12/0.30 dtk, atempo
                 maks 1.10x kalau > TARGET_DUR, lalu loudnorm satu pass ke
                 -16 LUFS. Set AUDIO_PREP=0/false/no/off untuk perilaku
                 lama: pangkas jeda 0.15/0.4 tanpa atempo/loudnorm prep.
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
    normalisasi, selaraskan, token_transkrip,
)
from jobcfg import muat as muat_jobcfg  # noqa: E402

ROOT = production_root()
AUDIO_DIR = ROOT / "04-audio"
NASKAH = ROOT / "01-riset" / "naskah.txt"
EJAAN_FILE = ROOT / "01-riset" / "ejaan.json"
OPENROUTER_KEY = REPO_ROOT / "tts" / "openrouter" / "api-key"

NARASI = AUDIO_DIR / "narasi.wav"
NARASI_RAPI = AUDIO_DIR / "narasi-rapi.wav"
SCRIPT_JSON = AUDIO_DIR / "script.json"
WORDS_JSON = AUDIO_DIR / "words.json"

OPENROUTER_DEFAULT_MODEL = "heygen/heygen-voice-1-turbo"
OPENROUTER_DEFAULT_VOICE = "bram"

BATAS_KERAS_DUR = 65.0
MIN_DURASI_KATA = 0.04
GAP_MAKS = 0.12

# Kontrak naskah untuk film ~60 dtk (AGENTS.md). Peringatan di bawah hanya
# informasi untuk manusia; script tidak menghentikan TTS karena jumlah kata.
TARGET_KATA_MIN = 150
TARGET_KATA_MAX = 158
BATAS_KERAS_KATA = 165

# Pace 154 WPM diukur pada naskah contoh 150 kata: 58,34 dtk. Kalau terlalu
# cepat setelah Gate 1, turunkan ke +10% dan ukur ulang; jangan menambah take.
EDGE_RATE = "+15%"
GOOGLE_SPEAKING_RATE = 1.15

# Istilah yang wajar digabung/dipecah Whisper. Selisih kata hanya dari
# istilah ini dianggap INFO, bukan kegagalan.
ALLOWLIST_GABUNG = {
    "1920×1080×3", "full hd", "cmyk", "rgb", "nm", "khz", "dbtp", "lufs",
}

SINGKATAN = {
    "dll", "dsb", "dst", "dkk", "no", "nomor", "hlm", "hal", "vol", "th",
    "jl", "prof", "dr", "drs", "ir", "a.n", "u.p", "s.d", "d.a", "d.h",
}

PREFIX_KALIMAT = re.compile(r"^\s*(S\d{1,3})\s*\|\s*(.*)$")


# ------------------------------------------------------------
# 1. Naskah & ejaan
# ------------------------------------------------------------
def pecah_kalimat(teks: str) -> list[str]:
    """Pecah teks per . ? ! yang diikuti spasi/akhir, kecuali singkatan."""
    teks = re.sub(r"\s+", " ", teks).strip()
    if not teks:
        return []

    hasil = []
    mulai = 0
    for m in re.finditer(r"[.?!]+", teks):
        akhir = m.end()
        if akhir < len(teks) and not teks[akhir].isspace():
            continue
        if m.group() == ".":
            sebelumnya = re.search(r"(\S+)$", teks[:m.start()])
            if sebelumnya:
                kata = sebelumnya.group(1).casefold().strip("\"'([{")
                if kata.rstrip(".") in SINGKATAN:
                    continue
        potong = teks[mulai:akhir].strip()
        if potong:
            hasil.append(potong)
        mulai = akhir

    sisa = teks[mulai:].strip()
    if sisa:
        hasil.append(sisa)
    return hasil


def parse_naskah(teks: str) -> list[dict]:
    """Return [{"sid", "text"}] dari naskah prefixed atau paragraf lama."""
    baris = [
        b.strip() for b in teks.splitlines()
        if b.strip() and not b.strip().startswith("#")
    ]
    if not baris:
        sys.exit(f"ERROR: {NASKAH} kosong.")

    berprefix = [bool(PREFIX_KALIMAT.match(b)) for b in baris]
    kalimat = []

    if all(berprefix):
        for b in baris:
            m = PREFIX_KALIMAT.match(b)
            nomor = int(m.group(1)[1:])
            sid = f"S{nomor:02d}"
            isi = m.group(2).strip()
            if not isi:
                sys.exit(f"ERROR: kalimat {sid} kosong di {NASKAH}.")
            kalimat.append({"sid": sid, "text": isi})
    elif any(berprefix):
        sys.exit(
            f"ERROR: {NASKAH} mencampur baris ber-ID dan tanpa ID.\n"
            "Pakai S01|... untuk semua baris, atau tanpa ID sama sekali."
        )
    else:
        gabung = " ".join(baris)
        for i, isi in enumerate(pecah_kalimat(gabung), start=1):
            kalimat.append({"sid": f"S{i:02d}", "text": isi})

    if not kalimat:
        sys.exit(f"ERROR: tidak ada kalimat yang terbaca di {NASKAH}.")

    sids = [k["sid"] for k in kalimat]
    if len(set(sids)) != len(sids):
        sys.exit(f"ERROR: SID duplikat di {NASKAH}: {sids}")

    return kalimat


def pesan_jumlah_kata(jumlah: int) -> tuple[str, str]:
    """Level + pesan jumlah kata naskah; sengaja non-fatal.

    Kontrak film ~60 dtk: target 150–158 kata, hard fail >165. Manusia yang
    memutuskan; script hanya memberi peringatan/informasi.
    """
    if jumlah < TARGET_KATA_MIN:
        return (
            "warn",
            f"{jumlah} kata — di bawah target {TARGET_KATA_MIN}–"
            f"{TARGET_KATA_MAX} kata (60 dtk).",
        )
    if jumlah > BATAS_KERAS_KATA:
        return (
            "warn",
            f"{jumlah} kata — di atas hard fail {BATAS_KERAS_KATA} kata; "
            "jangan lanjut tanpa persetujuan manusia.",
        )
    if jumlah > TARGET_KATA_MAX:
        return (
            "info",
            f"{jumlah} kata — di atas target {TARGET_KATA_MIN}–"
            f"{TARGET_KATA_MAX} kata, masih di bawah hard fail "
            f"{BATAS_KERAS_KATA}.",
        )
    return (
        "info",
        f"{jumlah} kata — di dalam target {TARGET_KATA_MIN}–"
        f"{TARGET_KATA_MAX} kata (60 dtk).",
    )


def baca_script() -> dict:
    """Baca naskah, kembalikan {"sentences", "text"} (teks asli)."""
    if not NASKAH.exists():
        sys.exit(
            f"ERROR: {NASKAH} tidak ada. Tulis naskah 150-158 kata dulu."
        )

    kalimat = parse_naskah(NASKAH.read_text(encoding="utf-8"))
    teks = " ".join(k["text"] for k in kalimat)
    jumlah_kata = len(teks.split())

    print(f"→ Naskah: {jumlah_kata} kata, {len(kalimat)} kalimat")
    for k in kalimat:
        if len(pecah_kalimat(k["text"])) > 1:
            print(f"  ⚠️  {k['sid']} berisi lebih dari satu kalimat; "
                  "pecah jadi baris sendiri kalau ingin cue terpisah.")
    level, pesan = pesan_jumlah_kata(jumlah_kata)
    ikon = "⚠️" if level == "warn" else "i️"
    print(f"  {ikon}  {pesan}")

    return {"sentences": kalimat, "text": teks}


def tulis_script_json(script: dict, teks_tts: str) -> None:
    data = {
        "sentences": script["sentences"],
        "text": teks_tts,
    }
    SCRIPT_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"→ Script: {len(script['sentences'])} kalimat → {SCRIPT_JSON}")


def terapkan_ejaan(teks: str) -> str:
    """Ganti istilah yang sering salah dibaca TTS."""
    if not EJAAN_FILE.exists():
        return teks

    peta = json.loads(EJAAN_FILE.read_text(encoding="utf-8"))
    for ditulis, diucap in peta.items():
        # case-insensitive, whole-word
        teks = re.sub(
            rf"\b{re.escape(ditulis)}\b",
            diucap,
            teks,
            flags=re.IGNORECASE,
        )

    print(f"→ Ejaan: {len(peta)} istilah diganti")
    return teks


# ------------------------------------------------------------
# 2. TTS
# ------------------------------------------------------------
def tts_edge(teks: str) -> None:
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
            "--text", teks,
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
            str(NARASI),
        ],
        check=True,
    )
    mp3.unlink(missing_ok=True)


def _baca_kunci_openrouter(path: Path) -> str:
    kunci = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if kunci:
        return kunci

    path = path if path.is_absolute() else ROOT / path
    if not path.exists():
        sys.exit(
            f"ERROR: API key OpenRouter tidak ada di {path}.\n"
            "Taruh key di file itu, atau set OPENROUTER_API_KEY."
        )

    kunci = path.read_text(encoding="utf-8").strip()
    if not kunci:
        sys.exit(f"ERROR: file API key kosong: {path}")
    return kunci


def tts_openrouter(teks: str, model: str, voice: str, key_path: Path,
                   language: str | None = None) -> None:
    """OpenRouter /api/v1/audio/speech — default HeyGen Voice Turbo (free)."""
    print(f"→ TTS: OpenRouter ({model}, voice={voice})")
    kunci = _baca_kunci_openrouter(key_path)

    payload = {
        "model": model,
        "input": teks,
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
            "Authorization": f"Bearer {kunci}",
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
                kapan = datetime.fromtimestamp(int(reset) / 1000, timezone.utc)
                kapan_lokal = kapan.astimezone()
                print(f"  Batas gratis harian habis. Reset: {kapan_lokal:%d %b %H:%M} lokal.")
            print("  Tunggu reset, atau pakai model berbayar:")
            print("    --openrouter-model heygen/heygen-voice-1-turbo")
        sys.exit(f"ERROR: OpenRouter HTTP {err.code}: {detail[:800]}")
    except urllib.error.URLError as err:
        sys.exit(f"ERROR: tidak bisa menghubungi OpenRouter: {err.reason}")

    if not audio:
        sys.exit("ERROR: OpenRouter mengembalikan audio kosong.")

    # Content-Type: audio/pcm;rate=44100;channels=1
    params = {}
    for bagian in ctype.split(";")[1:]:
        if "=" in bagian:
            k, v = bagian.split("=", 1)
            params[k.strip().lower()] = v.strip()
    rate = int(params.get("rate", "44100"))
    channels = int(params.get("channels", "1"))

    if "mpeg" in ctype or "mp3" in ctype:
        sementara = AUDIO_DIR / "narasi-openrouter.mp3"
        sementara.write_bytes(audio)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(sementara)]
    else:
        sementara = AUDIO_DIR / "narasi-openrouter.pcm"
        sementara.write_bytes(audio)
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-f", "s16le", "-ar", str(rate), "-ac", str(channels),
            "-i", str(sementara),
        ]

    subprocess.run(cmd + ["-ar", "48000", "-ac", "1", str(NARASI)], check=True)
    sementara.unlink(missing_ok=True)

    if generation:
        print(f"  Generation ID: {generation}")
    if "mpeg" not in ctype and "mp3" not in ctype:
        print(f"  PCM {rate} Hz × {channels} ch → narasi.wav 48 kHz mono")


def tts_google(teks: str) -> None:
    """Google Cloud TTS — paling natural, berbayar."""
    print("→ TTS: Google Cloud (id-ID-Wavenet-A)")

    try:
        from google.cloud import texttospeech
    except ImportError:
        sys.exit("ERROR: pip install google-cloud-texttospeech")

    client = texttospeech.TextToSpeechClient()
    response = client.synthesize_speech(
        input=texttospeech.SynthesisInput(text=teks),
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

    NARASI.write_bytes(response.audio_content)


def tts_piper(teks: str, model: str) -> None:
    """Piper — offline, gratis."""
    print(f"→ TTS: Piper ({model})")

    subprocess.run(
        [
            "piper",
            "--model", model,
            "--output_file", str(NARASI),
        ],
        input=teks.encode("utf-8"),
        check=True,
    )


# ------------------------------------------------------------
# 3. Rapikan jeda + audio prep
# ------------------------------------------------------------
def durasi_audio(path: Path) -> float:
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


def rapikan_jeda(prep: bool = False) -> None:
    stop_duration = 0.30 if prep else 0.4
    stop_silence = 0.12 if prep else 0.15
    print(f"→ Pangkas jeda > {stop_duration:.2f}s "
          f"(sisakan {stop_silence:.2f}s)")

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(NARASI),
            "-af",
            f"silenceremove=stop_periods=-1:stop_duration={stop_duration}"
            f":stop_threshold=-35dB:stop_silence={stop_silence}",
            str(NARASI_RAPI),
        ],
        check=True,
    )

    print(f"  Durasi final: {durasi_audio(NARASI_RAPI):.2f} detik")


def atempo(path: Path, faktor: float) -> None:
    sementara = path.with_name(path.stem + ".atempo.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(path),
            "-filter:a", f"atempo={faktor:.6f}",
            "-ar", "48000", "-ac", "1",
            str(sementara),
        ],
        check=True,
    )
    sementara.replace(path)


def normalisasi_loudness(path: Path, i_lufs: float = -16.0,
                         true_peak: float = -1.5) -> None:
    """Loudnorm satu pass untuk narasi prep (final tetap dua pass)."""
    sementara = path.with_name(path.stem + ".loudnorm.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(path),
            "-af", f"loudnorm=I={i_lufs}:TP={true_peak}:LRA=11",
            "-ar", "48000", "-ac", "1",
            str(sementara),
        ],
        check=True,
    )
    sementara.replace(path)


NILAI_PREP_MATI = {"0", "false", "no", "off"}


def prep_aktif(nilai: str | None) -> bool:
    """True kalau satu nilai AUDIO_PREP berarti aktif.

    Murni string, tanpa membaca environment/job.env: mudah diuji. Nilai
    kosong/None dianggap default aktif; hanya 0/false/no/off yang mematikan.
    """
    teks = "" if nilai is None else str(nilai).strip().lower()
    return teks not in NILAI_PREP_MATI


def audio_prep_aktif(nilai: str | None = None) -> bool:
    """AUDIO_PREP efektif; tanpa nilai eksplisit baca job.env lewat jobcfg.

    Environment tetap menang atas job.env karena `jobcfg.muat()` membaca
    environment lebih dulu. Default (job.env tidak menulis AUDIO_PREP) aktif.
    Kalau jobcfg gagal, jangan gagalkan TTS hanya karena saklar prep: pakai
    default aktif dengan pesan yang jelas.
    """
    if nilai is not None:
        return prep_aktif(nilai)
    try:
        nilai_job = muat_jobcfg(ROOT).get("AUDIO_PREP", "1")
    except (Exception, SystemExit) as exc:
        print(f"⚠️  jobcfg gagal membaca AUDIO_PREP ({exc}); "
              "memakai default aktif (1).", file=sys.stderr)
        return True
    return prep_aktif(nilai_job)


def faktor_atempo(durasi: float, target: float) -> float:
    """Atempo maksimal 1.10x; 1.0 kalau sudah di dalam target."""
    if durasi <= target:
        return 1.0
    return min(1.10, durasi / target)


def vo_prep(target: float) -> None:
    """Atempo (maks 1.10x) + loudnorm satu pass untuk narasi-rapi.wav."""
    if target <= 0:
        sys.exit(f"ERROR: TARGET_DUR={target} harus lebih dari 0.")

    dur_awal = durasi_audio(NARASI_RAPI)
    faktor = faktor_atempo(dur_awal, target)

    if faktor > 1.001:
        print(f"→ Audio prep: {dur_awal:.2f}s > target {target:.2f}s, "
              f"atempo {faktor:.3f}x")
        atempo(NARASI_RAPI, faktor)
    else:
        faktor = 1.0

    dur_akhir = durasi_audio(NARASI_RAPI)
    normalisasi_loudness(NARASI_RAPI)

    print("→ Ringkasan audio prep")
    print(f"  Durasi awal   : {dur_awal:.2f} dtk")
    print(f"  Faktor atempo : {faktor:.3f}x")
    print(f"  Durasi akhir  : {dur_akhir:.2f} dtk")
    print(f"  Target        : {target:.2f} dtk")
    print("  Loudness      : -16.0 LUFS (satu pass)")

    if dur_akhir > BATAS_KERAS_DUR:
        sys.exit(
            f"ERROR: narasi masih {dur_akhir:.2f} dtk setelah prep "
            f"(batas keras {BATAS_KERAS_DUR:.0f} dtk).\n"
            "Minta manusia memangkas naskah; jangan paksa tempo."
        )

    if dur_akhir > target:
        print(f"  Verdict       : ⚠️  {dur_akhir - target:+.2f} dtk di atas "
              "target, masih di bawah batas keras 65 dtk.")
    else:
        print("  Verdict       : ✅ di dalam target")


# ------------------------------------------------------------
# 4. Alignment per kata
# ------------------------------------------------------------
def _kunci_allow(kata: str) -> str:
    return kata.casefold().strip(".,;:!?()[]\"'")


def _blok_allow(tokens: list[str]) -> bool:
    """True kalau seluruh blok kata termasuk istilah allowlist."""
    if not tokens:
        return False
    teks = " ".join(_kunci_allow(t) for t in tokens)
    for frasa in sorted(ALLOWLIST_GABUNG, key=len, reverse=True):
        teks = re.sub(
            rf"(?<!\w){re.escape(frasa)}(?!\w)",
            " ",
            teks,
        )
    return not teks.strip()


def cetak_diff(naskah_teks: str, whisper_words: list[dict],
               maks: int = 20) -> dict:
    """Bandingkan kata naskah vs Whisper (setelah normalisasi)."""
    asli = naskah_teks.split()
    trans = token_transkrip(whisper_words)
    a = [normalisasi(w) for w in asli]
    b = [normalisasi(w["word"]) for w in trans]
    sm = SequenceMatcher(None, a, b, autojunk=False)

    diizinkan = 0
    tidak_diizinkan = 0
    dicetak = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        blok_naskah = asli[i1:i2]
        blok_whisper = [w["word"] for w in trans[j1:j2]]
        if _blok_allow(blok_naskah):
            diizinkan += 1
            continue
        tidak_diizinkan += 1
        if dicetak < maks:
            dicetak += 1
            print(f"  {tag:9} naskah={blok_naskah!r} "
                  f"whisper={blok_whisper!r}")

    selisih = len(asli) - len(trans)
    if tidak_diizinkan == 0 and selisih:
        print(f"  i️  Selisih {selisih:+d} kata dijelaskan allowlist "
              "(angka/akronim); bukan kegagalan.")
    elif tidak_diizinkan == 0 and diizinkan:
        print(f"  ℹ️  {diizinkan} selisih hanya pada istilah allowlist "
              "(angka/akronim).")
    elif tidak_diizinkan:
        print(f"  ⚠️  {tidak_diizinkan} blok kata tidak cocok "
              f"(ditampilkan maks {maks}).")

    return {
        "diizinkan": diizinkan,
        "tidak_diizinkan": tidak_diizinkan,
        "jumlah": len(trans),
    }


def validasi_kata(naskah_teks: str, kata: list[dict],
                  whisper_words: list[dict] | None = None,
                  verbose: bool = True) -> dict:
    """Cek jumlah, monoton, durasi minimum, dan gap. Perbaiki durasi pendek."""
    jumlah_naskah = len(naskah_teks.split())
    jumlah_kata = len(kata)

    turun = []
    for i in range(1, len(kata)):
        if kata[i]["start"] < kata[i - 1]["start"] - 0.001:
            turun.append((i, kata[i - 1]["start"], kata[i]["start"]))

    pendek = []
    for i, w in enumerate(kata):
        if w["end"] - w["start"] < MIN_DURASI_KATA:
            pendek.append((i, w["end"] - w["start"]))
            w["end"] = round(w["start"] + MIN_DURASI_KATA, 3)

    gap = []
    for i in range(1, len(kata)):
        jarak = kata[i]["start"] - kata[i - 1]["end"]
        if jarak > GAP_MAKS:
            gap.append((jarak, i))
    gap.sort(reverse=True)

    if verbose:
        print(f"→ Validasi: {jumlah_kata} kata aligned, "
              f"{jumlah_naskah} kata naskah")
        if jumlah_kata != jumlah_naskah:
            print(f"  ⚠️  Jumlah kata aligned {jumlah_kata} != "
                  f"naskah {jumlah_naskah}.")
        else:
            print("  ✅ Jumlah kata aligned = naskah.")

        if turun:
            print(f"  ⚠️  Waktu tidak monoton di {len(turun)} titik: "
                  f"{turun[:5]}")
        else:
            print("  ✅ Waktu monoton naik.")

        if pendek:
            print(f"  ⚠️  {len(pendek)} kata < {MIN_DURASI_KATA:.2f} dtk; "
                  "durasi dirapikan.")
        else:
            print(f"  ✅ Semua kata >= {MIN_DURASI_KATA:.2f} dtk.")

        if gap:
            print(f"  ⚠️  {len(gap)} gap > {GAP_MAKS:.2f} dtk; "
                  "10 teratas:")
            for jarak, i in gap[:10]:
                print(f"     {jarak:.3f}s  "
                      f"{kata[i - 1]['word']} → {kata[i]['word']}")
        else:
            print(f"  ✅ Tidak ada gap > {GAP_MAKS:.2f} dtk.")

    laporan = {
        "jumlah_naskah": jumlah_naskah,
        "jumlah_kata": jumlah_kata,
        "monoton": not turun,
        "turun": turun,
        "durasi_pendek": len(pendek),
        "gap_besar": len(gap),
        "gap": gap,
        "diff": {},
    }

    if whisper_words is not None:
        jumlah_didengar = len(token_transkrip(whisper_words))
        if verbose:
            print(f"→ Diff Whisper vs naskah "
                  f"({jumlah_didengar} kata didengar):")
        laporan["diff"] = cetak_diff(naskah_teks, whisper_words)
        laporan["jumlah_didengar"] = jumlah_didengar

    return laporan


def _sids_dari_script(script: dict, jumlah_kata: int) -> list[str]:
    sids = []
    for kalimat in script["sentences"]:
        sids.extend([kalimat["sid"]] * len(kalimat["text"].split()))
    if len(sids) != jumlah_kata:
        print(f"  ⚠️  Peta SID ({len(sids)}) != kata naskah "
              f"({jumlah_kata}); kata sisa memakai SID terakhir.")
        sids = (sids + ["S01"] * jumlah_kata)[:jumlah_kata]
    return sids


def align_kata(script: dict | None = None,
               cfg: dict | None = None) -> None:
    print("→ Alignment: faster-whisper")

    if script is None:
        script = baca_script()
    if cfg is None:
        cfg = muat_jobcfg(ROOT)

    naskah_teks = " ".join(k["text"] for k in script["sentences"])
    sids = _sids_dari_script(script, len(naskah_teks.split()))

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("ERROR: pip install faster-whisper")

    # coba GPU dulu, fallback ke CPU
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
        _ = model.transcribe(str(NARASI_RAPI), language="id", word_timestamps=True)
        print("  Device: cuda")
    except Exception:
        print("  Device: cpu (cuda tidak tersedia)")
        model = WhisperModel("small", device="cpu", compute_type="int8")

    segments, _ = model.transcribe(
        str(NARASI_RAPI),
        language="id",
        word_timestamps=True,
        vad_filter=False,
    )

    whisper = []
    for seg in segments:
        for w in seg.words:
            kata = w.word.strip()
            if kata:
                whisper.append({
                    "word": kata,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                })

    aligned = selaraskan(naskah_teks, whisper, sids=sids)
    laporan = validasi_kata(naskah_teks, aligned, whisper_words=whisper)

    kata_keluar = []
    for w in aligned:
        kata_keluar.append({
            "sid": w.get("sid", "S01"),
            "word": w["word"],
            "start": round(w["start"], 3),
            "end": round(w["end"], 3),
        })

    # Gabung kata per SID untuk rentang kalimat.
    kalimat_keluar = []
    for kalimat in script["sentences"]:
        sid = kalimat["sid"]
        anggota = [w for w in kata_keluar if w["sid"] == sid]
        if anggota:
            start = anggota[0]["start"]
            end = anggota[-1]["end"]
        else:
            start = kalimat_keluar[-1]["end"] if kalimat_keluar else 0.0
            end = start
        kalimat_keluar.append({
            "sid": sid,
            "text": kalimat["text"],
            "start": start,
            "end": end,
        })

    durasi = durasi_audio(NARASI_RAPI)
    data = {
        "dur": round(durasi, 3),
        "offset": cfg["OFFSET"],
        "tail": cfg["TAIL"],
        "sentences": kalimat_keluar,
        "words": kata_keluar,
    }
    WORDS_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"  {len(kata_keluar)} kata, {len(kalimat_keluar)} kalimat "
          f"→ {WORDS_JSON}")
    print(f"  Durasi audio: {durasi:.3f} dtk")

    if kata_keluar:
        selisih = durasi - kata_keluar[-1]["end"]
        # Audio biasanya punya ekor silence; itu wajar. Yang berbahaya kalau
        # kata terakhir "melewati" durasi audio (selisih negatif).
        if selisih < -0.3 or selisih > 0.8:
            print(f"  ⚠️  Selisih {selisih:+.2f}s — cek hasil alignment manual.")
        else:
            print(f"  ✅ Alignment cocok (ekor audio {selisih:.2f}s)")

    if laporan["monoton"] and not laporan["durasi_pendek"]:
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

    script = baca_script()
    teks_ucap = terapkan_ejaan(script["text"])
    if not args.no_script_json:
        tulis_script_json(script, teks_ucap)

    if args.script_only:
        print("✅ script.json selesai (narasi/words.json tidak disentuh).")
        return

    prep = audio_prep_aktif()
    kfg = muat_jobcfg(ROOT)
    target = kfg["TARGET_DUR"]

    if not args.skip_tts:
        if args.engine == "edge":
            tts_edge(teks_ucap)
        elif args.engine == "google":
            tts_google(teks_ucap)
        elif args.engine == "openrouter":
            tts_openrouter(
                teks_ucap,
                model=args.openrouter_model,
                voice=args.openrouter_voice,
                key_path=Path(args.openrouter_key),
                language=args.openrouter_language,
            )
        else:
            tts_piper(teks_ucap, args.piper_model)

        rapikan_jeda(prep=prep)
    else:
        if not NARASI_RAPI.exists():
            if NARASI.exists():
                rapikan_jeda(prep=prep)
            else:
                sys.exit("ERROR: --skip-tts tapi narasi belum ada.")

    if prep:
        vo_prep(target=target)

    align_kata(script, cfg=kfg)

    print("")
    print("✅ Tahap audio selesai.")
    print("")
    print("Langkah berikutnya:")
    print("  .venv/bin/python scripts/05_build_overlay.py")


if __name__ == "__main__":
    main()
