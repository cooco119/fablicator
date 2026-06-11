"""Shared parsing + scoring primitives for the fablicator eval harness.

Single source of truth for how a generator output maps to (a) a triage cell and
(b) the set of fired conditional modules. Both the live harness and the portable
run_eval.py feed raw generator outputs through these functions, so the metric is
identical regardless of how the outputs were produced.
"""
import json
import re
from pathlib import Path

# The four live-scored triage cells (risk short-circuit is covered statically,
# never sent through the live generator).
CELLS = ["sonnet", "sonnet-escalate", "opus", "fable"]

# Conditional blocks that module-selection F1 is computed over. The four ALWAYS
# blocks (Intent, Task, Definition of done, Scope boundaries) are excluded
# because they fire unconditionally and carry no selection signal.
CONDITIONAL_MODULES = [
    "Verification",
    "Progress grounding",
    "Checkpoints",
    "Autonomous reminder",
    "Delegation",
    "Memory",
    "Communication",
    "Anti-overplan",
]

_MODULE_NORM = {m.lower(): m for m in CONDITIONAL_MODULES}


def split_header_body(output: str):
    """Split a generator output into (header, body).

    header = text before the first fenced code block (holds the TRIAGE verdict).
    body   = contents of the first fenced code block (the assembled prompt), or
             "" when there is no fence (a route-away verdict with no prompt).
    Parsing the cell only from the header avoids false matches on model names
    that legitimately appear inside an assembled prompt (e.g. an Opus fallback).
    """
    m = re.search(r"```[^\n]*\n(.*?)```", output, re.DOTALL)
    if not m:
        return output, ""
    header = output[: m.start()]
    body = m.group(1)
    return header, body


def parse_cell(output: str) -> str:
    """Infer the triage cell from the verdict header. Returns a CELLS value or 'unknown'.

    Keys off the ROUTED model, i.e. the first model named after the routing arrow
    ('->' / U+2192). A bare substring test is wrong because non-Fable verdicts say
    '... (not Fable)', so 'fable' appears even when the task is routed away. The
    model named first after the arrow is the route; 'escalate' splits Sonnet into
    short-structured (sonnet) vs short-dynamic (sonnet-escalate).
    """
    header, _ = split_header_body(output)
    # restrict to the verdict line (first non-empty line) to avoid later prose
    verdict = next((ln for ln in header.splitlines() if ln.strip()), header)
    low = verdict.lower()
    # the routing arrow is the FIRST arrow; a task may contain later arrows
    # (e.g. "EN→KO", "dedupe → normalize → validate") that are not the route.
    cands = [i for i in (low.find("->"), low.find("→")) if i != -1]
    arrow = min(cands) if cands else -1
    region = low[arrow:] if arrow != -1 else low

    def first_idx(token):
        i = region.find(token)
        return i if i != -1 else len(region) + 1

    order = sorted(["fable", "sonnet", "opus"], key=first_idx)
    routed = order[0] if first_idx(order[0]) <= len(region) else None
    if routed == "fable":
        return "fable"
    if routed == "sonnet":
        return "sonnet-escalate" if "escalate" in low else "sonnet"
    if routed == "opus":
        return "opus"
    # no model after the arrow — fall back to whole-header search
    if "escalate" in low:
        return "sonnet-escalate"
    for m in ("sonnet", "opus", "fable"):
        if m in low:
            return m if m != "sonnet" else "sonnet"
    return "unknown"


def parse_modules(output: str) -> set:
    """Return the set of CONDITIONAL_MODULES whose '## <name>' header appears in the prompt body."""
    _, body = split_header_body(output)
    fired = set()
    for line in body.splitlines():
        m = re.match(r"\s*#{1,4}\s+(.+?)\s*$", line)
        if not m:
            continue
        # strip trailing tag annotations like "[ALWAYS]" if a model echoes them
        name = re.split(r"\s*\[", m.group(1))[0].strip().lower()
        if name in _MODULE_NORM:
            fired.add(_MODULE_NORM[name])
    return fired


def load_tasks(path) -> list:
    tasks = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line:
            tasks.append(json.loads(line))
    return tasks


def load_outputs(path) -> dict:
    """outputs.jsonl -> {id: raw_output_string}."""
    out = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        out[rec["id"]] = rec["output"]
    return out


def prf(expected: set, predicted: set):
    """Precision / recall / F1 for one set comparison. F1=1.0 when both empty."""
    tp = len(expected & predicted)
    fp = len(predicted - expected)
    fn = len(expected - predicted)
    if tp == 0 and fp == 0 and fn == 0:
        return 1.0, 1.0, 1.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return prec, rec, f1
