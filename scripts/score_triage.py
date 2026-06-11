#!/usr/bin/env python3
"""Stage A — triage accuracy (the gate). Deterministic, no model calls.

Usage: score_triage.py <tasks.jsonl> <outputs.jsonl> [--split train|heldout] [--out scored.json]

Reads raw generator outputs, parses each into a triage cell, compares to the
labeled cell, and writes per-task results + a confusion matrix + accuracy
(overall and Fable-cell recall). Every number here traces to the outputs file.
"""
import argparse
import json
from collections import defaultdict

import lib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks")
    ap.add_argument("outputs")
    ap.add_argument("--split", default="all", help="train | heldout | kocheck | all (any split value, or 'all')")
    ap.add_argument("--out")
    args = ap.parse_args()

    tasks = lib.load_tasks(args.tasks)
    outputs = lib.load_outputs(args.outputs)
    if args.split != "all":
        tasks = [t for t in tasks if t["split"] == args.split]

    per_task = []
    confusion = defaultdict(lambda: defaultdict(int))
    correct = 0
    scored = 0
    fable_total = 0
    fable_hit = 0
    for t in tasks:
        out = outputs.get(t["id"])
        if out is None:
            per_task.append({"id": t["id"], "expected": t["cell"], "predicted": "MISSING", "ok": False})
            continue
        pred = lib.parse_cell(out)
        ok = pred == t["cell"]
        scored += 1
        correct += int(ok)
        confusion[t["cell"]][pred] += 1
        if t["cell"] == "fable":
            fable_total += 1
            fable_hit += int(pred == "fable")
        per_task.append({"id": t["id"], "expected": t["cell"], "predicted": pred, "ok": ok})

    result = {
        "split": args.split,
        "n": scored,
        "accuracy": round(correct / scored, 4) if scored else None,
        "fable_recall": round(fable_hit / fable_total, 4) if fable_total else None,
        "fable_cell_total": fable_total,
        "fable_cell_hit": fable_hit,
        "confusion": {k: dict(v) for k, v in confusion.items()},
        "per_task": per_task,
    }
    text = json.dumps(result, indent=2)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text)
    print(text)
    misses = [p for p in per_task if not p["ok"]]
    print(f"\nStage A [{args.split}]: {correct}/{scored} = "
          f"{result['accuracy']}  |  Fable recall {result['fable_recall']} "
          f"({fable_hit}/{fable_total})  |  misses: {[m['id'] for m in misses]}")


if __name__ == "__main__":
    main()
