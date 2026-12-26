#!/usr/bin/env python3
"""
04_tts_align.py — generate TTS narration + per-word timestamps.

Usage:
    cd production/<slug>
    python ../../scripts/04_tts_align.py

    TTS settings come from `.env` at the repo root (copied from
    `.env.example`); there are no TTS CLI flags:
        TTS_ENGINE=openrouter      # openrouter | edge | google | piper
        OPENROUTER_API_KEY=...     # required for TTS_ENGINE=openrouter
        OPENROUTER_MODEL=fish-audio/s3-pro:free
        OPENROUTER_VOICE=248cf6d6ff744c2ba09d379de5c118ae
        OPENROUTER_LANGUAGE=id
        OPENROUTER_REFERENCE_AUDIO=   # optional clone sample, sibling .txt
        PIPER_MODEL=id_ID-voice.onnx
        GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json

Narration format (01-research/narration.txt):
    S01|Coba dekatkan mata ke layar.
    S02|Titiknya cuma merah, hijau, biru.

    One line = one sentence, prefix S01|, S02|, ... optional. Without a
    prefix, the text is split per sentence (. ? !) and IDs are generated
    automatically. Comment lines starting with # are ignored. Paragraphs
    without IDs are also supported (split per sentence).

    `narration.txt` is the single source. A line may carry inline delivery
    tags, e.g. "[serious] ... [pause] ...". The tags are sent only to
    OpenRouter models that support them (HeyGen heygen/... and Fish Audio
    fish-audio/...); alignment, words.json, captions, labels, and script.json
    use the same text with the tags removed. Other engines/models strip them
    with a warning. Tags are inline (no [/tag] closing form), lowercase
    English, and need a space after the tag.

    The IDs and clean sentence text are written to 04-audio/script.json:
        {"sentences": [{"sid": "S01", "text": "..."}], "text": "..."}
    ``text`` is the joined clean narration without IDs or tags; the TTS
    request may additionally pass through spelling.json. Use
    --no-script-json to skip it.
    Use --script-only to write only script.json from the narration (e.g. a
    production whose words.json is already approved); the narration and
    words.json are left untouched.

Output:
    04-audio/narration.wav
    04-audio/narration-clean.wav    (pauses trimmed)
    04-audio/script.json        (sentences + SID)
    04-audio/words.json         schema:
        {
          "dur": 59.999, "offset": 0.0, "tail": 0.4,
          "sentences": [{"sid": "S01", "text": "...", "start": 0.0, "end": 3.2}],
          "words": [{"sid": "S01", "word": "Coba", "start": 0.0, "end": 0.48}]
        }

    Before overwriting, existing narration.wav / narration-clean.wav are
    renamed to narration.backup-N.wav / narration-clean.backup-N.wav.
    N increments; an existing backup is never overwritten.

Environment:
    TARGET_DUR   target narration duration in seconds (default 60)
    AUDIO_PREP   active by default (1): trim pauses to 0.12/0.30 s, atempo
                 max 1.10x only when the clean audio is above 75 s, then
                 one-pass loudnorm to -16 LUFS. Set AUDIO_PREP=0/false/no/off
                 to disable prep: trim pauses to 0.15/0.4 without
                 atempo/loudnorm. If it is still >90 s after prep, the script
                 stops and asks the human to trim the narration — the tempo is
                 not forced.
    OFFSET       offset metadata in words.json (default 0.0)
    TAIL         tail metadata in words.json (default 0.4)

    AUDIO_PREP/TARGET_DUR/OFFSET/TAIL are read from job.env through
    `scripts/jobcfg.py`; the environment wins over the file. `run.py` passes
    the merged job.env values to the stage script environment, so running the
    script directly and through `run.py` uses the same numbers. The defaults
    above apply only when job.env does not exist.

    Loudness note: this prep is one pass. Stage 8 finalization is still two
    passes (see scripts/06_finalize.sh); do not treat one pass here as
    equivalent to final QA.

OpenRouter:
    The API key is read only from OPENROUTER_API_KEY in `.env`.
    Default model: fish-audio/s3-pro:free (OPENROUTER_MODEL)
    Default voice: Toren, Indonesian
           (OPENROUTER_VOICE=248cf6d6ff744c2ba09d379de5c118ae)
    Spoken text is normalized with zyphra-textnorm (locale id) before the
    request. HeyGen (heygen/...) and Fish Audio S3 Pro (fish-audio/...) accept
    inline tags; HeyGen voices: nadine, tabitha, bram, gareth, noelle,
    meredith, sabrina, lucian, weston, vincent.
    Set OPENROUTER_REFERENCE_AUDIO (path relative to the repo root) for
    stateless voice cloning; the transcript is read from <audio>.txt and
    sent with the audio as input_references instead of OPENROUTER_VOICE.

Requires:
    pip install faster-whisper
    pip install edge-tts            (when TTS_ENGINE=edge)
    pip install google-cloud-texttospeech  (when TTS_ENGINE=google)
"""

