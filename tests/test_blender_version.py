"""Unit tests for the Blender 5.3.1 authoring pin (without launching Blender)."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import blender_version  # noqa: E402


class ParseVersionTest(unittest.TestCase):
    def test_parses_blender_531(self) -> None:
        text = "Blender 5.3.1\n\tbuild date: 2026-12-08\n"
        self.assertEqual(blender_version.parse_version(text), (5, 3, 1))

    def test_parses_lts_suffix(self) -> None:
        self.assertEqual(
            blender_version.parse_version("Blender 4.5.16 LTS\n"),
            (4, 5, 16),
        )

    def test_two_part_version_is_patch_zero(self) -> None:
        self.assertEqual(
            blender_version.parse_version("Blender 5.3"), (5, 3, 0)
        )

    def test_missing_version_is_none(self) -> None:
        self.assertIsNone(blender_version.parse_version("no version here"))
        self.assertIsNone(blender_version.parse_version(""))


class ProblemTest(unittest.TestCase):
    def test_default_is_531(self) -> None:
        self.assertEqual(blender_version.MIN_VERSION, (5, 3, 1))
        self.assertEqual(blender_version.MIN_VERSION_TEXT, "5.3.1")

    def test_missing_binary(self) -> None:
        with mock.patch.object(blender_version, "find", return_value=None):
            message = blender_version.problem()
        self.assertIn("not on PATH", message)
        self.assertIn("5.3.1", message)

    def test_old_blender_is_rejected(self) -> None:
        with mock.patch.object(
            blender_version, "find", return_value="/opt/blender-4.5/blender"
        ), mock.patch.object(
            blender_version, "version_of", return_value=(4, 5, 16)
        ):
            message = blender_version.problem()
        self.assertIn("5.3.1+ is required", message)
        self.assertIn("4.5.16", message)
        self.assertIn("/opt/blender-4.5/blender", message)

    def test_531_passes(self) -> None:
        with mock.patch.object(
            blender_version, "find", return_value="/opt/blender-5.3/blender"
        ), mock.patch.object(
            blender_version, "version_of", return_value=(5, 3, 1)
        ):
            self.assertIsNone(blender_version.problem())

    def test_newer_blender_passes(self) -> None:
        with mock.patch.object(
            blender_version, "find", return_value="/opt/blender-5.4/blender"
        ), mock.patch.object(
            blender_version, "version_of", return_value=(5, 4, 0)
        ):
            self.assertIsNone(blender_version.problem())

    def test_unreadable_version_is_reported(self) -> None:
        with mock.patch.object(
            blender_version, "find", return_value="/opt/blender"
        ), mock.patch.object(
            blender_version, "version_of", return_value=None
        ):
            message = blender_version.problem()
        self.assertIn("cannot read", message)
        self.assertIn("5.3.1", message)


class VersionOfTest(unittest.TestCase):
    def test_parses_stdout(self) -> None:
        result = subprocess.CompletedProcess(
            args=["blender", "--version"],
            returncode=0,
            stdout="Blender 5.3.1\n",
            stderr="",
        )
        with mock.patch.object(blender_version.subprocess, "run",
                               return_value=result):
            self.assertEqual(blender_version.version_of("/bin/blender"),
                             (5, 3, 1))

    def test_uses_stderr_when_stdout_is_empty(self) -> None:
        result = subprocess.CompletedProcess(
            args=["blender", "--version"],
            returncode=0,
            stdout="",
            stderr="Blender 5.3.1\n",
        )
        with mock.patch.object(blender_version.subprocess, "run",
                               return_value=result):
            self.assertEqual(blender_version.version_of("/bin/blender"),
                             (5, 3, 1))

    def test_launch_failure_is_none(self) -> None:
        with mock.patch.object(blender_version.subprocess, "run",
                               side_effect=OSError("missing")):
            self.assertIsNone(blender_version.version_of("/bin/blender"))


class RealDefaultTest(unittest.TestCase):
    """The checkout's default `blender` must satisfy the pin when installed.

    Skipped on machines without Blender; CI without Blender still runs the
    pure tests above.
    """

    def test_default_blender_meets_pin(self) -> None:
        path = blender_version.find()
        if path is None:
            self.skipTest("blender is not on PATH")
        version = blender_version.version_of(path)
        self.assertIsNotNone(version, f"could not read {path} --version")
        self.assertGreaterEqual(
            version, blender_version.MIN_VERSION,
            f"{path} reports {blender_version.version_text(version)}",
        )


if __name__ == "__main__":
    unittest.main()
