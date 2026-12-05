"""Tests for the text-in, verdict-out evaluation core.

The core takes content and an evaluator and returns a result. It reads no
files, writes no files and prints nothing, so callers other than the
file-based CLI (stdin pipes, a server, CI) can use it.
"""

import json
from unittest.mock import MagicMock, patch

import litellm
import pytest

from adversarial_workflow.evaluators.config import EvaluatorConfig
from adversarial_workflow.evaluators.evaluation import (
    EmptyEvaluationError,
    EvaluationResult,
    MissingApiKeyError,
    build_prompt,
    classify_verdict,
    evaluate_content,
)
from adversarial_workflow.utils.validation import extract_verdict, validate_evaluation_output

COMPLETION = "adversarial_workflow.evaluators.evaluation.litellm.completion"


@pytest.fixture
def config():
    return EvaluatorConfig(
        name="spec-check",
        description="Test evaluator",
        model="gpt-4o",
        api_key_env="OPENAI_API_KEY",
        prompt="Review this spec.",
        output_suffix="SPEC-CHECK",
        source="local",
    )


def _response(text):
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = text
    return response


REPORT = "Findings follow. " * 40 + "\n\n**Verdict**: REVISION_SUGGESTED\n"


class TestExtractVerdict:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Some notes\nVerdict: APPROVED\n", "APPROVED"),
            ("Some notes\n**Verdict**: **FAIL**\n", "FAIL"),
            ("- **CONCERNS**: two issues\n", "CONCERNS"),
            ("verdict: proceed\n", "PROCEED"),
            ("No decision here.\n", None),
            ("", None),
            ("The **FAIL**ure modes are listed below.\n", None),
        ],
    )
    def test_extracts_from_text(self, text, expected):
        assert extract_verdict(text) == expected

    def test_file_validation_agrees_with_text_extraction(self, tmp_path):
        """The file-based validator is a wrapper over the same extraction."""
        log = tmp_path / "log.md"
        log.write_text(REPORT, encoding="utf-8")

        is_valid, verdict, _ = validate_evaluation_output(str(log))

        assert is_valid is True
        assert verdict == extract_verdict(REPORT) == "REVISION_SUGGESTED"


class TestClassifyVerdict:
    @pytest.mark.parametrize(
        ("verdict", "outcome"),
        [
            ("APPROVED", "pass"),
            ("PROCEED", "pass"),
            ("COMPLIANT", "pass"),
            ("PASS", "pass"),
            ("NEEDS_REVISION", "revise"),
            ("REVISION_SUGGESTED", "revise"),
            ("MOSTLY_COMPLIANT", "revise"),
            ("CONCERNS", "revise"),
            ("REJECTED", "reject"),
            ("RETHINK", "reject"),
            ("RESTRUCTURE_NEEDED", "reject"),
            ("NON_COMPLIANT", "reject"),
            ("FAIL", "reject"),
            (None, "unknown"),
            ("SOMETHING_ELSE", "unknown"),
        ],
    )
    def test_maps_every_known_verdict(self, verdict, outcome):
        assert classify_verdict(verdict) == outcome


class TestBuildPrompt:
    def test_matches_the_file_runner_layout(self, config):
        prompt = build_prompt(config, "# My spec\n", source="LIN-42")

        assert prompt == (
            "Review this spec.\n\n---\n\n## Document to Evaluate\n\n"
            "**File**: LIN-42\n\n# My spec\n\n"
        )


class TestEvaluateContent:
    def test_returns_verdict_and_report(self, config, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            result = evaluate_content(config, "# My spec\n", source="LIN-42", timeout=45)

        assert isinstance(result, EvaluationResult)
        assert result.evaluator == "spec-check"
        assert result.model == "gpt-4o"
        assert result.source == "LIN-42"
        assert result.verdict == "REVISION_SUGGESTED"
        assert result.outcome == "revise"
        assert result.report == REPORT
        kwargs = completion.call_args.kwargs
        assert kwargs["model"] == "gpt-4o"
        assert kwargs["timeout"] == 45
        assert kwargs["messages"] == [
            {"role": "user", "content": build_prompt(config, "# My spec\n", source="LIN-42")}
        ]

    def test_needs_no_project_and_writes_nothing(self, config, tmp_path, monkeypatch):
        """No `.adversarial/` folder, no log file: text in, result out."""
        workdir = tmp_path / "no-project-here"
        workdir.mkdir()
        monkeypatch.chdir(workdir)
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response(REPORT)):
            evaluate_content(config, "# My spec\n")

        assert list(workdir.rglob("*")) == []

    def test_prints_nothing(self, config, monkeypatch, capsys):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response(REPORT)):
            evaluate_content(config, "# My spec\n")

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == ""

    def test_report_without_verdict_is_unknown(self, config, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response("Looks reasonable overall.")):
            result = evaluate_content(config, "# My spec\n")

        assert result.verdict is None
        assert result.outcome == "unknown"

    def test_missing_api_key_raises_before_any_model_call(self, config, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)

        with patch(COMPLETION) as completion, pytest.raises(MissingApiKeyError) as excinfo:
            evaluate_content(config, "# My spec\n")

        assert "OPENAI_API_KEY" in str(excinfo.value)
        assert excinfo.value.env_var == "OPENAI_API_KEY"
        completion.assert_not_called()

    @pytest.mark.parametrize("empty", [None, "", "   \n\t"])
    def test_empty_model_response_is_an_error_not_a_pass(self, config, monkeypatch, empty):
        """A review that produced nothing must never look like a result."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response(empty)), pytest.raises(EmptyEvaluationError):
            evaluate_content(config, "# My spec\n")

    def test_transport_errors_propagate(self, config, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        error = litellm.Timeout(message="timed out", model="gpt-4o", llm_provider="openai")

        with patch(COMPLETION, side_effect=error), pytest.raises(litellm.Timeout):
            evaluate_content(config, "# My spec\n")

    def test_result_serialises_to_json(self, config, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")

        with patch(COMPLETION, return_value=_response(REPORT)):
            result = evaluate_content(config, "# My spec\n", source="LIN-42")

        payload = json.loads(json.dumps(result.to_dict()))
        assert payload["evaluator"] == "spec-check"
        assert payload["model"] == "gpt-4o"
        assert payload["source"] == "LIN-42"
        assert payload["verdict"] == "REVISION_SUGGESTED"
        assert payload["outcome"] == "revise"
        assert payload["report"] == REPORT
        assert payload["generated_at"].endswith("+00:00")
