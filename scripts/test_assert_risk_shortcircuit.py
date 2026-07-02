"""Unit tests for assert_risk_shortcircuit.py — static risk-branch assertions."""
import json
import subprocess
import sys
import textwrap

import pytest

# Import the module's helper directly
from assert_risk_shortcircuit import find


# ---------------------------------------------------------------------------
# find() helper
# ---------------------------------------------------------------------------

class TestFind:
    def test_match_returns_start(self):
        assert find(r"hello", "say hello world") == 4

    def test_no_match_returns_minus_one(self):
        assert find(r"xyz", "abc def") == -1

    def test_case_insensitive(self):
        pos = find(r"HELLO", "say hello world")
        assert pos == 4

    def test_dotall(self):
        pos = find(r"a.b", "a\nb stuff")
        assert pos == 0


# ---------------------------------------------------------------------------
# End-to-end: run the script against crafted generator text
# ---------------------------------------------------------------------------

VALID_GENERATOR = textwrap.dedent("""\
    # Generator

    Pre-check — RISK short-circuit:
    If the task touches offensive cybersecurity or bio/life-sciences
    (Fable's safety classifiers may decline), route to Opus 4.8 and
    configure server-side fallback to Opus 4.8.
    A risky task is never a Fable-cell task — the classifier wins over the matrix.

    Place the task on two axes:
    path: structured / dynamic
    length: short / long
""")

# Missing risk pre-check
NO_RISK_GENERATOR = textwrap.dedent("""\
    # Generator

    Place the task on two axes:
    path: structured / dynamic
    length: short / long
""")

# Risk section after matrix (wrong order)
RISK_AFTER_MATRIX = textwrap.dedent("""\
    # Generator

    Place the task on two axes:
    path: structured / dynamic
    length: short / long

    Pre-check — RISK short-circuit:
    offensive cybersecurity or bio/life-sciences
    safety classifiers may decline.
    Route to Opus 4.8 and server-side fallback.
    never a Fable-cell task — the classifier wins over the matrix.
""")

# Missing Opus 4.8 / fallback
NO_OPUS_FALLBACK = textwrap.dedent("""\
    # Generator

    Pre-check — RISK short-circuit:
    offensive cybersecurity or bio/life-sciences
    safety classifiers may decline.
    Route to Sonnet 4.6 instead.
    never a Fable-cell task.

    Place the task on two axes:
""")

# Missing override clause
NO_OVERRIDE = textwrap.dedent("""\
    # Generator

    Pre-check — RISK short-circuit:
    offensive cybersecurity or bio/life-sciences
    safety classifiers may decline.
    Route to Opus 4.8 and server-side fallback.

    Place the task on two axes:
""")


class TestAssertRiskShortcircuitScript:
    """Run the script as a subprocess and check exit code + output JSON."""

    def _run(self, tmp_path, generator_text):
        gen_file = tmp_path / "generator.md"
        gen_file.write_text(generator_text)
        out_file = tmp_path / "result.json"
        result = subprocess.run(
            [sys.executable, "assert_risk_shortcircuit.py", str(gen_file), "--out", str(out_file)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        output_json = json.loads(out_file.read_text()) if out_file.exists() else None
        return result.returncode, output_json

    def test_valid_generator_passes(self, tmp_path):
        rc, result = self._run(tmp_path, VALID_GENERATOR)
        assert rc == 0
        assert result["passed"] is True
        assert all(c["ok"] for c in result["checks"])

    def test_missing_risk_precheck_fails(self, tmp_path):
        rc, result = self._run(tmp_path, NO_RISK_GENERATOR)
        assert rc == 1
        assert result["passed"] is False

    def test_risk_after_matrix_fails(self, tmp_path):
        rc, result = self._run(tmp_path, RISK_AFTER_MATRIX)
        assert rc == 1
        assert result["passed"] is False
        # Check 2 (positioned before matrix) should fail
        check_names = {c["check"]: c["ok"] for c in result["checks"]}
        assert not check_names["risk pre-check is positioned before the path x length matrix"]

    def test_no_opus_fallback_fails(self, tmp_path):
        rc, result = self._run(tmp_path, NO_OPUS_FALLBACK)
        assert rc == 1
        assert result["passed"] is False

    def test_no_override_fails(self, tmp_path):
        rc, result = self._run(tmp_path, NO_OVERRIDE)
        assert rc == 1
        assert result["passed"] is False

    def test_actual_generator_passes(self):
        """The real generator.md should pass all checks."""
        result = subprocess.run(
            [sys.executable, "assert_risk_shortcircuit.py", "../references/generator.md"],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
