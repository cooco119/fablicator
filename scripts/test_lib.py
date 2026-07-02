"""Unit tests for lib.py — parsing + scoring primitives."""
import json
import textwrap

import pytest

import lib


# ---------------------------------------------------------------------------
# split_header_body
# ---------------------------------------------------------------------------

class TestSplitHeaderBody:
    def test_no_fence(self):
        text = "**Recommended model:** Sonnet 4.6\n\n**Why:** Short task."
        header, body = lib.split_header_body(text)
        assert header == text
        assert body == ""

    def test_with_fence(self):
        text = textwrap.dedent("""\
            **Recommended model:** Fable 5

            **Why:** Long dynamic task.

            ```
            ## Intent
            Do something big.
            ```
        """)
        header, body = lib.split_header_body(text)
        assert "Fable 5" in header
        assert "## Intent" in body
        assert "```" not in body

    def test_fence_with_language_tag(self):
        text = "Header\n```markdown\nBody content\n```"
        header, body = lib.split_header_body(text)
        assert header == "Header\n"
        assert body == "Body content\n"

    def test_multiple_fences_returns_first(self):
        text = "Header\n```\nFirst body\n```\n\n```\nSecond body\n```"
        header, body = lib.split_header_body(text)
        assert body == "First body\n"

    def test_empty_body_fence(self):
        text = "Header\n```\n```"
        header, body = lib.split_header_body(text)
        assert header == "Header\n"
        assert body == ""


# ---------------------------------------------------------------------------
# _model_from_label_line (private but critical for parse_cell)
# ---------------------------------------------------------------------------

class TestModelFromLabelLine:
    def test_fable(self):
        assert lib._model_from_label_line("**Recommended model:** Fable 5") == "fable"

    def test_sonnet(self):
        assert lib._model_from_label_line("**Recommended model:** Sonnet 4.6") == "sonnet"

    def test_opus(self):
        assert lib._model_from_label_line("**Recommended model:** Opus 4.8") == "opus"

    def test_sonnet_escalate_english(self):
        assert lib._model_from_label_line("**Recommended model:** Sonnet 4.6 (escalate to Opus if stalled)") == "sonnet-escalate"

    def test_sonnet_escalate_korean(self):
        assert lib._model_from_label_line("**추천 모델:** Sonnet 4.6 (에스컬레이션)") == "sonnet-escalate"

    def test_korean_label_fable(self):
        assert lib._model_from_label_line("**추천 모델:** Fable 5") == "fable"

    def test_no_model_returns_none(self):
        assert lib._model_from_label_line("**Recommended model:** Unknown Model X") is None

    def test_fable_mentioned_second_not_picked(self):
        # Sonnet appears first; Fable in explanation shouldn't override
        assert lib._model_from_label_line("**Recommended model:** Sonnet 4.6 — not a Fable task") == "sonnet"

    def test_opus_mentioned_in_explanation(self):
        # Fable appears first, Opus in explanation
        assert lib._model_from_label_line("**Recommended model:** Fable 5 (Opus fallback)") == "fable"


# ---------------------------------------------------------------------------
# parse_cell
# ---------------------------------------------------------------------------

