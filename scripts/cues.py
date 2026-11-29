#!/usr/bin/env python3
"""cues.py — word-based scene/overlay cues, not hardcoded seconds.

The single source of time is ``04-audio/words.json`` with the schema
``{dur, offset, tail, sentences, words}``; every word must carry ``sid``.
``04-audio/script.json`` is optional: when present, sentence text/ID comes
from there; otherwise the ``sentences`` metadata in ``words.json`` is used.
Production content calls a word or sentence anchor; when the narration changes
and the audio is realigned, the cues shift with it.

API:

    from cues import Cues

    C = Cues(words_path="production/<slug>/04-audio/words.json",
             script_path="production/<slug>/04-audio/script.json")

    C.T("S02", "printer")            # word start time
    C.T("S02", "printer", end=True)  # word end time
    C.sentence("S02")                # sentence start time
    C.sentence("S02", end=True)      # sentence end time
    C.phrase("Buka printer")         # phrase across SIDs
    C.dur                            # audio duration (`words.dur`)

Anchor normalization: casefold, punctuation stripped, and number words treated
as their digit (``satu`` → ``1`` … ``dua puluh`` → ``20``). So ``"6 juta"``
matches ``"enam juta"``, and ``"1920"``/``"1080"`` stay digits.

An anchor that is not found **fails hard** (``CueError``, a subclass of
``KeyError`` and ``SystemExit``) with the SID + word + sentence in the message.
There is no silent fallback value: fix the anchor or the narration.

No new dependencies; this module only uses the stdlib and
``align_captions.load_words``.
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
    """Anchor not found.

    Inherits ``KeyError`` (for unit tests) and ``SystemExit`` (the pipeline
    script pattern of stopping with a clear message).
    """

    def __str__(self) -> str:  # KeyError adds quotes; this is cleaner.
        return str(self.args[0]) if self.args else "cue not found"


# Numbers commonly spoken in the narration. ``dua puluh`` and ``dua belas``
# are handled as two tokens in ``_norm_stream``.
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
    """Casefold, drop accents/punctuation, split on whitespace."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.casefold()
    # "1920×1080" and the en/em dash are treated as word separators.
    text = text.replace("×", " ").replace("–", " ").replace("—", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    return text.split()


def _norm_stream(tokens: list[str]) -> list[tuple[str, int, int]]:
    """Normalize a token stream; return ``(text, start_idx, end_idx)``.

    ``dua puluh`` becomes one ``20`` entry whose start/end idx point at the
    two original tokens, so lookups can still map back to word timings.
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
    """Normalize a word list entry by entry, not by joining with spaces.

    Each word may contain punctuation or several tokens (e.g. ``1.920``); the
    resulting indices still point at the original word in ``words.json``.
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
    """Find the target order in the stream; return the original token range."""
    if not target:
        return None
    n = len(target)
    for i in range(len(stream) - n + 1):
        if all(stream[i + j][0] == target[j] for j in range(n)):
            return stream[i][1], stream[i + n - 1][2]
    return None


def _impor_align(production: Path):
    """Import align_captions without requiring cwd to be the production folder.

    ``align_captions`` calls ``production_root()`` at import time. For unit
    tests / Blender scenes the production folder may not be active; this
    temporary patch only shims the import, it does not read production config.
    """
    module = sys.modules.get("align_captions")
    if module is not None:
        return module

    import prodpaths

    old_env = os.environ.get("MGP_PRODUCTION")
    old_fn = getattr(prodpaths, "production_root", None)
    candidates = Path(production).resolve()
    os.environ["MGP_PRODUCTION"] = str(candidates)
    prodpaths.production_root = lambda: candidates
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
    """Word-based cues for one production.

    ``words`` may be a path, an object ``{dur, sentences, words}``, or the
    current word schema list where each word has ``sid``. ``script`` may be a
    path/a ``script.json`` dict; when not given, the ``sentences`` metadata in
    ``words.json`` is used.
    """

    def __init__(self, words=None, script=None, *, words_path=None,
                 script_path=None, production=None):
        if words is None:
            words = words_path
        if words is None:
            raise ValueError(
                "Cues needs words (list/object/path) or words_path=..."
            )

        if isinstance(words, (str, os.PathLike)):
            path = Path(words)
            self.production = (Path(production) if production
                             else path.resolve().parent.parent)
            align_data = _impor_align(self.production)
            words, meta = align_data.load_words(path)
        elif isinstance(words, dict):
            if not isinstance(words.get("words"), list):
                raise ValueError("the words object must have a 'words' key (list)")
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
    # Setup
    # ------------------------------------------------------------
    def _prepare(self) -> None:
        if any("sid" not in w for w in self.words):
            raise ValueError(
                "words.json must have 'sid' on every word; "
                "rerun stage 2 to produce the current schema."
            )

        self._words_by_sid: dict[str, list[dict]] = {}
        for w in self.words:
            self._words_by_sid.setdefault(str(w["sid"]), []).append(w)

        if self.script is None and self._words_by_sid:
            self.script = {
                "sentences": [
                    {
                        "sid": sid,
                        "text": " ".join(str(w["word"]) for w in items),
                    }
                    for sid, items in self._words_by_sid.items()
                ],
            }

        meta_sent = {
            str(s["sid"]): s
            for s in (self.meta.get("sentences") or [])
        }
        self.sentences: dict[str, dict] = {}
        for sid, items in self._words_by_sid.items():
            info = meta_sent.get(sid, {})
            self.sentences[sid] = {
                "text": info.get("text")
                        or " ".join(str(w["word"]) for w in items),
                "start": float(info.get("start", items[0]["start"])),
                "end": float(info.get("end", items[-1]["end"])),
            }

        # SIDs present in the script but with no words (e.g. an empty sentence)
        # are still recognised so the error message stays clear.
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
    # Public API
    # ------------------------------------------------------------
    def T(self, sid: str, word: str, end: bool = False):
        """Time of word ``word`` in sentence ``sid`` (start/end)."""
        sid = str(sid).strip().upper()
        items = self._words_by_sid.get(sid)
        if items:
            stream = _norm_list_word([str(w["word"]) for w in items])
            rentang = _find_order(stream, _norm_tokens(word))
            if rentang:
                start, akhir = rentang
                return float(items[akhir]["end"] if end
                             else items[start]["start"])
        return self._missing(sid, word)

    def sentence(self, sid: str, end: bool = False):
        """Start/end time of sentence ``sid``."""
        sid = str(sid).strip().upper()
        info = self.sentences.get(sid)
        if info is None:
            return self._missing_sid(sid)
        return float(info["end"] if end else info["start"])

    def phrase(self, text: str, end: bool = False):
        """Time of a phrase, allowed to cross SID boundaries."""
        target = _norm_tokens(text)
        if not target:
            raise ValueError("cue phrase must not be empty")

        rentang = _find_order(self._stream, target)
        if rentang:
            start, akhir = rentang
            return float(self.words[akhir]["end"] if end
                         else self.words[start]["start"])

        raise CueError(
            f"cue phrase not found: {text!r} "
            f"(word count {len(self.words)})"
        )

    @property
    def dur(self) -> float:
        """Audio duration: ``words.dur`` or the end of the last word."""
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
        return "(unknown sentence)"

    def _missing(self, sid: str, word: str):
        message = (
            f"cue not found: SID {sid}, word {word!r}, "
            f"sentence {self._text_sentence(sid)!r}"
        )
        raise CueError(message)

    def _missing_sid(self, sid: str):
        message = f"cue not found: SID {sid} is not in words.json/script.json"
        raise CueError(message)
