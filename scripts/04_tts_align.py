#!/usr/bin/env python3
"""
04_tts_align.py — generate narasi TTS + timestamp per kata.

Pakai:
    cd production/<judul>
    python ../../scripts/04_tts_align.py                       # edge-tts
    python ../../scripts/04_tts_align.py --engine openrouter   # OpenRouter
    python ../../scripts/04_tts_align.py --engine google       # Google Cloud
    python ../../scripts/04_tts_align.py --engine piper        # Piper offline

OpenRouter:
    API key dibaca dari OPENROUTER_API_KEY, atau file tts/openrouter/api-key.
    Model default: heygen/heygen-voice-1-turbo
    Voice: nadine, tabitha, bram, gareth, noelle, meredith, sabrina,
           lucian, weston, vincent

Output:
    04-audio/narasi.wav
    04-audio/narasi-rapi.wav    (jeda dipangkas)
    04-audio/words.json         ([{word, start, end}, ...])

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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import REPO_ROOT, production_root  # noqa: E402

ROOT = production_root()
AUDIO_DIR = ROOT / "04-audio"
NASKAH = ROOT / "01-riset" / "naskah.txt"
EJAAN_FILE = ROOT / "01-riset" / "ejaan.json"
OPENROUTER_KEY = REPO_ROOT / "tts" / "openrouter" / "api-key"

NARASI = AUDIO_DIR / "narasi.wav"
NARASI_RAPI = AUDIO_DIR / "narasi-rapi.wav"
WORDS_JSON = AUDIO_DIR / "words.json"

OPENROUTER_DEFAULT_MODEL = "heygen/heygen-voice-1-turbo"
OPENROUTER_DEFAULT_VOICE = "bram"


# ------------------------------------------------------------
# 1. Naskah & ejaan
# ------------------------------------------------------------
def baca_naskah() -> str:
    if not NASKAH.exists():
        sys.exit(f"ERROR: {NASKAH} tidak ada. Tulis naskah 95-130 kata dulu.")

    teks = NASKAH.read_text(encoding="utf-8").strip()
    jumlah_kata = len(teks.split())

    print(f"→ Naskah: {jumlah_kata} kata")
    if jumlah_kata < 80:
        print("  ⚠️  Kurang dari 80 kata — mungkin terlalu pendek.")
    elif jumlah_kata > 180:
        print("  ⚠️  Lebih dari 180 kata — mungkin terlalu panjang.")
    else:
        print("  ℹ️  Target 40 dtk: 95–130 kata; 60 dtk: 120–160 kata.")
        print("      Durasi final tetap ditentukan oleh audio, bukan hitungan kata.")

    return teks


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
            "--rate", "+5%",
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
            speaking_rate=1.05,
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
# 3. Rapikan jeda
# ------------------------------------------------------------
def rapikan_jeda() -> None:
    print("→ Pangkas jeda > 0.4s (sisakan 0.15s)")

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(NARASI),
            "-af",
            "silenceremove=stop_periods=-1:stop_duration=0.4"
            ":stop_threshold=-35dB:stop_silence=0.15",
            str(NARASI_RAPI),
        ],
        check=True,
    )

    durasi = float(
        subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "csv=p=0",
                str(NARASI_RAPI),
            ],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    )
    print(f"  Durasi final: {durasi:.2f} detik")


# ------------------------------------------------------------
# 4. Alignment per kata
# ------------------------------------------------------------
def align_kata() -> None:
    print("→ Alignment: faster-whisper")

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

    words = []
    for seg in segments:
        for w in seg.words:
            kata = w.word.strip()
            if kata:
                words.append({
                    "word": kata,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                })

    WORDS_JSON.write_text(
        json.dumps(words, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"  {len(words)} kata → {WORDS_JSON}")

    # verifikasi
    if words:
        akhir_kata = words[-1]["end"]
        durasi_audio = float(
            subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "csv=p=0",
                    str(NARASI_RAPI),
                ],
                capture_output=True, text=True, check=True,
            ).stdout.strip()
        )
        selisih = durasi_audio - akhir_kata
        # Audio biasanya punya ekor silence; itu wajar. Yang berbahaya kalau
        # kata terakhir "melewati" durasi audio (selisih negatif).
        if selisih < -0.3 or selisih > 0.8:
            print(f"  ⚠️  Selisih {selisih:+.2f}s — cek hasil alignment manual.")
        else:
            print(f"  ✅ Alignment cocok (ekor audio {selisih:.2f}s)")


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
    args = parser.parse_args()

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    if not args.skip_tts:
        teks = baca_naskah()
        teks_ucap = terapkan_ejaan(teks)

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

        rapikan_jeda()
    else:
        if not NARASI_RAPI.exists():
            if NARASI.exists():
                rapikan_jeda()
            else:
                sys.exit("ERROR: --skip-tts tapi narasi belum ada.")

    align_kata()

    print("")
    print("✅ Tahap audio selesai.")
    print("")
    print("Langkah berikutnya:")
    print("  .venv/bin/python scripts/05_build_overlay.py")


if __name__ == "__main__":
    main()