class TestParseCell:
    def test_v04_sonnet(self):
        output = "**Recommended model:** Sonnet 4.6\n\n**Why:** Short task."
        assert lib.parse_cell(output) == "sonnet"

    def test_v04_fable(self):
        output = "**Recommended model:** Fable 5\n\n**Why:** Long dynamic.\n\n```\n## Intent\nDo it.\n```"
        assert lib.parse_cell(output) == "fable"

    def test_v04_opus(self):
        output = "**Recommended model:** Opus 4.8\n\n**Why:** Long structured task."
        assert lib.parse_cell(output) == "opus"

    def test_v04_sonnet_escalate(self):
        output = "**Recommended model:** Sonnet 4.6 (escalate to Opus if stalled)\n\n**Why:** Short dynamic."
        assert lib.parse_cell(output) == "sonnet-escalate"

    def test_v04_korean_fable(self):
        output = "**추천 모델:** Fable 5\n\n**이유:** 장기 동적 작업.\n\n```\n## Intent\n작업.\n```"
        assert lib.parse_cell(output) == "fable"

    def test_v04_korean_label_no_space(self):
        output = "**추천모델:** Sonnet 4.6\n\n**이유:** 짧은 작업."
        assert lib.parse_cell(output) == "sonnet"

    def test_old_triage_format_fable(self):
        output = "TRIAGE: long x dynamic → Fable 5\n\nPrompt follows."
        assert lib.parse_cell(output) == "fable"

    def test_old_triage_format_sonnet(self):
        output = "TRIAGE: short x structured -> Sonnet 4.6"
        assert lib.parse_cell(output) == "sonnet"

    def test_old_triage_format_opus(self):
        output = "TRIAGE: long x structured → Opus 4.8"
        assert lib.parse_cell(output) == "opus"

    def test_old_triage_format_sonnet_escalate(self):
        output = "TRIAGE: short x dynamic -> Sonnet 4.6 escalate to Opus"
        assert lib.parse_cell(output) == "sonnet-escalate"

    def test_unknown_when_no_model(self):
        output = "I don't know what to recommend."
        assert lib.parse_cell(output) == "unknown"

    def test_fable_in_prompt_body_not_header(self):
        # Fable mentioned only inside the code fence (prompt body), header says Sonnet
        output = "**Recommended model:** Sonnet 4.6\n\n```\nFable 5 is overkill here.\n```"
        assert lib.parse_cell(output) == "sonnet"

    def test_fallback_whole_header_search(self):
        # No arrow, no label line, just mentions a model
        output = "This is an opus task."
        assert lib.parse_cell(output) == "opus"

    def test_fallback_escalate_keyword_no_model(self):
        # "escalate" alone (no model name) -> sonnet-escalate
        output = "escalate if stalled."
        assert lib.parse_cell(output) == "sonnet-escalate"

    def test_escalate_with_opus_returns_opus(self):
        # opus is the first model found, so it wins over the escalate keyword
        output = "escalate to opus if stalled."
        assert lib.parse_cell(output) == "opus"


# ---------------------------------------------------------------------------
# parse_modules
# ---------------------------------------------------------------------------

class TestParseModules:
    def test_no_fence_returns_empty(self):
        output = "**Recommended model:** Sonnet 4.6\n\n**Why:** Short task."
        assert lib.parse_modules(output) == set()

    def test_single_module(self):
        output = "Header\n```\n## Verification\nCheck it.\n```"
        assert lib.parse_modules(output) == {"Verification"}

    def test_multiple_modules(self):
        output = "Header\n```\n## Verification\nCheck.\n## Delegation\nDelegate.\n## Memory\nRemember.\n```"
        assert lib.parse_modules(output) == {"Verification", "Delegation", "Memory"}

    def test_all_conditional_modules(self):
        modules = "\n".join(f"## {m}\nContent." for m in lib.CONDITIONAL_MODULES)
        output = f"Header\n```\n{modules}\n```"
        assert lib.parse_modules(output) == set(lib.CONDITIONAL_MODULES)

    def test_case_insensitive_header(self):
        output = "Header\n```\n## verification\nCheck.\n## DELEGATION\nDo.\n```"
        assert lib.parse_modules(output) == {"Verification", "Delegation"}

    def test_ignores_non_conditional_modules(self):
        output = "Header\n```\n## Intent\nMain task.\n## Task\nDo it.\n## Verification\nCheck.\n```"
        assert lib.parse_modules(output) == {"Verification"}

    def test_strips_tag_annotations(self):
        output = "Header\n```\n## Verification [ALWAYS]\nCheck.\n```"
        assert lib.parse_modules(output) == {"Verification"}

    def test_h3_and_h4_headers(self):
        output = "Header\n```\n### Checkpoints\nSave.\n#### Anti-overplan\nKeep lean.\n```"
        assert lib.parse_modules(output) == {"Checkpoints", "Anti-overplan"}


# ---------------------------------------------------------------------------
# detect_lang
# ---------------------------------------------------------------------------

class TestDetectLang:
    def test_english(self):
        output = "**Recommended model:** Sonnet 4.6\n\n**Why:** Short task."
        assert lib.detect_lang(output) == "en"

    def test_korean(self):
        output = "**추천 모델:** Fable 5\n\n**이유:** 장기 동적 작업."
        assert lib.detect_lang(output) == "ko"

    def test_korean_in_header_not_body(self):
        output = "**추천 모델:** Fable 5\n\n```\nEnglish prompt body.\n```"
        assert lib.detect_lang(output) == "ko"

    def test_korean_only_in_body_returns_en(self):
        output = "**Recommended model:** Fable 5\n\n```\n한국어 프롬프트.\n```"
        assert lib.detect_lang(output) == "en"


# ---------------------------------------------------------------------------
# load_tasks / load_outputs
# ---------------------------------------------------------------------------

