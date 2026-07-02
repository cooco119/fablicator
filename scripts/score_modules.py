#!/usr/bin/env python3
"""Stage B.1 — module-selection precision/recall/F1. Deterministic, no model calls.

Usage: score_modules.py <tasks.jsonl> <outputs.jsonl> [--split ...] [--out scored.json]

Scored only on TRUE-POSITIVE Fable hits: tasks whose ground-truth cell is `fable`
AND that the generator triaged into `fable` (so an expected_modules label exists
and a prompt body was produced). Precision catches bloat (fired-but-not-expected),
recall catches missing safeguards (expected-but-not-fired). Macro-averages the
per-task F1 across those tasks.
"""
import argparse
import json
import sys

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
    f1s = []
    precs = []
    recs = []
    skipped_misroute = []
    missing_outputs = []
    for t in tasks:
        if t["cell"] != "fable":
            continue
        out = outputs.get(t["id"])
        if out is None:
            missing_outputs.append(t["id"])
            continue
        if lib.parse_cell(out) != "fable":
            # generator did not route into Fable -> no prompt to score; the miss
            # is already penalized in Stage A. Track it, don't fabricate modules.
            skipped_misroute.append(t["id"])
            continue
        expected = set(t["expected_modules"])
        fired = lib.parse_modules(out)
        prec, rec, f1 = lib.prf(expected, fired)
        precs.append(prec)
        recs.append(rec)
        f1s.append(f1)
        per_task.append({
            "id": t["id"],
            "expected": sorted(expected),
            "fired": sorted(fired),
            "missing": sorted(expected - fired),
            "extra": sorted(fired - expected),
            "precision": round(prec, 3),
            "recall": round(rec, 3),
            "f1": round(f1, 3),
        })

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    result = {
        "split": args.split,
        "n_scored": len(f1s),
        "n_skipped_misroute": len(skipped_misroute),
        "skipped_misroute": skipped_misroute,
        "n_missing_outputs": len(missing_outputs),
        "missing_outputs": missing_outputs,
        "macro_precision": avg(precs),
        "macro_recall": avg(recs),
        "macro_f1": avg(f1s),
        "per_task": per_task,
    }
    text = json.dumps(result, indent=2)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text)
    print(text)
    if missing_outputs:
        print(f"\nWARNING: {len(missing_outputs)} Fable task(s) had no output: "
              f"{missing_outputs}", file=sys.stderr)
    print(f"\nStage B.1 [{args.split}]: module macro-F1 {result['macro_f1']} "
          f"over {len(f1s)} true-positive Fable hits "
          f"(skipped {len(skipped_misroute)} mis-routed: {skipped_misroute})")


if __name__ == "__main__":
    main()