import argparse
import base64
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
from envfile import tts_config, VALID_TTS_ENGINES  # noqa: E402
from duration_contract import (  # noqa: E402
    ATEMPO_MAX, ATEMPO_TRIGGER_DUR, DUR_LONG_MAX, DUR_NORMAL_MAX,
    DUR_WARN_MAX,
)
from jobcfg import load as load_jobcfg  # noqa: E402
from narration_tags import (  # noqa: E402
    TAG_RE, extract_tags, strip_tags, validate_tags,
)

ROOT = production_root()
AUDIO_DIR = ROOT / "04-audio"
NARRATION_TEXT = ROOT / "01-research" / "narration.txt"
SPELLING_FILE = ROOT / "01-research" / "spelling.json"

NARRATION = AUDIO_DIR / "narration.wav"
NARRATION_CLEAN = AUDIO_DIR / "narration-clean.wav"
SCRIPT_JSON = AUDIO_DIR / "script.json"
WORDS_JSON = AUDIO_DIR / "words.json"

LIMIT_HARD_DUR = DUR_LONG_MAX
MIN_DURATION_WORD = 0.04
GAP_MAX = 0.12

# Narration word-count contract (AGENTS.md). The duration bands live in
# `duration_contract.py`. The warnings below are information for the human
# only; the script does not stop TTS over word count.
TARGET_WORD_MIN = 150
TARGET_WORD_MAX = 158
LIMIT_HARD_WORD = 165

# Pace 154 WPM measured on a 150-word sample narration: 58.34 s. If it is too
# fast after Gate 1, drop to +10% and measure again; do not add a take. A
# natural-pace take in the 60-75 s band is not sped up; see duration_contract.py.
EDGE_RATE = "+15%"
GOOGLE_SPEAKING_RATE = 1.15

# Terms Whisper reasonably joins/splits. A word difference from these only
# counts as INFO, not a failure.
ALLOWLIST_JOIN = {
    "1920×1080×3", "full hd", "cmyk", "rgb", "nm", "khz", "dbtp", "lufs",
}

# Indonesian abbreviations (the narration is written in Bahasa Indonesia).
ABBREVIATIONS = {
    "dll", "dsb", "dst", "dkk", "no", "nomor", "hlm", "hal", "vol", "th",
    "jl", "prof", "dr", "drs", "ir", "a.n", "u.p", "s.d", "d.a", "d.h",
}

PREFIX_SENTENCE = re.compile(r"^\s*(S\d{1,3})\s*\|\s*(.*)$")


# ------------------------------------------------------------
# 1. Narration & spelling
# ------------------------------------------------------------
def split_sentences(text: str) -> list[str]:
    """Split text at . ? ! followed by a space/end, except abbreviations."""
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
                if word.rstrip(".") in ABBREVIATIONS:
                    continue
        cut = text[start_2:end_2].strip()
        if cut:
            result.append(cut)
        start_2 = end_2

    remaining = text[start_2:].strip()
    if remaining:
        result.append(remaining)
    return result