class TestLoadTasks:
    def test_loads_jsonl(self, tmp_path):
        p = tmp_path / "tasks.jsonl"
        tasks = [
            {"id": "t1", "task": "Do X", "cell": "sonnet", "split": "train"},
            {"id": "t2", "task": "Do Y", "cell": "fable", "split": "heldout"},
        ]
        p.write_text("\n".join(json.dumps(t) for t in tasks))
        loaded = lib.load_tasks(p)
        assert len(loaded) == 2
        assert loaded[0]["id"] == "t1"
        assert loaded[1]["cell"] == "fable"

    def test_skips_blank_lines(self, tmp_path):
        p = tmp_path / "tasks.jsonl"
        p.write_text('{"id": "t1"}\n\n{"id": "t2"}\n\n')
        loaded = lib.load_tasks(p)
        assert len(loaded) == 2

    def test_empty_file(self, tmp_path):
        p = tmp_path / "tasks.jsonl"
        p.write_text("")
        assert lib.load_tasks(p) == []


class TestLoadOutputs:
    def test_loads_outputs(self, tmp_path):
        p = tmp_path / "outputs.jsonl"
        records = [
            {"id": "s1", "output": "**Recommended model:** Sonnet 4.6"},
            {"id": "f1", "output": "**Recommended model:** Fable 5\n\n```\n## Intent\nDo it.\n```"},
        ]
        p.write_text("\n".join(json.dumps(r) for r in records))
        loaded = lib.load_outputs(p)
        assert len(loaded) == 2
        assert "Sonnet" in loaded["s1"]
        assert "Fable" in loaded["f1"]

    def test_skips_blank_lines(self, tmp_path):
        p = tmp_path / "outputs.jsonl"
        p.write_text('{"id": "a", "output": "x"}\n\n{"id": "b", "output": "y"}\n')
        loaded = lib.load_outputs(p)
        assert len(loaded) == 2


# ---------------------------------------------------------------------------
# prf (precision / recall / F1)
# ---------------------------------------------------------------------------

class TestPrf:
    def test_both_empty(self):
        assert lib.prf(set(), set()) == (1.0, 1.0, 1.0)

    def test_perfect_match(self):
        s = {"Verification", "Delegation"}
        p, r, f1 = lib.prf(s, s)
        assert p == 1.0
        assert r == 1.0
        assert f1 == 1.0

    def test_precision_only(self):
        expected = set()
        predicted = {"Verification"}
        p, r, f1 = lib.prf(expected, predicted)
        assert p == 0.0
        assert r == 0.0  # no expected, 0 TP
        assert f1 == 0.0

    def test_recall_only(self):
        expected = {"Verification", "Delegation"}
        predicted = set()
        p, r, f1 = lib.prf(expected, predicted)
        assert p == 0.0
        assert r == 0.0
        assert f1 == 0.0

    def test_partial_overlap(self):
        expected = {"Verification", "Delegation", "Memory"}
        predicted = {"Verification", "Delegation", "Checkpoints"}
        p, r, f1 = lib.prf(expected, predicted)
        # TP=2, FP=1 (Checkpoints), FN=1 (Memory)
        assert p == pytest.approx(2 / 3)
        assert r == pytest.approx(2 / 3)
        assert f1 == pytest.approx(2 / 3)

    def test_no_overlap(self):
        expected = {"Verification"}
        predicted = {"Delegation"}
        p, r, f1 = lib.prf(expected, predicted)
        assert p == 0.0
        assert r == 0.0
        assert f1 == 0.0

    def test_subset(self):
        expected = {"Verification", "Delegation", "Memory"}
        predicted = {"Verification", "Delegation"}
        p, r, f1 = lib.prf(expected, predicted)
        assert p == 1.0
        assert r == pytest.approx(2 / 3)

    def test_superset(self):
        expected = {"Verification"}
        predicted = {"Verification", "Delegation", "Memory"}
        p, r, f1 = lib.prf(expected, predicted)
        assert p == pytest.approx(1 / 3)
        assert r == 1.0


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

class TestConstants:
    def test_cells(self):
        assert lib.CELLS == ["sonnet", "sonnet-escalate", "opus", "fable"]

    def test_conditional_modules_count(self):
        assert len(lib.CONDITIONAL_MODULES) == 8

    def test_module_norm_keys(self):
        for m in lib.CONDITIONAL_MODULES:
            assert m.lower() in lib._MODULE_NORM
            assert lib._MODULE_NORM[m.lower()] == m
