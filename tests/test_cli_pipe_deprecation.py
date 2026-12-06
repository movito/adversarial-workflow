"""Pipe mode refuses deprecated and retired evaluators (ADV-0076).

File mode has refused superseded evaluators since ADV-0075. Pipe mode
(`-` or `--json`) must do the same, before stdin is read and before any
model call, and keep stdout clean: nothing in plain mode, one
``{"error": {...}}`` object with ``--json``.
"""

import io
import json
import os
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
        # Colour constants are fixed at import; force real codes so a
        # colour leaking into the message would show.
        monkeypatch.setattr("adversarial_workflow.cli.RED", "\x1b[91m")
        monkeypatch.setattr("adversarial_workflow.cli.YELLOW", "\x1b[93m")
        monkeypatch.setattr("adversarial_workflow.cli.RESET", "\x1b[0m")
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

    def test_warning_stays_out_of_a_later_argument_error(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json", "--allow-deprecated", "--timeout", "0"])

        captured = capsys.readouterr()
        error = _error(captured.out)
        assert code == 1
        assert error["code"] == "invalid_arguments"
        assert "Timeout must be positive" in error["message"]
        assert "deprecated" not in error["message"]
        assert "Warning" in captured.err
        completion.assert_not_called()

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


class TestPrecedenceAndQuoting:
    def test_deprecation_outranks_check_citations(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "doc.md", "--json", "--check-citations"])

        assert code == 1
        assert _error(capsys.readouterr().out)["code"] == "deprecated_evaluator"
        completion.assert_not_called()

    def test_check_citations_still_unsupported_for_current_evaluators(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["new-review", "doc.md", "--json", "--check-citations"])

        assert code == 1
        assert _error(capsys.readouterr().out)["code"] == "unsupported_option"
        completion.assert_not_called()

    def test_suggested_command_quotes_the_file(self, project, capsys):
        (project / "a b.md").write_text("# Doc\n", encoding="utf-8")
        with patch(COMPLETION):
            _run(["old-review", "a b.md", "--json"])

        message = _error(capsys.readouterr().out)["message"]
        assert "adversarial new-review 'a b.md' --json" in message


class TestRealProcess:
    """The same refusal through a real child process and a real OS pipe."""

    @pytest.fixture
    def env(self):
        """No provider keys, so nothing can reach a provider (blank, not removed,
        so load_dotenv cannot restore them from a developer .env)."""
        env = {k: ("" if k.endswith("_API_KEY") else v) for k, v in os.environ.items()}
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
            env[key] = ""
        env["NO_COLOR"] = "1"
        return env

    def test_plain_refusal(self, project, run_cli, env):
        result = run_cli(["old-review", "-"], cwd=project, env=env, input="# Spec\n")

        assert result.returncode == 1
        assert result.stdout == ""
        assert "'old-review' is deprecated" in result.stderr
        assert "adversarial new-review -" in result.stderr

    def test_json_refusal(self, project, run_cli, env):
        result = run_cli(["old-review", "-", "--json"], cwd=project, env=env, input="# Spec\n")

        assert result.returncode == 1
        assert _error(result.stdout)["code"] == "deprecated_evaluator"
        assert "OPENAI_API_KEY" not in result.stdout + result.stderr

    def test_allow_deprecated_proceeds_with_warning_on_stderr(self, project, run_cli, env):
        result = run_cli(
            ["old-review", "-", "--json", "--allow-deprecated"],
            cwd=project,
            env=env,
            input="# Spec\n",
        )

        # It went on to the evaluation and stopped at the (blank) key.
        assert _error(result.stdout)["code"] == "missing_api_key"
        assert "Warning: evaluator 'old-review' is deprecated" in result.stderr


class TestBotRoundOne:
    def test_check_citations_refusal_prints_no_setup_lines(self, project, capsys):
        """Bugbot: a refused run must not print the warning or 'Using timeout'."""
        with patch(COMPLETION) as completion:
            code = _run(
                ["old-review", "-", "--json", "--check-citations", "--allow-deprecated"],
                stdin=_untouchable_stdin(),
            )

        captured = capsys.readouterr()
        assert code == 1
        assert _error(captured.out)["code"] == "unsupported_option"
        assert "Using timeout" not in captured.err
        assert "Running it anyway" not in captured.err
        completion.assert_not_called()

    def test_replacement_named_like_a_static_command_is_not_suggested(self, project, capsys):
        """CodeRabbit: `adversarial review - --json` would not parse."""
        (project / ".adversarial" / "evaluators" / "old-review.yml").write_text(
            OLD_YAML.replace("replaced_by: new-review", "replaced_by: review"), encoding="utf-8"
        )
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        message = _error(capsys.readouterr().out)["message"]
        assert code == 1
        assert "Run instead" not in message
        assert "'review' is not available as an evaluator command" in message
        assert "not installed" not in message
        completion.assert_not_called()

    def test_invalid_evaluator_flag_is_still_invalid_arguments(self, project, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "--evaluator", "nope", "-", "--json"])

        error = _error(capsys.readouterr().out)
        assert code == 1
        assert error["code"] == "invalid_arguments"
        assert "'nope' not found" in error["message"]
        completion.assert_not_called()

    def test_alias_without_a_command_is_not_suggested(self, project, capsys):
        """CodeRabbit round 2: an alias of a shadowed evaluator has no command either."""
        eval_dir = project / ".adversarial" / "evaluators"
        (eval_dir / "review.yml").write_text(
            NEW_YAML.replace("name: new-review", "name: review") + "aliases:\n  - review-alt\n",
            encoding="utf-8",
        )
        (eval_dir / "old-review.yml").write_text(
            OLD_YAML.replace("replaced_by: new-review", "replaced_by: review-alt"),
            encoding="utf-8",
        )
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        message = _error(capsys.readouterr().out)["message"]
        assert code == 1
        assert "Run instead" not in message
        assert "'review-alt' is not available as an evaluator command" in message
        completion.assert_not_called()

    def test_registered_alias_is_suggested(self, project, capsys):
        (project / ".adversarial" / "evaluators" / "old-review.yml").write_text(
            OLD_YAML.replace("replaced_by: new-review", "replaced_by: oldrev-x"),
            encoding="utf-8",
        )
        (project / ".adversarial" / "evaluators" / "new-review.yml").write_text(
            NEW_YAML + "aliases:\n  - oldrev-x\n", encoding="utf-8"
        )
        with patch(COMPLETION):
            _run(["old-review", "-", "--json"])

        assert (
            "Run instead: adversarial oldrev-x - --json"
            in _error(capsys.readouterr().out)["message"]
        )

    @pytest.mark.parametrize("static", ["init", "library"])
    def test_static_command_replacement_is_not_reported_missing(self, project, capsys, static):
        """Bugbot round 3: a static command name is neither runnable nor installable."""
        (project / ".adversarial" / "evaluators" / "old-review.yml").write_text(
            OLD_YAML.replace("replaced_by: new-review", f"replaced_by: {static}"),
            encoding="utf-8",
        )
        with patch(COMPLETION) as completion:
            code = _run(["old-review", "-", "--json"])

        message = _error(capsys.readouterr().out)["message"]
        assert code == 1
        assert f"'{static}' is not available as an evaluator command" in message
        assert "not installed" not in message
        assert "library install" not in message
        assert "Run instead" not in message
        completion.assert_not_called()