def parse_narration(text: str, source: Path | None = None) -> list[dict]:
    """Return [{"sid", "text"}] from prefixed narration or paragraphs w/o ID."""
    source = Path(source) if source is not None else NARRATION_TEXT
    line = [
        b.strip() for b in text.splitlines()
        if b.strip() and not b.strip().startswith("#")
    ]
    if not line:
        sys.exit(f"ERROR: {source} is empty.")

    berprefix = [bool(PREFIX_SENTENCE.match(b)) for b in line]
    sentence = []

    if all(berprefix):
        for b in line:
            m = PREFIX_SENTENCE.match(b)
            number = int(m.group(1)[1:])
            sid = f"S{number:02d}"
            content = m.group(2).strip()
            if not content:
                sys.exit(f"ERROR: sentence {sid} is empty in {source}.")
            sentence.append({"sid": sid, "text": content})
    elif any(berprefix):
        sys.exit(
            f"ERROR: {source} mixes ID lines and lines without IDs.\n"
            "Use S01|... for every line, or no IDs at all."
        )
    else:
        join = " ".join(line)
        for i, content in enumerate(split_sentences(join), start=1):
            sentence.append({"sid": f"S{i:02d}", "text": content})

    if not sentence:
        sys.exit(f"ERROR: no readable sentences in {source}.")

    sids = [k["sid"] for k in sentence]
    if len(set(sids)) != len(sids):
        sys.exit(f"ERROR: duplicate SIDs in {source}: {sids}")

    return sentence


def word_count_message(count: int) -> tuple[str, str]:
    """Level + narration word-count message; intentionally non-fatal.

    Contract: target 150–158 words, hard fail >165. The duration bands live in
    `duration_contract.py`. The human decides; the script only gives a
    warning/information.
    """
    if count < TARGET_WORD_MIN:
        return (
            "warn",
            f"{count} words — below target {TARGET_WORD_MIN}–"
            f"{TARGET_WORD_MAX} words.",
        )
    if count > LIMIT_HARD_WORD:
        return (
            "warn",
            f"{count} words — above the hard fail of {LIMIT_HARD_WORD} words; "
            "do not continue without human approval.",
        )
    if count > TARGET_WORD_MAX:
        return (
            "info",
            f"{count} words — above target {TARGET_WORD_MIN}–"
            f"{TARGET_WORD_MAX} words, still below the hard fail "
            f"{LIMIT_HARD_WORD}.",
        )
    return (
        "info",
        f"{count} words — within target {TARGET_WORD_MIN}–"
        f"{TARGET_WORD_MAX} words.",
    )


def clean_sentences(sentences: list[dict]) -> list[dict]:
    """Drop inline TTS tags from each sentence for non-TTS consumers."""
    return [
        {"sid": s["sid"], "text": strip_tags(s["text"])}
        for s in sentences
    ]


def read_script(path: Path | None = None) -> dict:
    """Read narration.txt and return clean text plus tag-only TTS text.

    The returned `sentences` and `text` are clean and safe for words.json,
    captions, labels, and script.json. `tts_text` is the same narration with
    inline tags preserved; only the TTS request should use it.
    """
    path = Path(path) if path is not None else NARRATION_TEXT
    if not path.exists():
        sys.exit(
            f"ERROR: {path} is missing. Write the 150-158 word "
            "narration first."
        )

    raw = path.read_text(encoding="utf-8")
    tagged = parse_narration(raw, path)
    errors = validate_tags(raw)
    if errors:
        sys.exit(
            f"ERROR: {path} has invalid inline TTS tags:\n  - "
            + "\n  - ".join(errors)
        )

    sentence = clean_sentences(tagged)
    text = " ".join(k["text"] for k in sentence)
    tts_text = " ".join(k["text"] for k in tagged)
    tags = extract_tags(raw)
    word_count = len(text.split())

    tag_note = f", {len(tags)} inline tags" if tags else ""
    print(
        f"→ Narration: {word_count} words, {len(sentence)} sentences"
        f"{tag_note}"
    )
    for k in sentence:
        if len(split_sentences(k["text"])) > 1:
            print(f"  ⚠️  {k['sid']} holds more than one sentence; "
                  "split it into its own line if you want separate cues.")
    level, message = word_count_message(word_count)
    icon = "⚠️" if level == "warn" else "i️"
    print(f"  {icon}  {message}")

    return {
        "sentences": sentence,
        "text": text,
        "tts_text": tts_text,
        "tags": len(tags),
    }


def write_script_json(script: dict) -> None:
    data = {
        "sentences": script["sentences"],
        "text": script["text"],
    }
    SCRIPT_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"→ Script: {len(script['sentences'])} sentences → {SCRIPT_JSON}")


