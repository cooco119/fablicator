"""Unit tests for run_eval.py — extract_system_prompt (no API key needed)."""
import textwrap

import pytest

from run_eval import extract_system_prompt


class TestExtractSystemPrompt:
    def test_extracts_from_real_generator(self, tmp_path):
        p = tmp_path / "gen.md"
        p.write_text(textwrap.dedent("""\
            # Generator

            ## SYSTEM PROMPT

            ```
            You are a prompt architect for Fable-class agents.
            Your job: produce a prompt.
            ```

            ## Other section
        """))
        result = extract_system_prompt(str(p))
        assert "prompt architect" in result
        assert "Your job" in result

    def test_strips_whitespace(self, tmp_path):
        p = tmp_path / "gen.md"
        p.write_text("## SYSTEM PROMPT\n\n```\n  content  \n```\n")
        result = extract_system_prompt(str(p))
        assert result == "content"

    def test_no_fence_exits(self, tmp_path):
        p = tmp_path / "gen.md"
        p.write_text("## SYSTEM PROMPT\n\nNo fenced block here.\n")
        with pytest.raises(SystemExit):
            extract_system_prompt(str(p))

    def test_case_insensitive_anchor(self, tmp_path):
        p = tmp_path / "gen.md"
        p.write_text("## system prompt\n\n```\ncontent here\n```\n")
        result = extract_system_prompt(str(p))
        assert result == "content here"

    def test_with_language_tag(self, tmp_path):
        p = tmp_path / "gen.md"
        p.write_text("## SYSTEM PROMPT\n\n```markdown\nprompt body\n```\n")
        result = extract_system_prompt(str(p))
        assert result == "prompt body"

    def test_real_generator_file(self):
        result = extract_system_prompt("../references/generator.md")
        assert "prompt architect" in result.lower() or "triage" in result.lower()
        assert len(result) > 100
