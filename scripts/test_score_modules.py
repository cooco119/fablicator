"""Unit tests for score_modules.py — Stage B.1 module-selection F1 scoring."""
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


def _run_modules(tmp_path, tasks, outputs, split="all"):
    tasks_path = _write_tasks(tmp_path, tasks)
    outputs_path = _write_outputs(tmp_path, outputs)
    out_path = tmp_path / "modules.json"
    args = [sys.executable, "score_modules.py", tasks_path, outputs_path, "--out", str(out_path)]
    if split != "all":
        args += ["--split", split]
    result = subprocess.run(args, capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts")
    assert result.returncode == 0, result.stderr
    return json.loads(out_path.read_text())


class TestScoreModules:
    def test_perfect_modules(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Long dynamic", "cell": "fable", "split": "train",
             "expected_modules": ["Verification", "Delegation"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n## Delegation\nDo.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["macro_f1"] == 1.0
        assert result["macro_precision"] == 1.0
        assert result["macro_recall"] == 1.0
        assert result["n_scored"] == 1

    def test_missing_module(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Long dynamic", "cell": "fable", "split": "train",
             "expected_modules": ["Verification", "Delegation", "Memory"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n## Delegation\nDo.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["macro_recall"] < 1.0
        assert result["per_task"][0]["missing"] == ["Memory"]

    def test_extra_module(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Long dynamic", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n## Delegation\nExtra.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["macro_precision"] < 1.0
        assert result["per_task"][0]["extra"] == ["Delegation"]

    def test_non_fable_tasks_skipped(self, tmp_path):
        tasks = [
            {"id": "s1", "task": "Short", "cell": "sonnet", "split": "train"},
            {"id": "f1", "task": "Long dynamic", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
        ]
        outputs = [
            {"id": "s1", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["n_scored"] == 1

    def test_misrouted_fable_skipped(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Long dynamic", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Sonnet 4.6\n\n**Why:** Short."},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["n_scored"] == 0
        assert result["n_skipped_misroute"] == 1
        assert result["skipped_misroute"] == ["f1"]

    def test_split_filter(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Train fable", "cell": "fable", "split": "train",
             "expected_modules": ["Verification"]},
            {"id": "f2", "task": "Heldout fable", "cell": "fable", "split": "heldout",
             "expected_modules": ["Delegation"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n```"},
            {"id": "f2", "output": "**Recommended model:** Fable 5\n\n```\n## Delegation\nDo.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs, split="heldout")
        assert result["n_scored"] == 1

    def test_multiple_tasks_macro_average(self, tmp_path):
        tasks = [
            {"id": "f1", "task": "Task 1", "cell": "fable", "split": "train",
             "expected_modules": ["Verification", "Delegation"]},
            {"id": "f2", "task": "Task 2", "cell": "fable", "split": "train",
             "expected_modules": ["Memory"]},
        ]
        outputs = [
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Verification\nCheck.\n## Delegation\nDo.\n```"},
            {"id": "f2", "output": "**Recommended model:** Fable 5\n\n```\n## Memory\nRemember.\n```"},
        ]
        result = _run_modules(tmp_path, tasks, outputs)
        assert result["macro_f1"] == 1.0
        assert result["n_scored"] == 2

    def test_with_real_data(self):
        """Score the shipped release outputs and verify module F1 reproduces."""
        out_path = "/tmp/modules_real.json"
        result = subprocess.run(
            [sys.executable, "score_modules.py",
             "../data/tasks.jsonl", "../results/release/outputs.jsonl",
             "--split", "heldout", "--out", out_path],
            capture_output=True, text=True, cwd="/home/ubuntu/repos/fablicator/scripts",
        )
        assert result.returncode == 0
        data = json.loads(open(out_path).read())
        # From CONTRIBUTING.md: Module-selection F1 = 1.0
        assert data["macro_f1"] == 1.0
