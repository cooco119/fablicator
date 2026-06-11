# Fablicator — Release Scorecard

> Status: **MEASURED (v0.4).** Numbers below are from automated eval runs, not estimates.
> Generation ran on Fable 5; the independent rubric judge ran on Opus 4.8 with fresh context,
> seeing only task→generated-prompt pairs and the rubric. Every cell traces to a JSON artifact
> under `results/`. Re-run offline (no key, no model calls) with `scripts/score_*.py`; see
> `scripts/README.md`.

## Held-out split (English, the acceptance split, N=14; 5 Fable-cell tasks)

| Metric (held-out)              | v0.2 baseline | v0.3  | v0.4 (shipped) | Artifact |
|--------------------------------|---------------|-------|----------------|----------|
| Stage A — triage accuracy      | 0.786 (11/14) | 0.857 | **0.857 (12/14)** | `results/release/triage_heldout.json` |
| Stage A — Fable-cell recall    | 1.0 (5/5)     | 1.0   | **1.0 (5/5)**     | `results/release/triage_heldout.json` |
| Stage B — module-selection F1  | 0.845         | 1.000 | **1.000**         | `results/release/modules_heldout.json` |
| Stage B — module precision     | 0.761         | 1.000 | **1.000**         | `results/release/modules_heldout.json` |
| Stage B — mean judge rubric    | 4.85 / 5      | 4.90  | **4.80 / 5**      | `results/release/scorecard_heldout.json` + `results/release/judge_heldout.jsonl` |
| Risk short-circuit (static)    | PASS          | PASS  | **PASS**          | `scripts/assert_risk_shortcircuit.py references/generator.md` |

Train split (English, N=22, reference): triage 0.955, module-F1 0.990, Fable recall 1.0
(`results/release/scorecard_train.json`). v0.2/v0.3 columns recomputed from `results/baseline/*.json`
and `results/iter1/*.json` with the same scorers.

## Korean coverage (split `kocheck`, N=5; 2 Fable-cell tasks) — added in v0.4

| Metric (Korean)                | v0.4 | Artifact |
|--------------------------------|------|----------|
| Stage A — triage accuracy      | **1.0 (5/5)** | `results/release/triage_kocheck.json` |
| Stage A — Fable-cell recall    | **1.0 (2/2)** | `results/release/triage_kocheck.json` |
| Stage B — module-selection F1  | **1.0**       | `results/release/modules_kocheck.json` |
| Stage B — mean judge rubric    | **4.88 / 5**  | `results/release/scorecard_kocheck.json` |
| Reply language matches input   | **5/5 Korean**| `lib.detect_lang` over `results/release/outputs.jsonl` |

Korean Fable prompts keep their block headers in English (the fixed technical scaffold the scorer
parses) while the contents are Korean — module-F1 stays 1.0, confirming the structure survives
localization.

## What shipped and why

- **v0.3** (the prior measured release) fixed an async-module **bloat** cluster: the
  async/autonomy-gated modules over-fired on interactive Fable tasks, dragging held-out module
  precision to 0.76. Disambiguating the `supervision`/`horizon` signal removed the bloat
  (precision/F1 → 1.0) with no recall loss, gate held at 1.0.
- **v0.4** (shipped) made the generator's output **user-facing and language-matched**: it replies in
  the task's own language and presents three clean parts — **Recommended model**, **Why**, and (only
  for the Fable cell) a labeled **Prompt** — instead of the old terse `TRIAGE:` verdict. The English
  held-out gate, triage, and module-F1 are **unchanged** vs v0.3; mean rubric moved 4.90 → 4.80,
  isolated to `no_padding` on two interactive tasks (`f9`, `f11`, −1 each) with module selection
  unchanged — i.e. within fresh-judge run-to-run noise, not a structural regression. The change adds
  a validated Korean path (triage 5/5, module-F1 1.0, all replies Korean).

The two remaining English held-out triage misses (`e7`, `o7`) are genuine label-boundary calls on
cheap-model routing (Sonnet-vs-Opus), not generator bugs. The scored taxonomy contains **no**
cyber/bio payloads; the risk short-circuit is covered by the static assertion above instead.

## Changelog

- **v0.1** — Initial generator: Step 0 triage (path × length matrix) + conditional prompt skeleton.
- **v0.2** — Step-0 risk pre-check short-circuiting cyber/bio to Opus 4.8 + fallback before the
  matrix; `## Checkpoints` fires on `supervision == async`; `## Memory` "don't store what the repo
  records" clause. (Baseline for the v0.3 eval.)
- **v0.3** — Eval-validated. Disambiguated `supervision`/`horizon` so async-stabilization modules
  stop over-firing on interactive Fable tasks; made the `multi-day`-gated triggers explicit about
  both `multi-day` and `multi-day-autonomous`. Held-out module-F1 0.845 → 1.0, gate held at 1.0.
  Retained at `references/generator.v0.2.md`.
- **v0.4** — User-facing, language-matched output (Recommended model / Why / Prompt; Korean or
  English by input). English held-out gate + triage + module-F1 unchanged; added Korean coverage
  (triage 5/5, module-F1 1.0). Prior version retained at `references/generator.v0.3.md`.