def apply_spelling(text: str) -> str:
    """Replace terms the TTS often misreads, outside inline tags."""
    if not SPELLING_FILE.exists():
        return text

    mapping = json.loads(SPELLING_FILE.read_text(encoding="utf-8"))
    # Split on tags so a spelling entry can never rewrite `[pause]` or a
    # delivery tag. Even indexes are spoken text; odd indexes are tags.
    parts = re.split(f"({TAG_RE.pattern})", text)
    for i in range(0, len(parts), 2):
        for written, spoken in mapping.items():
            # case-insensitive, whole-word
            parts[i] = re.sub(
                rf"\b{re.escape(written)}\b",
                spoken,
                parts[i],
                flags=re.IGNORECASE,
            )
    text = "".join(parts)

    print(f"→ Spelling: {len(mapping)} terms replaced")
    return text


def _normalize_segment(segment: str, language: str) -> str:
    import zyphra_textnorm

    lead = segment[:len(segment) - len(segment.lstrip())]
    trail = segment[len(segment.rstrip()):] if segment.strip() else ""
    core = segment.strip()
    if not core:
        return segment
    # Fish S3 Pro says "et" for @ and "min" for " - "; fix the email and
    # dash before the normalizer expands the rest to spoken Indonesian.
    core = re.sub(r"(?<=\w)@(?=\w)", " at ", core)
    core = zyphra_textnorm.normalize(core, language)
    core = re.sub(r"\s+", " ", core)
    core = core.replace(" - ", ", ")
    core = re.sub(r"\s+([,.;:!?])", r"\1", core)
    return lead + core + trail


def normalize_tts_text(text: str, language: str = "id") -> str:
    """Spoken-form normalization (zyphra-textnorm) with inline tags kept."""
    try:
        import zyphra_textnorm  # noqa: F401
    except ImportError:
        sys.exit("ERROR: pip install zyphra-textnorm (see requirements.txt)")

    parts = re.split(f"({TAG_RE.pattern})", text)
    for i in range(0, len(parts), 2):
        parts[i] = _normalize_segment(parts[i], language)
    return "".join(parts)


def inline_tags_supported(engine: str, model: str) -> bool:
    """True when the TTS model accepts inline [bracket] delivery tags."""
    if engine != "openrouter":
        return False
    name = (model or "").lower()
    return name.startswith("heygen/") or name.startswith("fish-audio/")


# ------------------------------------------------------------
# 1b. Audio backup
# ------------------------------------------------------------
def backup_number(paths: list[Path]) -> int:
    """Next free .backup-N number, shared by all given audio files."""
    used: set[int] = set()
    for path in paths:
        pattern = re.compile(
            rf"^{re.escape(path.stem)}\.backup-(\d+){re.escape(path.suffix)}$"
        )
        for candidate in path.parent.iterdir():
            match = pattern.match(candidate.name)
            if match and candidate.is_file():
                used.add(int(match.group(1)))
    return max(used, default=0) + 1


def backup_audio(paths: list[Path]) -> list[Path]:
    """Rename existing audio files to <stem>.backup-N<ext> before a rewrite.

    Files do not overwrite an existing backup: N is one higher than every
    backup number already used by the given paths, so a raw/clean pair from
    the same take shares the same suffix.
    """
    existing = [path for path in paths if path.is_file()]
    if not existing:
        return []

    number = backup_number(paths)
    backups: list[Path] = []
    for path in existing:
        target = path.with_name(f"{path.stem}.backup-{number}{path.suffix}")
        path.rename(target)
        print(f"→ Backup: {path.name} → {target.name}")
        backups.append(target)
    return backups


# ------------------------------------------------------------
# 2. TTS
# ------------------------------------------------------------
def tts_edge(text: str) -> None:
    """edge-tts — free, needs internet."""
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

    # convert to 48 kHz mono wav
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


def _read_key_openrouter(cfg: dict) -> str:
    """The OpenRouter key from `.env`, or a clear error before any request."""
    key = cfg.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key

    sys.exit(
        "ERROR: OPENROUTER_API_KEY is empty.\n"
        "Set it in .env (copy .env.example to .env), or set "
        "TTS_ENGINE=edge in .env for the free fallback."
    )


MAX_REFERENCE_AUDIO_BYTES = 15 * 1024 * 1024  # OpenRouter decoded limit


