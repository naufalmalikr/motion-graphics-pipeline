"""Consistency of the main documents with the current pipeline architecture.

These tests deliberately scan only the main documents (README, ARCHITECTURE,
DESIGN, TUTORIAL, AGENTS, template/README). Historical notes in `report.md` are
not scanned because the numbers there are part of the production history.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_DOCS = (
    "README.md",
    "ARCHITECTURE.md",
    "DESIGN.md",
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

# The plate renderer is Chrome + Three.js; Blender only authors. A doc that
# still says EEVEE renders the plate describes the retired pipeline.
EEVEE_RENDER_PATTERNS = (
    re.compile(r"EEVEE[^.\n]{0,40}(render|merender)", re.IGNORECASE),
    re.compile(r"(render|Render)[^.\n]{0,20}EEVEE"),
)

# Deleted in Phase 5; they must not be presented as tools to run.
DELETED_TOOLS = (
    "qa_scene.py",
    "preview_cues.py",
    "preview_frames.py",
    "rerender_plate.sh",
    "scene_kit.py",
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

    def test_template_gitignore_ignores_judge_output(self) -> None:
        text = self._read(ROOT / "template" / ".gitignore")
        self.assertIn("06-output/*", text)
        self.assertNotIn("!06-output/judge", text)

    def test_judge_agents_write_only_their_gate_json(self) -> None:
        for gate in (0, 2, 3):
            text = self._read(
                ROOT / ".opencode" / "agents" / f"judge-gate{gate}.md"
            )
            with self.subTest(gate=gate):
                self.assertEqual(text.count("action: edit"), 1)
                self.assertIn(
                    f'resource: "production/**/06-output/judge/gate{gate}-r*.json"',
                    text,
                )
                self.assertIn("OUTPUT_FILE", text)

    def test_judge_loop_allows_human_approved_extra_rounds(self) -> None:
        protocol = self._read(ROOT / "prompts" / "AI_JUDGE.md")
        self.assertIn("explicit human approval", protocol)
        self.assertIn("manual correction", protocol)
        self.assertIn("`saran`", protocol)
        self.assertNotIn("No round 6.", protocol)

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

    def test_agents_reads_architecture_and_design(self) -> None:
        """The runbook and README point at the detailed design docs."""
        for name in ("AGENTS.md", "README.md"):
            text = self._read(ROOT / name)
            for doc in ("ARCHITECTURE.md", "DESIGN.md"):
                with self.subTest(source=name, doc=doc):
                    self.assertIn(f"`{doc}`", text)
        for doc in ("ARCHITECTURE.md", "DESIGN.md"):
            self.assertTrue((ROOT / doc).is_file(), f"{doc} is missing")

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

    # ---------------------------------------------------------------- WebGL
    def test_main_docs_name_the_webgl_renderer(self) -> None:
        """The plate is Chrome headless + Three.js WebGL2, not Blender EEVEE."""
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("WebGL", text)
        for name in ("AGENTS.md", "README.md", "TUTORIAL.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("Chrome headless", text)

    def test_main_docs_pin_blender_531(self) -> None:
        """The authoring default is part of the contract, not a footnote."""
        for name in ("README.md", "ARCHITECTURE.md", "TUTORIAL.md", "AGENTS.md"):
            with self.subTest(doc=name):
                self.assertIn("5.3.1", self._read(ROOT / name))

    def test_main_docs_do_not_say_eevee_renders(self) -> None:
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            for pattern in EEVEE_RENDER_PATTERNS:
                with self.subTest(doc=name, pattern=pattern.pattern):
                    self.assertIsNone(
                        pattern.search(text),
                        f"{name} masih menyebut EEVEE sebagai renderer: "
                        f"{pattern.pattern!r}",
                    )

    def test_agents_command_table_has_no_deleted_tools(self) -> None:
        """Stage tools deleted in Phase 5 must not be listed as live commands."""
        text = self._read(ROOT / "AGENTS.md")
        for tool in DELETED_TOOLS:
            with self.subTest(tool=tool):
                self.assertNotIn(tool, text)

    def test_docs_describe_the_new_job_env_keys(self) -> None:
        for name in ("AGENTS.md", "README.md", "TUTORIAL.md", "template/README.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("SUPERSAMPLE", text)
                self.assertIn("PLATE_WIDTH", text)
        agents = self._read(ROOT / "AGENTS.md")
        self.assertIn("AUTHOR", agents)
        self.assertIn("`SCENE` and `SPP` are retired", agents)

    def test_docs_name_the_glb_and_parts_contract(self) -> None:
        for name in ("AGENTS.md", "README.md", "TUTORIAL.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("parts.json", text)
                self.assertIn("check_parts.py", text)
        tutorial = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("three_timeline.py", tutorial)
        self.assertIn("qa_three.py", tutorial)

    def test_docs_use_range_render_not_rerender_script(self) -> None:
        """`rerender_plate.sh` was deleted; a range is a 02_render_plate.sh flag."""
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md", "docs/RUNBOOK.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("02_render_plate.sh", text)
                self.assertNotIn("rerender_plate.sh", text)

    # ------------------------------------------------- TTS config / public main
    def test_docs_have_no_removed_tts_flags(self) -> None:
        """TTS config is `.env` only; the old CLI flags must not be documented."""
        poisoned = (
            "--tts-engine",
            "--openrouter-key",
            "--openrouter-voice",
            "--openrouter-model",
            "--openrouter-language",
            "--piper-model",
        )
        docs = (
            "README.md",
            "TUTORIAL.md",
            "AGENTS.md",
            "docs/RUNBOOK.md",
            "docs/MODEL3D.md",
            "docs/TRANSLATION-NOTES.md",
            "requirements.txt",
        )
        for name in docs:
            text = self._read(ROOT / name)
            for flag in poisoned:
                with self.subTest(doc=name, flag=flag):
                    self.assertNotIn(flag, text)

    def test_docs_point_tts_to_dot_env_not_legacy_key(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md", "docs/RUNBOOK.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn(".env", text)
                self.assertNotIn("tts/openrouter/api-key", text)

    def test_main_has_no_development_record_paths(self) -> None:
        """Development records live on the `development` branch, not on main."""
        if (ROOT / "docs" / "verification" / "phase-0.md").is_file():
            self.skipTest(
                "development records are present (development branch)"
            )
        poisoned = (
            "docs/" + "verification/",
            "docs/" + "archive/",
            "docs/" + "benchmark-render-gpu.md",
        )
        files = (
            "README.md",
            "TUTORIAL.md",
            "AGENTS.md",
            "docs/RUNBOOK.md",
            "docs/MODEL3D.md",
            "docs/TRANSLATION-NOTES.md",
            "scripts/check_loop.py",
        )
        for name in files:
            text = self._read(ROOT / name)
            for path in poisoned:
                with self.subTest(file=name, path=path):
                    self.assertNotIn(path, text)


if __name__ == "__main__":
    unittest.main()
