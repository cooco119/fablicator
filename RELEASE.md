# Fablicator — Release Scorecard

> Status: **NOT YET MEASURED.** No automated eval has been run against this version.
> The only measurement so far is a manual in-session dry-run (N=10, triage only, Opus-graded):
> triage 10/10 after the Step-0 risk-pre-check patch. That is a sanity check, not a release metric —
> small N, single grader, Stage A only. Do not cite it as validation.

To produce real release numbers, run `references/eval-loop.md` in Claude Code with `skill-creator`
available, then fill the table below from the held-out run artifacts.

| Metric (held-out split)        | Baseline | Current | Target |
|--------------------------------|----------|---------|--------|
| Stage A — triage accuracy      | —        | —       | TBD    |
| Stage A — Fable-cell recall    | —        | —       | TBD    |
| Stage B — module-selection F1  | —        | —       | TBD    |
| Stage B — mean judge rubric    | —        | —       | TBD    |

Every cell above must point to a run-artifact file (results JSON / confusion matrix / judge
transcript). Leave a cell as `—` rather than estimating it.

## Changelog

- **v0.1** — Initial generator: Step 0 triage (path × length matrix) + conditional prompt skeleton
  with autonomous-stabilization modules.
- **v0.2** — Added Step-0 risk pre-check that short-circuits cyber/bio tasks to Opus 4.8 + fallback
  before the matrix. Fix found by a fan-out dry-run (a CVE-exploit task had fallen through to
  Sonnet→Opus). Also: tightened the `## Checkpoints` trigger to fire on `supervision == async`, and
  added the "don't store what the repo already records" clause to `## Memory`.