def load_reference_audio(ref: str, root: Path = REPO_ROOT) -> list[dict] | None:
    """OpenRouter input_references parts for stateless voice cloning."""
    value = (ref or "").strip()
    if not value:
        return None
    audio_path = Path(value).expanduser()
    if not audio_path.is_absolute():
        audio_path = Path(root) / audio_path
    if not audio_path.is_file():
        sys.exit(f"ERROR: OPENROUTER_REFERENCE_AUDIO not found: {audio_path}")
    raw = audio_path.read_bytes()
    if not raw:
        sys.exit(f"ERROR: OPENROUTER_REFERENCE_AUDIO is empty: {audio_path}")
    if len(raw) > MAX_REFERENCE_AUDIO_BYTES:
        sys.exit(
            f"ERROR: OPENROUTER_REFERENCE_AUDIO is {len(raw)} bytes; "
            f"the limit is {MAX_REFERENCE_AUDIO_BYTES} bytes."
        )
    transcript_path = audio_path.with_suffix(".txt")
    if not transcript_path.is_file():
        sys.exit(
            f"ERROR: voice reference transcript not found: {transcript_path}\n"
            "Put the exact sample transcript in <audio>.txt."
        )
    transcript = transcript_path.read_text(encoding="utf-8-sig").strip()
    if not transcript:
        sys.exit(f"ERROR: voice reference transcript is empty: {transcript_path}")

    suffix = audio_path.suffix.lower().lstrip(".")
    mime = {
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
        "ogg": "audio/ogg",
        "opus": "audio/ogg",
        "flac": "audio/flac",
    }.get(suffix, "application/octet-stream")
    data = base64.b64encode(raw).decode("ascii")
    audio = {"data": f"data:{mime};base64,{data}"}
    return [
        {"type": "input_audio", "input_audio": audio},
        {"type": "text", "text": transcript},
    ]


def openrouter_payload(text: str, model: str, voice: str, cfg: dict,
                       language: str | None = None) -> dict:
    """Build the /audio/speech body; reference audio replaces voice."""
    is_heygen = model.lower().startswith("heygen/")
    payload = {
        "model": model,
        "input": text,
        # HeyGen only returns PCM; Fish S3 Pro returns mp3 like the test run.
        "response_format": "pcm" if is_heygen else "mp3",
    }
    reference = load_reference_audio(cfg.get("OPENROUTER_REFERENCE_AUDIO", ""))
    if reference:
        payload["input_references"] = reference
    else:
        payload["voice"] = voice
    if is_heygen and language:
        payload["provider"] = {"options": {"heygen": {"language": language}}}
    return payload


def tts_openrouter(text: str, model: str, voice: str, cfg: dict,
                   language: str | None = None) -> None:
    """OpenRouter /api/v1/audio/speech — default Fish Audio S3 Pro (free)."""
    reference = cfg.get("OPENROUTER_REFERENCE_AUDIO", "").strip()
    source = f"cloned from {reference}" if reference else f"voice={voice}"
    print(f"→ TTS: OpenRouter ({model}, {source})")
    key = _read_key_openrouter(cfg)
    payload = openrouter_payload(text, model, voice, cfg, language)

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
                print(f"  The daily free limit is used up. Reset: "
                      f"{when_local:%d %b %H:%M} local time.")
            print("  Wait for the reset, or edit OPENROUTER_MODEL in .env "
                  "to use a paid model.")
        sys.exit(f"ERROR: OpenRouter HTTP {err.code}: {detail[:800]}")
    except urllib.error.URLError as err:
        sys.exit(f"ERROR: cannot reach OpenRouter: {err.reason}")

    if not audio:
        sys.exit("ERROR: OpenRouter returned empty audio.")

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
    """Google Cloud TTS — most natural, paid."""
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
    """Piper — offline, free."""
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
# 3. Trim pauses + audio prep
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
    print(f"→ Trim pauses > {stop_duration:.2f}s "
          f"(keep {stop_silence:.2f}s)")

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

    print(f"  Final duration: {audio_duration(NARRATION_CLEAN):.2f} seconds")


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
    """One-pass loudnorm for narration prep (the final master stays two-pass)."""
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
    """True when one AUDIO_PREP value means enabled.

    Pure string handling, no environment/job.env read: easy to test. An
    empty/None value counts as the default (enabled); only 0/false/no/off
    disable it.
    """
    text = "" if value is None else str(value).strip().lower()
    return text not in VALUE_PREP_OFF


