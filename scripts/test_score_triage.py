"""Unit tests for score_triage.py — Stage A triage accuracy scoring."""
import json
import subprocess
import sys

import pytest


def _write_tasks(tmp_path, tasks):
    p = tmp_path / "tasks.jsonl"
    p.write_text("\n".join(json.dumps(t) for t in tasks))
    return str(p)


def _write_outputs(tmp_path, outputs):
    p = tmp_path / "outputs.jsonl"
    p.write_text("\n".join(json.dumps(o) for o in outputs))
    return str(p)


def _run_triage(tmp_path, tasks, outputs, split="all"):
    tasks_path = _write_tasks(tmp_path, tasks)
    outputs_path = _write_outputs(tmp_path, outputs)
    out_path = tmp_path / "triage.json"
    args = [sys.executable, "score_triage.py", tasks_path, outputs_path, "--out", str(out_path)]
    if split != "all":
        args += ["--split", split]
    result = subprocess.run(args, capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts")
    assert result.returncode == 0, result.stderr
    return json.loads(out_path.read_text())


class TestScoreTriage:
    def test_perfect_accuracy(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "Short task", "cell": "sonnet", "split": "train"},
            {"id": "f1", "task": "Long task", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
        ]
        outputs = [
            {"id": "s1", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Intent\nDo.\n```"},
        ]
        result = _run_triage(tmp_path, tasks, outputs)
        assert result["accuracy"] == 1.0
        assert result["n"] == 2

    def test_zero_accuracy(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "Short", "cell": "sonnet", "split": "train"},
        ]
        outputs = [
            {"id": "s1", "output": "**Recommended model:** Fable 5\n\n```\n## Intent\n.\n```"},
        ]
        result = _run_triage(tmp_path, tasks, outputs)
        assert result["accuracy"] == 0.0

    def test_fable_recall(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Long dynamic 1", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
            {"id": "f2", "task": "Long dynamic 2", "cell": "fable", "split": "train",
             "expected_modules": ["Delegation"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Intent\nDo.\n```"},
            {"id": "f2", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
        ]
        result = _run_triage(tmp_path, tasks, outputs)
        assert result["fable_recall"] == 0.5
        assert result["fable_cell_hit"] == 1
        assert result["fable_cell_total"] == 2

    def test_split_filter(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "Train task", "cell": "sonnet", "split": "train"},
            {"id": "s2", "task": "Heldout task", "cell": "sonnet", "split": "heldout"},
        ]
        outputs = [
            {"id": "s1", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
            {"id": "s2", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
        ]
        result = _run_triage(tmp_path, tasks, outputs, split="heldout")
        assert result["n"] == 1
        assert result["split"] == "heldout"

    def test_missing_output(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "Short", "cell": "sonnet", "split": "train"},
        ]
        outputs = []
        result = _run_triage(tmp_path, tasks, outputs)
        assert result["n"] == 0
        assert len(result["per_task"]) == 1
        assert result["per_task"][0]["predicted"] == "MISSING"
        assert result["per_task"][0]["ok"] is False

    def test_confusion_matrix(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "X", "cell": "sonnet", "split": "train"},
            {"id": "o1", "task": "Y", "cell": "opus", "split": "train"},
        ]
        outputs = [
            {"id": "s1", "output": "**Recommended model:** Opus 4.8\n\n**Why:** Long."},
            {"id": "o1", "output": "**Recommended model:** Opus 4.8\n\n**Why:** Long."},
        ]
        result = _run_triage(tmp_path, tasks, outputs)
        assert result["confusion"]["sonnet"]["opus"] == 1
        assert result["confusion"]["opus"]["opus"] == 1

    def test_with_real_data(self):
        """Score the shipped release outputs and verify the scorecard reproduces."""
        out_path = "/tmp/triage_real.json"
        result = subprocess.run(
            [sys.executable, "score_triage.py",
             "../data/tasks.jsonl", "../results/release/outputs.jsonl",
             "--split", "heldout", "--out", out_path],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
        data = json.loads(open(out_path).read())
        # From CONTRIBUTING.md: Triage accuracy = 0.857, Fable recall = 1.0
        assert data["accuracy"] == pytest.approx(0.857, abs=0.01)
        assert data["fable_recall"] == 1.0
