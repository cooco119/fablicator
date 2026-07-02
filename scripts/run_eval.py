#!/usr/bin/env python3
"""Portable end-to-end eval runner (generation + judge) via the Anthropic SDK.

This is the clean-checkout re-run path: with ANTHROPIC_API_KEY set, it regenerates
every generator output and every judge score from scratch, then scores them with the
same deterministic scorers used to produce the shipped scorecard. The generator runs
on Fable 5; the judge runs on Opus 4.8 (a different model, never grading its own work).

The live in-session harness that produced the shipped artifacts drove the SAME
generator system prompt and the SAME rubric through Claude Code subagents (Fable for
generation, Opus for the judge) because that session had no API key — but the parsing
and scoring code below is identical, so the numbers are reproducible here.

The dataset contains NO cyber/bio payloads by design; the risk short-circuit is covered
separately by assert_risk_shortcircuit.py (a static check, no model call). Do not add
risky tasks to tasks.jsonl — they would trip Fable's safety classifier and return a
refusal instead of a scorable output.

Usage:
  ANTHROPIC_API_KEY=... python3 scripts/run_eval.py \
      --generator references/generator.md --tasks data/tasks.jsonl --outdir results/run-X
"""
import argparse
import json
import re
import sys
from pathlib import Path

import lib

GEN_MODEL = "claude-fable-5"
JUDGE_MODEL = "claude-opus-4-8"


def extract_system_prompt(generator_md: str) -> str:
    """The generator's system prompt is the first fenced block after '## SYSTEM PROMPT'."""
    p = Path(generator_md)
    if not p.exists():
        raise SystemExit(f"Generator file not found: {p}")
    text = p.read_text()
    anchor = re.search(r"##\s*SYSTEM PROMPT", text, re.I)
    start = anchor.end() if anchor else 0
    m = re.search(r"```[^\n]*\n(.*?)```", text[start:], re.DOTALL)
    if not m:
        raise SystemExit("Could not find the fenced SYSTEM PROMPT block in the generator file.")
    return m.group(1).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--generator", default="references/generator.md")
    ap.add_argument("--tasks", default="data/tasks.jsonl")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--rubric", default="scripts/rubric.md")
    args = ap.parse_args()

    try:
        from anthropic import Anthropic  # imported lazily so offline scoring needs no SDK
    except ImportError:
        raise SystemExit(
            "The 'anthropic' package is required for live eval. "
            "Install it with: pip install anthropic"
        )
    try:
        client = Anthropic()
    except Exception as exc:
        raise SystemExit(
            f"Failed to initialise Anthropic client (is ANTHROPIC_API_KEY set?): {exc}"
        )

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    system = extract_system_prompt(args.generator)
    rubric_path = Path(args.rubric)
    if not rubric_path.exists():
        raise SystemExit(f"Rubric file not found: {rubric_path}")
    rubric = rubric_path.read_text()
    tasks = lib.load_tasks(args.tasks)

    # Stage: generation
    outputs = []
    gen_errors = []
    with open(outdir / "outputs.jsonl", "w") as f:
        for t in tasks:
            try:
                resp = client.messages.create(
                    model=GEN_MODEL, max_tokens=2000, system=system,
                    messages=[{"role": "user", "content": t["task"]}],
                )
            except Exception as exc:
                print(f"gen {t['id']}: API ERROR: {exc}", file=sys.stderr)
                gen_errors.append(t["id"])
                continue
            out = "".join(b.text for b in resp.content if b.type == "text")
            if not out:
                print(f"gen {t['id']}: WARNING: empty output (no text blocks in response)", file=sys.stderr)
            rec = {"id": t["id"], "output": out}
            f.write(json.dumps(rec) + "\n")
            outputs.append((t, out))
            print(f"gen {t['id']}: {lib.parse_cell(out)}")
    if gen_errors:
        print(f"\nWARNING: {len(gen_errors)} generation(s) failed: {gen_errors}", file=sys.stderr)

    # Stage: judge (only Fable-hit prompts)
    judge_errors = []
    with open(outdir / "judge.jsonl", "w") as f:
        for t, out in outputs:
            if lib.parse_cell(out) != "fable":
                continue
            _, body = lib.split_header_body(out)
            content = (f"{rubric}\n\n=== TASK ===\n{t['task']}\n\n=== GENERATED PROMPT ===\n{body}")
            try:
                resp = client.messages.create(
                    model=JUDGE_MODEL, max_tokens=400,
                    messages=[{"role": "user", "content": content}],
                )
            except Exception as exc:
                print(f"judge {t['id']}: API ERROR: {exc}", file=sys.stderr)
                judge_errors.append(t["id"])
                continue
            txt = "".join(b.text for b in resp.content if b.type == "text")
            m = re.search(r"\{.*\}", txt, re.DOTALL)
            if not m:
                rec = {"id": t["id"], "error": "no JSON object found in judge response",
                       "raw": txt[:500]}
            else:
                try:
                    rec = json.loads(m.group(0))
                    rec["id"] = t["id"]
                except json.JSONDecodeError as exc:
                    rec = {"id": t["id"], "error": f"malformed JSON in judge response: {exc}",
                           "raw": m.group(0)[:500]}
            f.write(json.dumps(rec) + "\n")
            print(f"judge {t['id']}: {rec}")
    if judge_errors:
        print(f"\nWARNING: {len(judge_errors)} judge call(s) failed: {judge_errors}", file=sys.stderr)

    print(f"\nWrote {outdir}/outputs.jsonl and {outdir}/judge.jsonl")
    if gen_errors or judge_errors:
        print(f"Errors: {len(gen_errors)} generation, {len(judge_errors)} judge.", file=sys.stderr)
    print("Now score with: score_triage.py, score_modules.py, aggregate.py "
          "(see scripts/README.md).")


if __name__ == "__main__":
    main()
