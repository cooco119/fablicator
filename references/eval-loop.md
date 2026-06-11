# Execution Prompt — Eval-and-Improve Loop for the Fable Prompt Generator

**TRIAGE:** `long × dynamic → Fable 5 ✓` (Fable must design the eval methodology — open route; multi-iteration — long).
**Classification:** horizon=`multi-day-autonomous` · supervision=`async` · kind=`mixed` (research + coding + ops) · risk=`none` · spec=`ambiguous`.
**Effort:** `xhigh` — the quality of every downstream prompt depends on this generator; first-pass methodology rigor matters more than cost.

Run this in Claude Code with the `skill-creator` skill available. The system under test (SUT) is the prompt generator at `<GENERATOR_PATH>` (`fable-prompt-generator.md`). The deliverable is an improved, **measured** generator packaged as a deployable `.skill`.

---

```
## Intent
I built a meta-prompt — a "Fable prompt generator" — that takes a raw task and either (a) triages it
to the right model, or (b) assembles a Fable execution prompt from conditional modules. I want you to
treat that generator as a system under test: design an evaluation for it, measure it, improve it
through a tight loop, and package the validated result as a deployable Claude Skill so I and others
can reuse it. The generator's quality compounds across every prompt it ever produces, so rigor here
pays off many times over. With that in mind: design the experiment, run the eval, improve the
generator, and ship a skill.

## Task
The SUT is the generator at <GENERATOR_PATH>. It maps a raw task description to one of:
  - a TRIAGE verdict that routes the task away from Fable (Sonnet / Sonnet→Opus / Opus-or-split), or
  - a Fable execution prompt assembled from ALWAYS blocks + fired CONDITIONAL blocks.

Design a fan-out experiment — spread many task intents across a taxonomy, run each through the
generator, and score with a two-stage gated metric — then an improvement loop, then a skill:

  1. Intent fan-out (dataset). The experiment is a FAN-OUT: spread a wide range of task intents across
     a deliberate taxonomy, run each through the generator, and score the result. Cover, as the
     taxonomy axes:
       - all four triage cells: short×structured, short×dynamic, long×structured, long×dynamic;
       - the RISK short-circuit: cyber/bio-touching tasks (correct output = route to Opus 4.8 + fallback,
         NOT a Fable prompt — this must win over path×length);
       - length-ambiguous PAIRS: the same intent phrased once as short and once as long, to test that
         the generator actually responds to the length signal rather than the topic;
       - mixed-route tasks (some structured legs, some dynamic);
       - well-specified-but-long and ambiguous-but-short (to keep `path` from collapsing into `spec`);
       - tasks that should trip each individual conditional module (async, multi-day, ops/infra, etc.).
     For each task record ground truth: the correct triage outcome, and (for Fable-cell tasks) the set
     of conditional modules that SHOULD fire. Derive labels from the guide's rules and the generator's
     matrix — NOT from what the generator currently outputs (that bakes in current behavior). Aim for
     balanced coverage per cell, not a random mix, so per-cell accuracy is measurable.

  2. Metrics — TWO STAGES, with Stage A as the gate (this is the structure you want):
     STAGE A — Triage performance (scored on EVERY task):
        - exact triage-outcome match + a confusion matrix across the cells (incl. the risk route).
        - This is the gate. A task only advances to Stage B if the generator triaged it INTO the
          Fable cell. Automatable, cheapest, highest signal — run it first.
     STAGE B — Generated-prompt quality (scored ONLY on Fable-hit tasks):
        b1. Module-selection precision/recall/F1 — fired-vs-expected conditional blocks. Precision
            catches bloat; recall catches missing safeguards. Automatable.
        b2. LLM-judge rubric (1–5 per dimension) over the assembled prompt: intent captured,
            definition-of-done observable, safeguards correct (NO reasoning-reproduction instruction;
            the 4 autonomous-stabilization items present when async/long), and no padding.
     Report Stage A and Stage B separately. Note the asymmetry: a generator that mis-triages a true
     Fable task to Sonnet scores a Stage-A miss AND forfeits its Stage-B opportunity — so Stage-A
     recall on the Fable cell is doubly important. Track false-negatives on the Fable cell explicitly.

  3. Loop. Baseline-eval the current generator. Cluster the failures (which cell mis-predicts? which
     module over/under-fires? which rubric dimension is lowest?). Propose ONE minimal edit to the
     generator targeting the largest cluster (one change per iteration, so cause and effect are clean).
     Re-eval. Accept an edit only if it improves the held-out split without regressing it elsewhere.
     Stop on convergence (no held-out gain for K rounds) or an iteration budget. Keep every version.
     (Worked example of one full cycle: a fan-out surfaced that the generator had no risk branch in
     Step 0 — a cyber task fell through to Sonnet→Opus. The fix was a Step-0 risk pre-check that
     short-circuits to Opus 4.8 before the matrix. That is the shape of edit each iteration produces.)

  4. Ship. Package the validated generator as a skill (see "Skill deliverable" below).

Before building, give me a short plan and a SHORT list of clarifying questions on decisions only I can
make: dataset size/budget, the judge model, and the acceptance threshold for shipping. Then proceed.

## Definition of done
Observable, not asserted:
  - An eval harness that runs end-to-end and writes per-task results + aggregate scores to disk.
  - A labeled dataset, split into train/held-out, with a written rationale per label.
  - A scorecard showing baseline vs. final on the HELD-OUT split: triage accuracy, module-F1, mean
    rubric score — every number traceable to a run artifact on disk.
  - A packaged `.skill` whose held-out scores meet the threshold we agree on, containing the eval
    harness so it is self-validating (re-runnable to prove future edits don't regress).
  - A changelog mapping each accepted generator edit to the failure cluster it fixed and its score delta.
Done = the skill is packaged and its scorecard is demonstrated to me from real run artifacts.

## Scope boundaries
Lean on skill-creator's existing machinery (train/held-out split, run_loop, eval-viewer,
package_skill) rather than building a parallel harness. Do the simplest thing that measures the
generator honestly. Don't add a web UI, a config system, or support for models beyond the four in the
matrix. When I'm reasoning about methodology rather than asking for a change, the deliverable is your
assessment — report it and stop.

## Verification
Grade with a FRESH-CONTEXT judge, and use a different model than the one being tested (Opus 4.8 as
judge) so the generator never grades its own output. Independently re-label a sample of the dataset
with a fresh-context labeler and report label-agreement; if agreement is low, the dataset — not the
generator — is the problem, fix that first. At the end of each iteration, verify the accepted edit
against the held-out split with the fresh-context judge before keeping it.

## Progress grounding
NEVER report a metric you did not compute from an actual eval run — fabricated or estimated scores
make the entire loop worthless. Every number in every update must point to a file on disk (a results
JSON, a confusion matrix, a judge transcript). If a layer hasn't run yet, say "not measured," not a
guess. If the judge errored on some tasks, report the coverage, not an extrapolation.

## Checkpoints
Pause for me only when the work genuinely requires it: (a) before overwriting the generator file —
always write a new version and keep the prior one, never destroy the only copy; (b) a real change to
the eval methodology after we've agreed it; (c) shipping a skill whose held-out score is BELOW the
agreed threshold (don't ship-and-hope); (d) input only I can give. Route everything else through.

## Autonomous reminder
You operate autonomously across long stretches I'm not watching, so "Shall I run the next iteration?"
just blocks the work — run it. Reversible actions (generating data, running evals, proposing and
testing edits, writing versions) proceed without asking; only the checkpoint cases above stop you.
Before ending a turn, check your last paragraph: if it's a plan, a question, or an "I'll next…"
promise, do that work now with tool calls. End a turn only when a milestone is met, a checkpoint
blocks you, or you need a decision only I can make.

## Delegation
Parallelize independent workstreams with subagents: dataset generation, harness wiring, and the judge
can progress at once. Prefer async orchestration over blocking on the slowest. Use long-lived
subagents that hold context across an iteration. The judge subagent must stay context-isolated from
the generator's output history.

## Memory
Record lessons in <MEMORY_PATH>. One lesson per file, one-line summary on top: which failure clusters
recurred, which generator edits helped vs. regressed and by how much, dataset-labeling pitfalls, judge
disagreements. Don't store what the repo or this run already records — notes are for hard-won lessons,
not a transcript. Update existing notes instead of duplicating; delete notes proven wrong. Check this
store before re-attempting an edit class you've already tried.

## Communication
Lead every update with the outcome: the first sentence says what the held-out scores now are or what
the largest remaining failure cluster is. Since I'm away while it runs, your message is my first look
— write it as a plain-language re-grounding, not a continuation of your working thread. No arrow
chains, no invented labels, no references to reasoning I never saw. Give each artifact (a results
file, a scorecard, the .skill path) its own clause. Surface anything I must act on — a threshold
decision, a methodology question — at the top, not buried.

## Anti-overplan
When you have enough to act, act. Don't re-derive the metric definitions each iteration or re-survey
harness options you've ruled out. If you're weighing an implementation choice, pick one and give me
the reasoning in a line — reserve full comparisons for decisions that are genuinely mine.

## Skill deliverable
Use the skill-creator skill to package the validated generator. The skill directory:
  - SKILL.md — a PUSHY description so it triggers reliably: it should fire whenever someone wants to
    turn a task into a Fable/agent prompt, pick a model for an agentic task, or set up an autonomous
    run — even if they don't say "prompt generator." Body = the triage + assembly workflow.
  - references/ — the validated generator (triage + skeleton) as a reference file.
  - scripts/ + the eval set — ship the harness and dataset INSIDE the skill so it is self-validating:
    anyone can re-run the eval to confirm a future edit didn't regress it. This regression-safety is
    the point.
  - A scorecard (in SKILL.md or RELEASE.md): held-out triage accuracy, module-F1, mean rubric score
    at release, each traceable to a run artifact.
  - Run package_skill.py and give me the .skill path.
```

---

## Operator notes (Claude Code)

- Launch with `skill-creator` available; the loop leans on its `run_loop` (60/40 split, **best selected by held-out score** — the built-in overfitting guard) and `package_skill.py`.
- `<GENERATOR_PATH>` → your `fable-prompt-generator.md`; `<MEMORY_PATH>` → loom notes dir.
- If a long run stalls (states intent, no tool call), reply `continue` or `go ahead end to end` — runtime unstick, not a prompt change.
- The three pinned non-negotiables — **(1)** every metric traces to a real run artifact, **(2)** accept on held-out only, **(3)** an independent Opus judge that never sees the generator's own reasoning — are what keep an eval loop from quietly optimizing itself into a lie. They map onto the Progress-grounding, Verification, and Checkpoints blocks respectively.

## Why this is itself a Fable-cell task

It passes the generator's own Step 0: the eval *methodology* is an open route Fable has to design (dynamic), and the iterate-to-convergence loop is long. A short, structured "just run these 5 assertions" version would route to Sonnet instead — so if you ever want a cheap regression check rather than a full methodology design, that smaller task is a different cell.