def audio_prep_enabled(value: str | None = None) -> bool:
    """Effective AUDIO_PREP; without an explicit value, read job.env via jobcfg.

    The environment still wins over job.env because `jobcfg.load()` reads the
    environment first. The default (job.env does not set AUDIO_PREP) is
    enabled. If jobcfg fails, do not fail TTS just for the prep switch: use
    the default (enabled) with a clear message.
    """
    if value is not None:
        return prep_enabled(value)
    try:
        value_job = load_jobcfg(ROOT).get("AUDIO_PREP", "1")
    except (Exception, SystemExit) as exc:
        print(f"⚠️  jobcfg failed to read AUDIO_PREP ({exc}); "
              "using the default (1).", file=sys.stderr)
        return True
    return prep_enabled(value_job)


def atempo_factor(duration: float, target: float) -> float:
    """At most ATEMPO_MAX; 1.0 when already within the target."""
    if duration <= target:
        return 1.0
    return min(ATEMPO_MAX, duration / target)


def rescue_atempo_factor(duration: float) -> float:
    """Atempo only for audio above the 75 s warn ceiling."""
    return atempo_factor(duration, ATEMPO_TRIGGER_DUR)


def vo_prep(target: float) -> None:
    """Atempo rescue (max 1.10x, only >75 s) + one-pass loudnorm."""
    if target <= 0:
        sys.exit(f"ERROR: TARGET_DUR={target} must be greater than 0.")

    dur_start = audio_duration(NARRATION_CLEAN)
    faktor = rescue_atempo_factor(dur_start)

    if faktor > 1.001:
        print(f"→ Audio prep: {dur_start:.2f}s > "
              f"{ATEMPO_TRIGGER_DUR:.0f}s warn ceiling, "
              f"atempo {faktor:.3f}x")
        atempo(NARRATION_CLEAN, faktor)
    else:
        faktor = 1.0

    dur_end = audio_duration(NARRATION_CLEAN)
    normalize_loudness(NARRATION_CLEAN)

    print("→ Audio prep summary")
    print(f"  Start duration : {dur_start:.2f} s")
    print(f"  Atempo factor  : {faktor:.3f}x")
    print(f"  Final duration : {dur_end:.2f} s")
    print(f"  Target         : {target:.2f} s (normal)")
    print(f"  Atempo trigger : {ATEMPO_TRIGGER_DUR:.2f} s")
    print("  Loudness       : -16.0 LUFS (one pass)")

    if dur_end > LIMIT_HARD_DUR:
        sys.exit(
            f"ERROR: the narration is still {dur_end:.2f} s after prep "
            f"(hard limit {LIMIT_HARD_DUR:.0f} s).\n"
            "Ask the human to trim the narration; do not force the tempo."
        )

    if dur_end > DUR_WARN_MAX:
        print(f"  Verdict        : ⚠️  {dur_end:.2f} s is in the "
              f"{DUR_WARN_MAX:.0f}-{LIMIT_HARD_DUR:.0f} s long band; "
              "explicit human approval is required.")
    elif dur_end > DUR_NORMAL_MAX:
        print(f"  Verdict        : ⚠️  {dur_end:.2f} s is in the "
              f"{DUR_NORMAL_MAX:.0f}-{DUR_WARN_MAX:.0f} s warn band; "
              "natural pace, human pace check at Gate 1.")
    elif dur_end > target:
        print(f"  Verdict        : ⚠️  {dur_end - target:+.2f} s above "
              f"the {target:.2f} s target, still inside the normal ceiling.")
    else:
        print("  Verdict        : ✅ within target")


# ------------------------------------------------------------
# 4. Per-word alignment
# ------------------------------------------------------------
def _key_allow(word: str) -> str:
    return word.casefold().strip(".,;:!?()[]\"'")


