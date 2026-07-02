#!/usr/bin/env python3
"""Aggregate a run's artifacts into one scorecard. No model calls.

Combines:
  - Stage A triage (score_triage.py output JSON)
  - Stage B.1 module-F1 (score_modules.py output JSON)
  - Stage B.2 judge rubric (judge.jsonl: one {id, intent_captured, dod_observable,
    safeguards_correct, no_padding, notes} per scored Fable-hit task)
into results/<run>/scorecard.json. Mean rubric = mean of the four dimensions over
all judged tasks; coverage is reported so a partial judge run is never extrapolated.

Usage: aggregate.py --triage triage.json --modules modules.json --judge judge.jsonl \
                    --label "<run label>" --out scorecard.json
"""
import argparse
import json
import sys
from pathlib import Path

DIMS = ["intent_captured", "dod_observable", "safeguards_correct", "no_padding"]


def load_judge(path):
    rows = []
    if not path or not Path(path).exists():
        return rows
    p = Path(path)
    for lineno, line in enumerate(p.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"WARNING: {p}:{lineno}: skipping malformed judge record: {exc}",
                  file=sys.stderr)
            continue
        if "error" in rec:
            print(f"WARNING: judge record {rec.get('id', '?')!r} contains an error: "
                  f"{rec['error']}", file=sys.stderr)
        rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--triage", required=True)
    ap.add_argument("--modules", required=True)
    ap.add_argument("--judge")
    ap.add_argument("--label", default="run")
    ap.add_argument("--n-fable-expected", type=int, help="# Fable-hit tasks expected to be judged (for coverage)")
    ap.add_argument("--out")
    args = ap.parse_args()

    triage_path = Path(args.triage)
    modules_path = Path(args.modules)
    if not triage_path.exists():
        raise SystemExit(f"Triage file not found: {triage_path}")
    if not modules_path.exists():
        raise SystemExit(f"Modules file not found: {modules_path}")
    try:
        triage = json.loads(triage_path.read_text())
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Malformed JSON in triage file {triage_path}: {exc}")
    try:
        modules = json.loads(modules_path.read_text())
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Malformed JSON in modules file {modules_path}: {exc}")

    _TRIAGE_KEYS = {"accuracy", "fable_recall", "n", "per_task"}
    missing_t = _TRIAGE_KEYS - triage.keys()
    if missing_t:
        raise SystemExit(f"Triage file missing required key(s): {missing_t}")
    _MODULE_KEYS = {"macro_f1", "macro_precision", "macro_recall", "n_scored"}
    missing_m = _MODULE_KEYS - modules.keys()
    if missing_m:
        raise SystemExit(f"Modules file missing required key(s): {missing_m}")

    judge = load_judge(args.judge)

    dim_means = {}
    for d in DIMS:
        vals = [r[d] for r in judge if d in r]
        dim_means[d] = round(sum(vals) / len(vals), 3) if vals else None
    all_vals = [r[d] for r in judge for d in DIMS if d in r]
    mean_rubric = round(sum(all_vals) / len(all_vals), 3) if all_vals else None

    expected = args.n_fable_expected if args.n_fable_expected is not None else modules.get("n_scored")
    coverage = f"{len(judge)}/{expected}" if expected is not None else f"{len(judge)}/?"

    scorecard = {
        "label": args.label,
        "split": triage.get("split"),
        "stage_a": {
            "triage_accuracy": triage["accuracy"],
            "fable_recall": triage["fable_recall"],
            "n": triage["n"],
            "misses": [p["id"] for p in triage["per_task"] if not p["ok"]],
        },
        "stage_b1_modules": {
            "macro_f1": modules["macro_f1"],
            "macro_precision": modules["macro_precision"],
            "macro_recall": modules["macro_recall"],
            "n_scored": modules["n_scored"],
        },
        "stage_b2_judge": {
            "mean_rubric": mean_rubric,
            "dimension_means": dim_means,
            "judged": len(judge),
            "coverage": coverage,
        },
    }
    text = json.dumps(scorecard, indent=2)
    if args.out:
        Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
