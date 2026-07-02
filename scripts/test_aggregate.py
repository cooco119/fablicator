"""Unit tests for aggregate.py — scorecard aggregation."""
import json

import pytest

from aggregate import load_judge, DIMS


# ---------------------------------------------------------------------------
# load_judge
# ---------------------------------------------------------------------------

class TestLoadJudge:
    def test_loads_jsonl(self, tmp_path):
        p = tmp_path / "judge.jsonl"
        rows = [
            {"id": "f1", "intent_captured": 5, "dod_observable": 5, "safeguards_correct": 5, "no_padding": 4},
            {"id": "f2", "intent_captured": 4, "dod_observable": 4, "safeguards_correct": 5, "no_padding": 5},
        ]
        p.write_text("\n".join(json.dumps(r) for r in rows))
        loaded = load_judge(str(p))
        assert len(loaded) == 2
        assert loaded[0]["id"] == "f1"

    def test_skips_blank_lines(self, tmp_path):
        p = tmp_path / "judge.jsonl"
        p.write_text('{"id": "f1", "intent_captured": 5}\n\n{"id": "f2", "intent_captured": 4}\n')
        loaded = load_judge(str(p))
        assert len(loaded) == 2

    def test_missing_path_returns_empty(self):
        assert load_judge("/nonexistent/path.jsonl") == []

    def test_none_path_returns_empty(self):
        assert load_judge(None) == []

    def test_empty_file(self, tmp_path):
        p = tmp_path / "judge.jsonl"
        p.write_text("")
        assert load_judge(str(p)) == []


# ---------------------------------------------------------------------------
# End-to-end aggregation via subprocess
# ---------------------------------------------------------------------------

import subprocess
import sys


class TestAggregateScript:
    def _write_triage(self, tmp_path, accuracy=0.857, fable_recall=1.0, n=14):
        p = tmp_path / "triage.json"
        data = {
            "split": "heldout",
            "n": n,
            "accuracy": accuracy,
            "fable_recall": fable_recall,
            "fable_cell_total": 5,
            "fable_cell_hit": 5,
            "per_task": [{"id": f"t{i}", "ok": True} for i in range(n)],
        }
        p.write_text(json.dumps(data))
        return str(p)

    def _write_modules(self, tmp_path, macro_f1=1.0, macro_precision=1.0, macro_recall=1.0, n_scored=5):
        p = tmp_path / "modules.json"
        data = {
            "split": "heldout",
            "n_scored": n_scored,
            "macro_f1": macro_f1,
            "macro_precision": macro_precision,
            "macro_recall": macro_recall,
        }
        p.write_text(json.dumps(data))
        return str(p)

    def _write_judge(self, tmp_path, rows=None):
        if rows is None:
            rows = [
                {"id": "f1", "intent_captured": 5, "dod_observable": 5, "safeguards_correct": 5, "no_padding": 4},
                {"id": "f2", "intent_captured": 5, "dod_observable": 5, "safeguards_correct": 5, "no_padding": 5},
            ]
        p = tmp_path / "judge.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows))
        return str(p)

    def test_basic_aggregation(self, tmp_path):
        triage = self._write_triage(tmp_path)
        modules = self._write_modules(tmp_path)
        judge = self._write_judge(tmp_path)
        out = tmp_path / "scorecard.json"

        result = subprocess.run(
            [sys.executable, "aggregate.py",
             "--triage", triage, "--modules", modules, "--judge", judge,
             "--label", "test-run", "--out", str(out)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
        sc = json.loads(out.read_text())
        assert sc["label"] == "test-run"
        assert sc["stage_a"]["triage_accuracy"] == 0.857
        assert sc["stage_a"]["fable_recall"] == 1.0
        assert sc["stage_b1_modules"]["macro_f1"] == 1.0
        assert sc["stage_b2_judge"]["mean_rubric"] is not None
        assert sc["stage_b2_judge"]["judged"] == 2

    def test_no_judge_file(self, tmp_path):
        triage = self._write_triage(tmp_path)
        modules = self._write_modules(tmp_path)
        out = tmp_path / "scorecard.json"

        result = subprocess.run(
            [sys.executable, "aggregate.py",
             "--triage", triage, "--modules", modules,
             "--label", "no-judge", "--out", str(out)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
        sc = json.loads(out.read_text())
        assert sc["stage_b2_judge"]["mean_rubric"] is None
        assert sc["stage_b2_judge"]["judged"] == 0

    def test_dimension_means(self, tmp_path):
        rows = [
            {"id": "f1", "intent_captured": 5, "dod_observable": 4, "safeguards_correct": 3, "no_padding": 2},
            {"id": "f2", "intent_captured": 3, "dod_observable": 4, "safeguards_correct": 5, "no_padding": 4},
        ]
        triage = self._write_triage(tmp_path)
        modules = self._write_modules(tmp_path)
        judge = self._write_judge(tmp_path, rows)
        out = tmp_path / "scorecard.json"

        result = subprocess.run(
            [sys.executable, "aggregate.py",
             "--triage", triage, "--modules", modules, "--judge", judge,
             "--label", "dim-test", "--out", str(out)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
        sc = json.loads(out.read_text())
        dims = sc["stage_b2_judge"]["dimension_means"]
        assert dims["intent_captured"] == 4.0
        assert dims["dod_observable"] == 4.0
        assert dims["safeguards_correct"] == 4.0
        assert dims["no_padding"] == 3.0

    def test_coverage_format(self, tmp_path):
        triage = self._write_triage(tmp_path)
        modules = self._write_modules(tmp_path, n_scored=5)
        judge = self._write_judge(tmp_path)
        out = tmp_path / "scorecard.json"

        subprocess.run(
            [sys.executable, "aggregate.py",
             "--triage", triage, "--modules", modules, "--judge", judge,
             "--label", "cov", "--out", str(out)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        sc = json.loads(out.read_text())
        assert sc["stage_b2_judge"]["coverage"] == "2/5"

    def test_misses_in_stage_a(self, tmp_path):
        p = tmp_path / "triage.json"
        data = {
            "split": "heldout",
            "n": 3,
            "accuracy": 0.667,
            "fable_recall": 1.0,
            "fable_cell_total": 1,
            "fable_cell_hit": 1,
            "per_task": [
                {"id": "t1", "ok": True},
                {"id": "t2", "ok": False},
                {"id": "t3", "ok": True},
            ],
        }
        p.write_text(json.dumps(data))
        modules = self._write_modules(tmp_path)
        out = tmp_path / "scorecard.json"

        subprocess.run(
            [sys.executable, "aggregate.py",
             "--triage", str(p), "--modules", modules,
             "--label", "miss", "--out", str(out)],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        sc = json.loads(out.read_text())
        assert sc["stage_a"]["misses"] == ["t2"]
