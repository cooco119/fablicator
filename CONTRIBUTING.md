# Contributing to fablicator

The skill is just one file of substance — `references/generator.md` (the triage matrix,
classification axes, and conditional prompt skeleton). Everything else exists so a change to that
file can be **measured for regressions before it ships**. This is the part that matters to a
contributor, not to someone just using the skill.

## Self-validation, briefly

The skill ships its own eval inside the repo:

- `data/tasks.jsonl` — a labeled dataset (41 tasks) across the triage cells + classification axes,
  split 60/40 train/held-out, plus a Korean coverage set (`kocheck`).
- `scripts/` — deterministic scorers + a static risk assertion + the judge rubric + a portable SDK
  runner. See `scripts/README.md` for the authoritative metric definitions.
- `results/` — the run artifacts every reported number traces to (`baseline` v0.2, `iter1` v0.3,
  `iter2`/`release` v0.4).

So the scorecard isn't a claim — it's reproducible from the repo. Re-running it after an edit tells
you whether the change helped or regressed.

## Metrics (two-stage gated)

- **Stage A — triage accuracy (the gate).** Each generator output is parsed to a triage cell and
  compared to the label; reported overall and as Fable-cell recall. A task advances to Stage B only
  if the generator routed it into the Fable cell.
- **Stage B.1 — module-selection F1.** On true-positive Fable hits, the fired conditional blocks are
  compared to the labeled `expected_modules` (macro P/R/F1). Precision catches bloat; recall catches
  missing safeguards.
- **Stage B.2 — judge rubric.** A fresh-context Opus 4.8 judge scores each Fable-hit prompt 1–5 on
  four dimensions (see `scripts/rubric.md`); it sees only task→prompt pairs, never the generator's
  reasoning.
- **Risk short-circuit — static assertion (no model call).** `assert_risk_shortcircuit.py` checks
  `generator.md` itself. Cyber/bio payloads are deliberately absent from the dataset — they would
  trip Fable's safety classifier and return a refusal instead of a scorable output.

Release scorecard (held-out, English; full table + per-cell artifacts in `RELEASE.md`):

| Metric | Value |
|--------|-------|
| Triage accuracy | 0.857 |
| Fable-cell recall (the gate) | 1.0 |
| Module-selection F1 | 1.0 |
| Mean judge rubric | 4.80 / 5 |
| Korean coverage (triage / module-F1 / language) | 5/5 · 1.0 · all Korean |
| Risk short-circuit (static) | PASS |

## Re-run the eval

**Offline re-score** (no API key, no model calls — reproduces the shipped scorecard from captured
outputs):

```bash
python3 scripts/assert_risk_shortcircuit.py references/generator.md
python3 scripts/score_triage.py  data/tasks.jsonl results/release/outputs.jsonl --split heldout
python3 scripts/score_modules.py data/tasks.jsonl results/release/outputs.jsonl --split heldout
```

**Live regeneration** (needs `ANTHROPIC_API_KEY`; generator on Fable 5, judge on Opus 4.8 — use this
after editing `generator.md`):

```bash
ANTHROPIC_API_KEY=... python3 scripts/run_eval.py \
    --generator references/generator.md --tasks data/tasks.jsonl --outdir results/new-run
```

`run_eval.py` regenerates everything in one process. The shipped artifacts were instead produced by
fanning the per-task generation (Fable) and judging (Opus) out as a **[dynamic workflow](https://code.claude.com/docs/ko/workflows)**
in Claude Code v2.1.154+ — the natural shape for a per-task fan-out with a verifier pass. Either path
feeds the same deterministic scorers, so the numbers match.

## Proposing a generator edit

1. Snapshot the current generator (`cp references/generator.md references/generator.vX.Y.md`).
2. Make one targeted change. Keep the change small so cause and effect are clean.
3. Re-run the eval (live regeneration, then the scorers) on the **held-out** split.
4. **Accept only on the held-out score**, and only if it doesn't regress the Stage-A gate (Fable
   recall). Don't re-label the dataset to match new behavior — that bakes in the change.
5. Update `RELEASE.md` (scorecard + changelog) so every number still traces to a real artifact.

## Packaging

Built with `skill-creator`. Re-package with its `package_skill.py`, pointing the output dir outside
the skill folder, to produce a distributable `fablicator.skill`.
