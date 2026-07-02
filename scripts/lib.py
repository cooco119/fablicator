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


def _model_from_label_line(line: str):
    """Cell from a single 'Recommended model:'/'추천 모델:' line.

    The routed model is the FIRST model named after the label colon — a same-line
    explanation may also mention other models ('... not a Fable-cell task', 'Fable
    would be overkill'), so a bare substring test misreads the route. Sonnet routes
    to the short×dynamic escalate cell only on an explicit escalation keyword
    ('escalate' / '에스컬'), not merely because Opus is mentioned.
    """
    low = line.lower()
    after = low.split(":", 1)[1] if ":" in low else low

    def idx(tok):
        i = after.find(tok)
        return i if i != -1 else len(after) + 1

    order = sorted(["fable", "sonnet", "opus"], key=idx)
    routed = order[0] if idx(order[0]) <= len(after) else None
    if routed == "fable":
        return "fable"
    if routed == "opus":
        return "opus"
    if routed == "sonnet":
        return "sonnet-escalate" if ("escalate" in low or "에스컬" in line) else "sonnet"
    return None


def parse_cell(output: str) -> str:
    """Infer the triage cell from the output header. Returns a CELLS value or 'unknown'.

    Two formats are supported so old run artifacts keep scoring after format changes:
    (1) the v0.4 user-facing format, whose labeled 'Recommended model:'/'추천 모델:' line
        is authoritative (works in any language; model names stay canonical English); and
    (2) the older 'TRIAGE: … → <Model>' verdict, parsed by the ROUTED model — the first
        model named after the routing arrow ('->' / U+2192), since non-Fable verdicts say
        '… (not Fable)' and a bare substring test would misread that as a Fable hit.
    """
    header, _ = split_header_body(output)

    # (1) v0.4 labeled format — the recommended-model line wins.
    for line in header.splitlines():
        low = line.lower()
        if "recommended model" in low or "추천 모델" in line or "추천모델" in line:
            cell = _model_from_label_line(line)
            if cell:
                return cell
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


def detect_lang(output: str) -> str:
    """'ko' if the user-facing wrapper (header before the prompt fence) contains Hangul,
    else 'en'. Used to check that replies match the task's language."""
    header, _ = split_header_body(output)
    return "ko" if re.search(r"[가-힣]", header) else "en"


def load_tasks(path) -> list:
    """Load tasks from a JSONL file.

    Each non-empty line must be valid JSON with at least an ``id`` key.
    Raises with file path and line number on malformed input so the caller
    can locate the problem instead of seeing a bare JSONDecodeError.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Tasks file not found: {p}")
    tasks = []
    for lineno, line in enumerate(p.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{p}:{lineno}: invalid JSON: {exc}") from exc
        if "id" not in rec:
            raise ValueError(f"{p}:{lineno}: record missing required 'id' key")
        tasks.append(rec)
    return tasks


def load_outputs(path) -> dict:
    """outputs.jsonl -> {id: raw_output_string}.

    Raises with file path and line number on malformed records so the caller
    sees which line is broken.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Outputs file not found: {p}")
    out = {}
    for lineno, line in enumerate(p.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{p}:{lineno}: invalid JSON: {exc}") from exc
        if "id" not in rec:
            raise ValueError(f"{p}:{lineno}: record missing required 'id' key")
        if "output" not in rec:
            raise ValueError(f"{p}:{lineno}: record {rec['id']!r} missing required 'output' key")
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
