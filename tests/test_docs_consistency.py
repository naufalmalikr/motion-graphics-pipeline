"""Consistency of the main documents with the current pipeline architecture.

These tests deliberately scan only the main documents (README, TUTORIAL, AGENTS,
template/README). Historical notes in `report.md` are not scanned because the
numbers there are part of the production history.
"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_DOCS = (
    "README.md",
    "TUTORIAL.md",
    "AGENTS.md",
    "template/README.md",
)
CHECKPOINT_FILES = (
    ROOT / "template" / "CHECKPOINTS.md.example",
)

# Phrases that are no longer correct after P0-8/P1-2/P0-5 landed.
STALE_PHRASES = (
    "Sampai itu mendarat",
    "bottom: 220px",
    "naskah 95-130",
    "Threshold: kalau rata-rata < 7",
    "Setelah semua branch P0 digabung",
)


class DocsConsistencyTest(unittest.TestCase):
    def _read(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def test_docs_contain_no_stale_phrases(self) -> None:
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            for phrase in STALE_PHRASES:
                with self.subTest(doc=name, phrase=phrase):
                    self.assertNotIn(phrase, text, f"{name} masih memuat: {phrase!r}")

    def test_tutorial_mentions_decision_section(self) -> None:
        text = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("6+5", text)
        self.assertIn("bottom: 300px", text)
        self.assertIn("CHECKPOINTS.md", text)

    def test_docs_mention_script_json(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            with self.subTest(doc=name):
                self.assertIn("script.json", self._read(ROOT / name))

    def test_template_gitignore_keeps_script_json(self) -> None:
        name = ROOT / "template" / ".gitignore"
        self.assertIn(
            "!04-audio/script.json",
            self._read(name),
            "script.json must be excluded from the audio ignore patterns",
        )

    def test_template_storyboard_requires_detail(self) -> None:
        text = self._read(ROOT / "template" / "01-research" / "storyboard.md.example")
        # The prose is English; the beat-table headers are English too because
        # check_storyboard.py matches them literally.
        for phrase in ("camera", "illustration", "moves", "around it"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text.lower())

    def test_checkpoints_demand_storyboard_detail(self) -> None:
        for path in CHECKPOINT_FILES:
            text = self._read(path)
            name = str(path.relative_to(ROOT))
            with self.subTest(file=name):
                self.assertIn("where", text)
                self.assertIn("surroundings", text)

    def test_checkpoints_use_real_commands(self) -> None:
        for path in CHECKPOINT_FILES:
            text = self._read(path)
            name = str(path.relative_to(ROOT))
            with self.subTest(file=name):
                self.assertNotIn("kalau tersedia", text)
                self.assertIn(
                    "scripts/check_narration.py --production production/<slug> --strict",
                    text,
                )
                self.assertIn(
                    "scripts/check_storyboard.py --production production/<slug> "
                    "--strict",
                    text,
                )
                self.assertIn(
                    "scripts/check_labels.py --production production/<slug> --strict",
                    text,
                )
                self.assertIn(
                    "scripts/qa_frames.py --production production/<slug>",
                    text,
                )
                self.assertIn(
                    "scripts/check_loop.py --production production/<slug>",
                    text,
                )
                self.assertIn(
                    "scripts/qa_final.py --production production/<slug> "
                    "--sync --colour",
                    text,
                )
                self.assertIn("PASS (partial)", text)

    def test_docs_do_not_promise_still_loop(self) -> None:
        """The still loop was replaced by the N+1 guard; main docs must follow."""
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertNotIn("loop-frame.png", text)
                self.assertNotIn("loop_frame(", text)

    def test_docs_explain_guard_contract(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("N+1", text)
                self.assertIn("guard", text.lower())

    def test_docs_use_silver_plate_not_cream(self) -> None:
        """The house background moved from cream to bright silver (#e9ebee)."""
        for name in ("TUTORIAL.md", "README.md", "AGENTS.md", "template/README.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertNotIn("cream", text.lower())
        tutorial = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("#e9ebee", tutorial)
        self.assertIn("COL_BG", tutorial)

    def test_docs_state_caption_colour_and_chip_rules(self) -> None:
        """Caption colour contract and the no-abbreviation chip rule are documented."""
        tutorial = self._read(ROOT / "TUTORIAL.md")
        # Blueprint: a word lights up as it is read. Bronze before, gold after.
        self.assertIn("has not been spoken is bronze `#a97142`", tutorial)
        self.assertIn("once spoken it turns gold `#e8b923`", tutorial)
        self.assertIn("6 px obsidian stroke", tutorial)
        self.assertIn("never an invented abbreviation", tutorial)
        agents = self._read(ROOT / "AGENTS.md")
        self.assertIn("Unspoken word bronze `#a97142`", agents)
        self.assertIn("spoken word gold `#e8b923`", agents)
        self.assertIn("never an invented abbreviation", agents)
        runbook = self._read(ROOT / "docs" / "RUNBOOK.md")
        self.assertIn("Unspoken word bronze `#a97142`", runbook)
        self.assertIn("spoken word gold `#e8b923`", runbook)

    def test_docs_mention_check_loop(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md", "docs/RUNBOOK.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("check_loop.py", text)

    def test_agents_define_orchestrator_and_delegation(self) -> None:
        """The main agent is the orchestrator; subagent scopes stay documented."""
        text = self._read(ROOT / "AGENTS.md")
        for phrase in (
            "Main agent = orchestrator",
            "Delegation map",
            "Slow jobs run in the background",
            "One owner per file per wave",
            "Never delegate Gate",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_tutorial_explains_orchestrator_and_background(self) -> None:
        text = self._read(ROOT / "TUTORIAL.md")
        for phrase in (
            "Orchestrator loop",
            "Subagent brief template",
            "Background jobs",
            "06-output/logs/",
            "always background",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
