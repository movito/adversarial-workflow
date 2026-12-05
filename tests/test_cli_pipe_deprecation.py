"""Pipe mode refuses deprecated and retired evaluators (ADV-0076).

File mode has refused superseded evaluators since ADV-0075. Pipe mode
(`-` or `--json`) must do the same, before stdin is read and before any
model call, and keep stdout clean: nothing in plain mode, one
``{"error": {...}}`` object with ``--json``.
"""

import io
import json
from unittest.mock import MagicMock, patch

import pytest

from adversarial_workflow.cli import main

COMPLETION = "adversarial_workflow.evaluators.evaluation.litellm.completion"
REPORT = "Findings follow. " * 40 + "\n\n**Verdict**: APPROVED\n"

OLD_YAML = """\
name: old-review
description: Old review
model: gpt-4o
api_key_env: OPENAI_API_KEY
prompt: Review this
output_suffix: -old-review.md
status: deprecated
deprecated_at: "2026-12-04"
replaced_by: new-review
aliases:
  - oldrev
"""

GONE_YAML = """\
name: gone-review
description: Gone review
model: gpt-4o
api_key_env: OPENAI_API_KEY
prompt: Review this
output_suffix: -gone-review.md
status: retired
replaced_by: new-review
"""

NEW_YAML = """\
name: new-review
description: New review
model: gpt-4o
api_key_env: OPENAI_API_KEY
prompt: Review this
output_suffix: -new-review.md
status: preview
"""


def _response(text):
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = text
    return response


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project with a deprecated, a retired and a current evaluator."""
    eval_dir = tmp_path / ".adversarial" / "evaluators"
    eval_dir.mkdir(parents=True)
    (tmp_path / ".adversarial" / "config.yml").write_text(
        "log_directory: .adversarial/logs/\n", encoding="utf-8"
    )
    (eval_dir / "old-review.yml").write_text(OLD_YAML, encoding="utf-8")
    (eval_dir / "gone-review.yml").write_text(GONE_YAML, encoding="utf-8")
    (eval_dir / "new-review.yml").write_text(NEW_YAML, encoding="utf-8")
    (tmp_path / "doc.md").write_text("# Doc\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.delenv("ADVERSARIAL_UNATTENDED", raising=False)
    return tmp_path


def _run(argv, stdin=None):
    stdin = io.StringIO("# Spec\n") if stdin is None else stdin
    with patch("sys.argv", ["adversarial", *argv]), patch("sys.stdin", stdin):
        return main()


def _untouchable_stdin():
    """A stdin that fails the test if anything reads it."""
    stdin = MagicMock()
    stdin.read.side_effect = AssertionError("stdin was read")
    stdin.buffer.read.side_effect = AssertionError("stdin was read")
    return stdin


def _error(out):
    payload = json.loads(out)  # exactly one JSON document, nothing else
    assert set(payload) == {"error"}
    return payload["error"]


class TestPlainRefusal:
    def test_stdin_plain_exits_1_with_empty_stdout(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-"])

        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert "'old-review' is deprecated" in captured.err
        assert "adversarial new-review -" in captured.err
        assert "--allow-deprecated" in captured.err
        completion.assert_not_called()


class TestJsonRefusal:
    def test_stdin_json_is_one_error_object(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        captured = capsys.readouterr()
        assert code == 1
        error = _error(captured.out)
        assert error["code"] == "deprecated_evaluator"
        assert "'old-review' is deprecated" in error["message"]
        assert "'new-review'" in error["message"]
        assert "adversarial new-review - --json" in error["message"]
        assert "--allow-deprecated" in error["message"]
        assert "deprecated" in captured.err
        completion.assert_not_called()

    def test_file_json_is_one_error_object(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "doc.md", "--json"])

        captured = capsys.readouterr()
        assert code == 1
        error = _error(captured.out)
        assert error["code"] == "deprecated_evaluator"
        assert "adversarial new-review doc.md --json" in error["message"]
        completion.assert_not_called()
        assert not (project / ".adversarial" / "logs").exists()

    def test_retired_uses_the_same_code(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["gone-review", "-", "--json"])

        error = _error(capsys.readouterr().out)
        assert code == 1
        assert error["code"] == "deprecated_evaluator"
        assert "'gone-review' is retired" in error["message"]
        completion.assert_not_called()

    def test_through_an_alias(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["oldrev", "-", "--json"])

        error = _error(capsys.readouterr().out)
        assert code == 1
        assert error["code"] == "deprecated_evaluator"
        assert "'old-review' is deprecated" in error["message"]
        completion.assert_not_called()

    def test_through_the_evaluator_flag(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "--evaluator", "old-review", "-", "--json"])

        captured = capsys.readouterr()
        error = _error(captured.out)
        assert code == 1
        assert error["code"] == "deprecated_evaluator"
        assert "'old-review' is deprecated" in error["message"]
        completion.assert_not_called()

    def test_replacement_not_installed(self, project, capsys):
        (project / ".adversarial" / "evaluators" / "new-review.yml").unlink()
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        error = _error(capsys.readouterr().out)
        assert code == 1
        assert error["code"] == "deprecated_evaluator"
        assert "'new-review' is not installed" in error["message"]
        assert "adversarial library install" in error["message"]
        assert "Run instead" not in error["message"]
        completion.assert_not_called()

    def test_no_replacement_named(self, project, capsys):
        (project / ".adversarial" / "evaluators" / "old-review.yml").write_text(
            OLD_YAML.replace("replaced_by: new-review\n", ""), encoding="utf-8"
        )
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        error = _error(capsys.readouterr().out)
        assert code == 1
        assert error["code"] == "deprecated_evaluator"
        assert "no replacement is named" in error["message"]
        completion.assert_not_called()

    def test_message_has_no_ansi_codes(self, project, capsys, monkeypatch):
        monkeypatch.delenv("NO_COLOR", raising=False)
        with patch(COMPLETION):
            _run(["old-review", "-", "--json"])

        assert "\x1b[" not in _error(capsys.readouterr().out)["message"]


class TestRefusalOrder:
    @pytest.mark.parametrize("extra", [[], ["--json"]])
    def test_stdin_is_not_read(self, project, capsys, extra):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", *extra], stdin=_untouchable_stdin())

        assert code == 1
        completion.assert_not_called()

    def test_refused_before_timeout_selection(self, project, capsys):
        with patch(COMPLETION):
            _run(["old-review", "-", "--json"])

        assert "Using timeout" not in capsys.readouterr().err


class TestAllowDeprecated:
    def test_json_runs_and_stdout_is_only_the_result(self, project, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            code = _run(["old-review", "-", "--json", "--allow-deprecated"])

        captured = capsys.readouterr()
        assert code == 0
        payload = json.loads(captured.out)
        assert payload["evaluator"] == "old-review"
        assert payload["report"] == REPORT
        assert "Warning" in captured.err
        assert "'old-review' is deprecated" in captured.err
        completion.assert_called_once()

    def test_plain_runs_and_stdout_is_only_the_report(self, project, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run(["old-review", "-", "--allow-deprecated"])

        captured = capsys.readouterr()
        assert code == 0
        assert captured.out == REPORT
        assert "Warning" in captured.err


class TestCurrentEvaluatorsUnaffected:
    @pytest.mark.parametrize("name", ["new-review", "evaluate"])
    def test_runs_without_any_lifecycle_notice(self, project, capsys, name):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run([name, "-", "--json"])

        captured = capsys.readouterr()
        assert code == 0
        assert json.loads(captured.out)["report"] == REPORT
        assert "deprecated" not in captured.err
        assert "Warning" not in captured.err
