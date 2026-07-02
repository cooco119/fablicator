#!/usr/bin/env python3
"""Stage B.1 — module-selection precision/recall/F1. Deterministic, no model calls.

Usage: score_modules.py <tasks.jsonl> <outputs.jsonl> [--split ...] [--out scored.json]

Scored only on TRUE-POSITIVE Fable hits: tasks whose ground-truth cell is `fable`
AND that the generator triaged into `fable` (so an expected_modules label exists
and a prompt body was produced). Precision catches bloat (fired-but-not-expected),
recall catches missing safeguards (expected-but-not-fired). Macro-averages the
per-task F1 across those tasks.
"""
import lib


def main():
    args = lib.scorer_args(description=__doc__)
    tasks, outputs = lib.load_and_filter(args)

    per_task = []
    f1s = []
    precs = []
    recs = []
    skipped_misroute = []
    for t in tasks:
        if t["cell"] != "fable":
            continue
        out = outputs.get(t["id"])
        if out is None:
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

    result = {
        "split": args.split,
        "n_scored": len(f1s),
        "n_skipped_misroute": len(skipped_misroute),
        "skipped_misroute": skipped_misroute,
        "macro_precision": lib.avg(precs),
        "macro_recall": lib.avg(recs),
        "macro_f1": lib.avg(f1s),
        "per_task": per_task,
    }
    lib.write_result(result, args.out)
    print(f"\nStage B.1 [{args.split}]: module macro-F1 {result['macro_f1']} "
          f"over {len(f1s)} true-positive Fable hits "
          f"(skipped {len(skipped_misroute)} mis-routed: {skipped_misroute})")


if __name__ == "__main__":
    main()
