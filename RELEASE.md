# Fablicator — Release Scorecard

> Status: **MEASURED (v0.3).** Numbers below are from an automated eval run, not estimates.
> Generation ran on Fable 5; the independent rubric judge ran on Opus 4.8 with fresh context,
> seeing only task→generated-prompt pairs and the rubric. Every cell traces to a JSON artifact
> under `results/`. Re-run offline with `scripts/score_*.py` (see `scripts/README.md`).

## Held-out split (the acceptance split, N=14; 5 Fable-cell tasks)

| Metric (held-out)              | Baseline v0.2 | Shipped v0.3 | Artifact |
|--------------------------------|---------------|--------------|----------|
| Stage A — triage accuracy      | 0.786 (11/14) | **0.857 (12/14)** | `results/release/triage_heldout.json` |
| Stage A — Fable-cell recall    | 1.0 (5/5)     | **1.0 (5/5)**     | `results/release/triage_heldout.json` |
| Stage B — module-selection F1  | 0.845         | **1.000**         | `results/release/modules_heldout.json` |
| Stage B — module precision     | 0.761         | **1.000**         | `results/release/modules_heldout.json` |
| Stage B — module recall        | 1.000         | **1.000**         | `results/release/modules_heldout.json` |
| Stage B — mean judge rubric    | 4.85 / 5      | **4.90 / 5**      | `results/release/scorecard_heldout.json` + `results/release/judge_heldout.jsonl` |
| Risk short-circuit (static)    | PASS          | **PASS**          | `scripts/assert_risk_shortcircuit.py references/generator.md` |

Judge coverage on held-out Fable hits: 5/5. Baseline column recomputed from
`results/baseline/*.json` with the same scorers, for an apples-to-apples delta.

Train split (N=22, for reference): triage 0.909 → 0.955; module-F1 0.843 → 0.990;
Fable recall 1.0 → 1.0 (`results/release/scorecard_train.json`).

## What shipped and why

The accepted v0.3 edit disambiguated the `supervision` axis (classify `async` only on explicit
unattended/offline/autonomous signals; default `interactive` otherwise) and added a plain
`multi-day` horizon value distinct from `multi-day-autonomous`. Baseline bloat — the
async/autonomy-gated modules (Autonomous reminder, Communication, Progress grounding, Checkpoints,
Memory) over-firing on **interactive** Fable tasks — drove held-out module precision down to 0.76.
The fix removed that bloat (precision → 1.0) with no recall loss, so module-F1 → 1.0 and the
bloat-sensitive `no_padding` rubric dimension rose 4.4 → 4.6. The triage matrix was deliberately
**not** touched: the Stage-A gate (Fable recall) was already perfect, so editing it would risk the
gate for no measured gain.

The two remaining held-out triage misses (`e7`, `o7`) are genuine label-boundary calls on
Sonnet-vs-Opus routing (a "trim one docker layer" task and a "documented batch script" task whose
duration is ambiguous), not generator bugs. They are reported, not papered over. The scored
taxonomy contains **no** cyber/bio payloads — the risk short-circuit is covered by the static
assertion above instead, so the path stays under regression without sending risky text to Fable.

## Changelog

- **v0.1** — Initial generator: Step 0 triage (path × length matrix) + conditional prompt skeleton
  with autonomous-stabilization modules.
- **v0.2** — Added Step-0 risk pre-check that short-circuits cyber/bio tasks to Opus 4.8 + fallback
  before the matrix; tightened `## Checkpoints` to fire on `supervision == async`; added the
  "don't store what the repo already records" clause to `## Memory`. (Baseline for the v0.3 eval.)
- **v0.3** — **Eval-validated release.** Disambiguated the `supervision`/`horizon` signal so the
  async-stabilization modules no longer over-fire on interactive Fable tasks; made the
  `multi-day`-gated skeleton triggers explicit about both `multi-day` and `multi-day-autonomous`.
  Fixes the held-out module-precision/F1 cluster (0.76/0.845 → 1.0/1.0) with the Stage-A gate held
  at 1.0. Prior version retained at `references/generator.v0.2.md`.