def _block_allow(tokens: list[str]) -> bool:
    """True when the whole word block is an allowlist term."""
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
               limit: int = 20) -> dict:
    """Compare narration words vs Whisper (after normalization)."""
    original = narration_text.split()
    trans = transcript_tokens(whisper_words)
    a = [normalize(w) for w in original]
    b = [normalize(w["word"]) for w in trans]
    sm = SequenceMatcher(None, a, b, autojunk=False)

    allowed = 0
    not_allowed = 0
    printed = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        block_narration = original[i1:i2]
        block_whisper = [w["word"] for w in trans[j1:j2]]
        if _block_allow(block_narration):
            allowed += 1
            continue
        not_allowed += 1
        if printed < limit:
            printed += 1
            print(f"  {tag:9} narration={block_narration!r} "
                  f"whisper={block_whisper!r}")

    diff = len(original) - len(trans)
    if not_allowed == 0 and diff:
        print(f"  i️  A difference of {diff:+d} words is explained by the "
              "allowlist (numbers/acronyms); not a failure.")
    elif not_allowed == 0 and allowed:
        print(f"  ℹ️  {allowed} differences are only allowlist terms "
              "(numbers/acronyms).")
    elif not_allowed:
        print(f"  ⚠️  {not_allowed} word blocks do not match "
              f"(showing at most {limit}).")

    return {
        "allowed": allowed,
        "not_allowed": not_allowed,
        "transcript_count": len(trans),
    }


def validate_words(narration_text: str, word: list[dict],
                  whisper_words: list[dict] | None = None,
                  verbose: bool = True) -> dict:
    """Check count, monotonic time, minimum duration, and gaps. Fix short ones."""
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
        print(f"→ Validation: {word_count} aligned words, "
              f"{count_narration} narration words")
        if word_count != count_narration:
            print(f"  ⚠️  Aligned word count {word_count} != "
                  f"narration {count_narration}.")
        else:
            print("  ✅ Aligned word count = narration.")

        if down:
            print(f"  ⚠️  Time is not monotonic at {len(down)} points: "
                  f"{down[:5]}")
        else:
            print("  ✅ Time increases monotonically.")

        if short:
            print(f"  ⚠️  {len(short)} words < {MIN_DURATION_WORD:.2f} s; "
                  "durations were fixed.")
        else:
            print(f"  ✅ Every word >= {MIN_DURATION_WORD:.2f} s.")

        if gap:
            print(f"  ⚠️  {len(gap)} gaps > {GAP_MAX:.2f} s; "
                  "top 10:")
            for distance, i in gap[:10]:
                print(f"     {distance:.3f}s  "
                      f"{word[i - 1]['word']} → {word[i]['word']}")
        else:
            print(f"  ✅ No gaps > {GAP_MAX:.2f} s.")

    report = {
        "narration_count": count_narration,
        "word_count": word_count,
        "monotonic": not down,
        "going_backwards": down,
        "short_duration": len(short),
        "large_gap": len(gap),
        "gap": gap,
        "diff": {},
    }

    if whisper_words is not None:
        count_didengar = len(transcript_tokens(whisper_words))
        if verbose:
            print(f"→ Whisper vs narration diff "
                  f"({count_didengar} words heard):")
        report["diff"] = print_diff(narration_text, whisper_words)
        report["heard_count"] = count_didengar

    return report


