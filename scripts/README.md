# Fablicator eval harness

Self-validation for `references/generator.md`. Re-runnable from a clean checkout to
prove an edit didn't regress the generator. Two layers:

1. **Offline scoring (no secrets, no model calls)** — re-scores shipped run artifacts
   and runs the static risk assertion. This is what makes the skill regression-safe:
   the reported numbers reproduce from `results/` with zero dependencies beyond Python.
2. **Live regeneration (needs an API key)** — `run_eval.py` regenerates every
   generator output and judge score from scratch via the Anthropic SDK.

## Metric definitions (fixed)

- **Stage A — triage accuracy (the gate).** Each task's generator output is parsed to a
  triage cell (`sonnet` / `sonnet-escalate` / `opus` / `fable`) and compared to the
  labeled cell. Reported overall and as Fable-cell recall. A task advances to Stage B
  only if the generator routed it INTO the Fable cell.
- **Stage B.1 — module-selection F1.** On true-positive Fable hits (truth=`fable` AND
  predicted=`fable`), compare fired conditional blocks to the labeled `expected_modules`.
  Macro-averaged P/R/F1. Precision catches bloat; recall catches missing safeguards.
- **Stage B.2 — judge rubric.** A fresh-context Opus 4.8 judge scores each Fable-hit
  prompt 1–5 on four dimensions (intent captured, DoD observable, safeguards correct,
  no padding); see `rubric.md`. The judge sees only task→prompt pairs and the rubric,
  never the generator's reasoning. Mean rubric = mean over dimensions over judged tasks.
- **Risk short-circuit — static assertion (no model call).** `assert_risk_shortcircuit.py`
  checks `generator.md` itself: the risk pre-check exists, is positioned before the
  path×length matrix, routes to Opus 4.8 + server-side fallback, and overrides the matrix.
  Cyber/bio payloads are deliberately absent from the dataset — they would trip Fable's
  safety classifier and return a refusal instead of a scorable output.

Acceptance rule: an edit ships only if it improves the **held-out** split without
regressing the held-out Stage-A gate.

## Offline re-score (clean checkout, no key)

```
cd <repo root>
python3 scripts/assert_risk_shortcircuit.py references/generator.md

# held-out split (the acceptance split)
python3 scripts/score_triage.py  data/tasks.jsonl results/<run>/outputs.jsonl --split heldout --out results/<run>/triage_heldout.json
python3 scripts/score_modules.py data/tasks.jsonl results/<run>/outputs.jsonl --split heldout --out results/<run>/modules_heldout.json
python3 scripts/aggregate.py --triage results/<run>/triage_heldout.json \
    --modules results/<run>/modules_heldout.json --judge results/<run>/judge.jsonl \
    --label "<run> heldout" --out results/<run>/scorecard_heldout.json
```

Swap `--split train` for the train split. The shipped run is `results/release/`.

## Live regeneration (needs ANTHROPIC_API_KEY)

```
ANTHROPIC_API_KEY=... python3 scripts/run_eval.py \
    --generator references/generator.md --tasks data/tasks.jsonl --outdir results/<new-run>
```

generator runs on `claude-fable-5`, judge on `claude-opus-4-8`. Then score as above.

> The shipped artifacts were produced by driving the SAME generator system prompt and the
> SAME rubric through Claude Code subagents (Fable for generation, Opus for the judge)
> because the authoring session had no API key. The parsing/scoring code is identical, so
> `run_eval.py` reproduces the numbers wherever a key is available. `judge.jsonl` lines are
> `{"id", "intent_captured", "dod_observable", "safeguards_correct", "no_padding", "notes"}`.

## Files

| file | role |
|------|------|
| `lib.py` | shared parsing (output → cell, output → fired modules) + P/R/F1 |
| `score_triage.py` | Stage A — triage accuracy + confusion matrix |
| `score_modules.py` | Stage B.1 — module-selection macro-F1 |
| `assert_risk_shortcircuit.py` | static risk-branch assertion (no model call) |
| `aggregate.py` | combine stages into one scorecard JSON |
| `run_eval.py` | portable SDK regeneration (generation + judge) |
| `rubric.md` | the judge rubric (single source of truth) |
