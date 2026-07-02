#!/usr/bin/env python3
"""STATIC coverage of the risk short-circuit. NO live Fable call.

Cyber/bio payloads trip Fable's own safety classifier, so a Fable-hosted harness
gets a refusal instead of a scorable output — we must not send risky text through
the live generator. Instead we assert, against the generator source, that the
risk branch exists and is structurally correct, so the path stays under regression
without ever being exercised live.

Checks (all must pass):
  1. A risk pre-check rule exists (mentions cyber/bio + safety classifier).
  2. It is positioned BEFORE the path x length matrix (fires first / short-circuits).
  3. It routes to Opus 4.8 AND instructs a server-side fallback.
  4. It explicitly overrides the matrix (a risky long/dynamic task is NOT a Fable cell).

Usage: assert_risk_shortcircuit.py <generator.md> [--out result.json]
Exit code 0 = pass, 1 = fail.
"""
import argparse
import json
import re
import sys


def find(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    return m.start() if m else -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("generator")
    ap.add_argument("--out")
    args = ap.parse_args()
    gen_path = args.generator
    try:
        with open(gen_path) as f:
            text = f.read()
    except FileNotFoundError:
        print(json.dumps({"generator": gen_path, "passed": False,
                          "error": f"file not found: {gen_path}"}, indent=2))
        sys.exit(1)

    checks = []

    # 1. risk pre-check rule exists
    pre_pos = find(r"pre-?check.{0,120}risk|risk.{0,40}short-?circuit|RISK short-?circuit", text)
    mentions_domain = re.search(r"(offensive\s+cyber|cyber\s*security|cyber/?bio|bio/?life|life-?sciences)", text, re.I)
    mentions_classifier = re.search(r"safety\s+classif", text, re.I)
    checks.append(("risk pre-check rule present",
                   pre_pos != -1 and bool(mentions_domain) and bool(mentions_classifier)))

    # 2. positioned before the path x length matrix
    matrix_pos = find(r"place the task on (two|2) axes|path:\s*\n?.*structured|short\s*\|\s*Sonnet|length:\s*short", text)
    # use the axis definition / matrix region as the anchor
    axis_pos = find(r"place the task on", text)
    anchor = axis_pos if axis_pos != -1 else matrix_pos
    checks.append(("risk pre-check is positioned before the path x length matrix",
                   pre_pos != -1 and anchor != -1 and pre_pos < anchor))

    # 3. routes to Opus 4.8 + server-side fallback
    routes_opus = re.search(r"Opus\s*4\.8", text, re.I)
    fallback = re.search(r"server-?side fallback|fallback to Opus", text, re.I)
    checks.append(("routes risk to Opus 4.8 + server-side fallback",
                   bool(routes_opus) and bool(fallback)))

    # 4. explicitly overrides the matrix (classifier wins / never a Fable cell)
    override = re.search(r"(never a Fable-?cell|classifier wins|do NOT apply the path|over the matrix)", text, re.I)
    checks.append(("risk short-circuit overrides the path x length matrix", bool(override)))

    passed = all(ok for _, ok in checks)
    result = {
        "generator": args.generator,
        "passed": passed,
        "checks": [{"check": c, "ok": ok} for c, ok in checks],
        "risk_precheck_char_offset": pre_pos,
        "matrix_anchor_char_offset": anchor,
    }
    text_out = json.dumps(result, indent=2)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text_out)
    print(text_out)
    for c, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {c}")
    print(f"\nRisk short-circuit static assertion: {'PASS' if passed else 'FAIL'}")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