def _sids_from_script(script: dict, word_count: int) -> list[str]:
    sids = []
    for sentence in script["sentences"]:
        sids.extend([sentence["sid"]] * len(sentence["text"].split()))
    if len(sids) != word_count:
        print(f"  ⚠️  SID map ({len(sids)}) != narration words "
              f"({word_count}); the leftover words use the last SID.")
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

    # try the GPU first, fall back to CPU
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
        _ = model.transcribe(str(NARRATION_CLEAN), language="id", word_timestamps=True)
        print("  Device: cuda")
    except Exception:
        print("  Device: cpu (cuda is not available)")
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

    # Join words per SID for the sentence ranges.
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

    print(f"  {len(word_out)} words, {len(sentence_out)} sentences "
          f"→ {WORDS_JSON}")
    print(f"  Audio duration: {duration:.3f} s")

    if word_out:
        diff = duration - word_out[-1]["end"]
        # Audio usually has a silence tail; that is normal. What is dangerous
        # is the last word "passing" the audio duration (negative difference).
        if diff < -0.3 or diff > 0.8:
            print(f"  ⚠️  Difference {diff:+.2f}s — check the alignment by hand.")
        else:
            print(f"  ✅ Alignment matches (audio tail {diff:.2f}s)")

    if report["monotonic"] and not report["short_duration"]:
        print("  ✅ Alignment validation passed.")
    else:
        print("  ⚠️  Alignment validation passed with warnings; "
              "a human still needs to hear the narration.")


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------
def main():
    cfg = tts_config(REPO_ROOT)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--production", metavar="DIR",
        help="Production folder (default: MGP_PRODUCTION or the active folder)",
    )
    parser.add_argument(
        "--skip-tts", action="store_true",
        help="Skip TTS, only realign (when the narration already exists)",
    )
    parser.add_argument(
        "--no-script-json", action="store_true",
        help="Do not write 04-audio/script.json",
    )
    parser.add_argument(
        "--script-only", action="store_true",
        help="Only write 04-audio/script.json from the narration, then exit. "
             "Does not touch the narration/words.json.",
    )
    args = parser.parse_args()

    if args.script_only and args.no_script_json:
        parser.error("--script-only and --no-script-json cannot be combined")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    script = read_script()
    tts_text = script["tts_text"]
    engine = cfg["TTS_ENGINE"]
    heygen_model = (
        engine == "openrouter"
        and cfg["OPENROUTER_MODEL"].lower().startswith("heygen/")
    )
    if script["tags"] and not inline_tags_supported(
        engine, cfg["OPENROUTER_MODEL"]
    ):
        print("⚠️  Inline TTS tags are not supported by this model; stripped "
              f"for TTS_ENGINE={engine}, "
              f"model={cfg['OPENROUTER_MODEL']}.")
        tts_text = strip_tags(tts_text)
    text_ucap = apply_spelling(tts_text)
    if engine == "openrouter" and not args.skip_tts:
        text_ucap = normalize_tts_text(text_ucap)
        print("→ Normalize: zyphra-textnorm (id)")
    if not args.no_script_json:
        write_script_json(script)

    if args.script_only:
        print("✅ script.json done (narration/words.json untouched).")
        return

    prep = audio_prep_enabled()
    kfg = load_jobcfg(ROOT)
    target = kfg["TARGET_DUR"]

    if not args.skip_tts:
        if engine not in VALID_TTS_ENGINES:
            sys.exit(
                f"ERROR: TTS_ENGINE={engine!r} is not valid; set TTS_ENGINE "
                f"to one of {', '.join(VALID_TTS_ENGINES)} in .env."
            )

        backup_audio([NARRATION, NARRATION_CLEAN])
        if engine == "edge":
            tts_edge(text_ucap)
        elif engine == "google":
            credentials = cfg["GOOGLE_APPLICATION_CREDENTIALS"].strip()
            if credentials:
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials
            tts_google(text_ucap)
        elif engine == "openrouter":
            tts_openrouter(
                text_ucap,
                model=cfg["OPENROUTER_MODEL"],
                voice=cfg["OPENROUTER_VOICE"],
                cfg=cfg,
                language=cfg["OPENROUTER_LANGUAGE"] or None,
            )
        else:
            tts_piper(text_ucap, cfg["PIPER_MODEL"])

        tighten_pauses(prep=prep)
    else:
        if not NARRATION_CLEAN.exists():
            if NARRATION.exists():
                tighten_pauses(prep=prep)
            else:
                sys.exit("ERROR: --skip-tts but the narration does not exist yet.")
        elif prep:
            # --skip-tts still re-runs loudnorm on the existing clean audio.
            backup_audio([NARRATION_CLEAN])

    if prep:
        vo_prep(target=target)
    else:
        dur_final = audio_duration(NARRATION_CLEAN)
        if dur_final > LIMIT_HARD_DUR:
            sys.exit(
                f"ERROR: the narration is {dur_final:.2f} s after prep "
                f"(hard limit {LIMIT_HARD_DUR:.0f} s).\n"
                "Ask the human to trim the narration; do not force the tempo."
            )

    align_word(script, cfg=kfg)

    print("")
    print("✅ Audio stage done.")
    print("")
    print("Next step:")
    print("  .venv/bin/python scripts/05_build_overlay.py")


if __name__ == "__main__":
    main()
