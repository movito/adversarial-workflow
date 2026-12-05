"""Tests for evaluator lifecycle metadata (status, replaced_by) and refusal.

The evaluator library marks superseded evaluators with ``status: deprecated``
and ``replaced_by``. The CLI must not run those silently (issues #77, #78).
"""

import datetime
import logging
import os

import pytest

from adversarial_workflow.evaluators import (
    EvaluatorConfig,
    EvaluatorParseError,
    parse_evaluator_yaml,
)
from adversarial_workflow.evaluators.lifecycle import is_superseded, supersession_summary

BASE_YAML = """\
name: old-review
description: Old review
model: gpt-4o
api_key_env: OPENAI_API_KEY
prompt: Review this
output_suffix: -old-review.md
"""

DEPRECATED_YAML = (
    BASE_YAML
    + """\
status: deprecated
deprecated_at: "2026-12-04"
replaced_by: new-review
version: "1.1.0"
"""
)

REPLACEMENT_YAML = """\
name: new-review
description: New review
model: gpt-4o
api_key_env: OPENAI_API_KEY
prompt: Review this
output_suffix: -new-review.md
status: preview
released: "2026-12-04"
replaces: old-review
"""


def write_yaml(tmp_path, text, name="evaluator.yml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def make_config(**overrides):
    fields = {
        "name": "old-review",
        "description": "Old review",
        "model": "gpt-4o",
        "api_key_env": "OPENAI_API_KEY",
        "prompt": "Review this",
        "output_suffix": "-old-review.md",
    }
    fields.update(overrides)
    return EvaluatorConfig(**fields)


class TestLifecycleFieldsAreParsed:
    def test_defaults_when_absent(self, tmp_path):
        config = parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML))
        assert config.status == "active"
        assert config.deprecated_at is None
        assert config.replaced_by is None
        assert config.released is None
        assert config.replaces is None

    def test_deprecated_fields(self, tmp_path):
        config = parse_evaluator_yaml(write_yaml(tmp_path, DEPRECATED_YAML))
        assert config.status == "deprecated"
        assert config.deprecated_at == "2026-12-04"
        assert config.replaced_by == "new-review"

    def test_replacement_fields(self, tmp_path):
        config = parse_evaluator_yaml(write_yaml(tmp_path, REPLACEMENT_YAML))
        assert config.status == "preview"
        assert config.released == "2026-12-04"
        assert config.replaces == "old-review"

    def test_no_unknown_field_warning_for_lifecycle_fields(self, tmp_path, caplog):
        with caplog.at_level(logging.WARNING):
            parse_evaluator_yaml(write_yaml(tmp_path, DEPRECATED_YAML))
            parse_evaluator_yaml(write_yaml(tmp_path, REPLACEMENT_YAML, "new.yml"))
        assert "Unknown fields" not in caplog.text

    def test_other_unknown_fields_still_warn(self, tmp_path, caplog):
        with caplog.at_level(logging.WARNING):
            parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML + "colour: blue\n"))
        assert "Unknown fields" in caplog.text
        assert "colour" in caplog.text

    def test_unquoted_dates_become_iso_strings(self, tmp_path):
        text = BASE_YAML + "status: deprecated\ndeprecated_at: 2026-12-04\nreleased: 2026-01-31\n"
        config = parse_evaluator_yaml(write_yaml(tmp_path, text))
        assert config.deprecated_at == "2026-12-04"
        assert config.released == "2026-01-31"

    def test_status_is_normalised(self, tmp_path):
        config = parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML + 'status: " Deprecated "\n'))
        assert config.status == "deprecated"

    @pytest.mark.parametrize("line", ["status:", "replaced_by:", "replaces:", "deprecated_at:"])
    def test_null_values_fall_back_to_defaults(self, tmp_path, line):
        config = parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML + line + "\n"))
        assert config.status == "active"
        assert config.replaced_by is None

    @pytest.mark.parametrize(
        "line",
        [
            "status: 3",
            "status: [deprecated]",
            "status: yes",
            "status: ''",
            "replaced_by: 7",
            "replaced_by: [a, b]",
            "replaces: {a: b}",
            "deprecated_at: 20261204",
            "released: [2026]",
        ],
    )
    def test_wrong_types_are_rejected(self, tmp_path, line):
        with pytest.raises(EvaluatorParseError):
            parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML + line + "\n"))

    def test_blank_replaced_by_means_none(self, tmp_path):
        config = parse_evaluator_yaml(write_yaml(tmp_path, BASE_YAML + 'replaced_by: "  "\n'))
        assert config.replaced_by is None


class TestIsSuperseded:
    @pytest.mark.parametrize("status", ["deprecated", "retired"])
    def test_superseded_statuses(self, status):
        assert is_superseded(make_config(status=status)) is True

    @pytest.mark.parametrize("status", ["active", "preview", "experimental", ""])
    def test_runnable_statuses(self, status):
        assert is_superseded(make_config(status=status)) is False

    def test_builtin_default_is_runnable(self):
        assert is_superseded(make_config()) is False


class TestSupersessionSummary:
    def test_names_the_replacement_and_date(self):
        config = make_config(
            status="deprecated", replaced_by="new-review", deprecated_at="2026-12-04"
        )
        summary = supersession_summary(config)
        assert "'old-review'" in summary
        assert "deprecated" in summary
        assert "2026-12-04" in summary
        assert "'new-review'" in summary

    def test_without_replacement_or_date(self):
        summary = supersession_summary(make_config(status="deprecated"))
        assert "'old-review'" in summary
        assert "no replacement" in summary

    def test_retired_wording(self):
        summary = supersession_summary(make_config(status="retired", replaced_by="new-review"))
        assert "retired" in summary

    def test_isoformat_date_object_is_not_required(self):
        # Configs built in code may carry a date; the summary must not crash.
        config = make_config(status="deprecated", deprecated_at=datetime.date(2026, 12, 4))
        assert "2026-12-04" in supersession_summary(config)


@pytest.fixture
def project(tmp_path):
    """An initialised project with a deprecated evaluator and its replacement."""
    adv_dir = tmp_path / ".adversarial"
    eval_dir = adv_dir / "evaluators"
    eval_dir.mkdir(parents=True)
    (adv_dir / "config.yml").write_text("log_directory: .adversarial/logs/\n", encoding="utf-8")
    (eval_dir / "old-review.yml").write_text(
        DEPRECATED_YAML + "aliases:\n  - oldrev\n", encoding="utf-8"
    )
    (eval_dir / "new-review.yml").write_text(REPLACEMENT_YAML, encoding="utf-8")
    (tmp_path / "doc.md").write_text("# Doc\n\nSome text.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def env_without_keys():
    """Environment with no provider keys, so nothing can reach a provider.

    Keys are set to empty strings rather than removed so that
    ``load_dotenv(override=False)`` — the CLI default — cannot
    restore them from a developer ``.env`` file.  Common provider
    key names are blanked explicitly in case they exist only in
    ``.env`` and not in the parent process environment.
    """
    env = dict(os.environ)
    for key in list(env):
        if key.endswith("_API_KEY"):
            env[key] = ""
    # Blank common provider keys that may exist only in .env, not in
    # the parent env — load_dotenv(override=False) skips keys already set.
    for key in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "MISTRAL_API_KEY",
        "COHERE_API_KEY",
    ):
        env[key] = ""
    env["NO_COLOR"] = "1"
    return env


class TestCliRefusesDeprecatedEvaluators:
    def test_refuses_and_names_the_replacement(self, project, run_cli, env_without_keys):
        result = run_cli(["old-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        assert result.returncode == 1
        assert "'old-review' is deprecated" in output
        assert "adversarial new-review doc.md" in output
        assert "--allow-deprecated" in output

    def test_refusal_happens_before_any_evaluation_work(self, project, run_cli, env_without_keys):
        result = run_cli(["old-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        assert "OPENAI_API_KEY not set" not in output
        assert "Using timeout" not in output
        assert not (project / ".adversarial" / "logs").exists()

    def test_refuses_through_an_alias(self, project, run_cli, env_without_keys):
        result = run_cli(["oldrev", "doc.md"], cwd=project, env=env_without_keys)
        assert result.returncode == 1
        assert "'old-review' is deprecated" in result.stdout + result.stderr

    def test_refuses_through_the_evaluator_flag(self, project, run_cli, env_without_keys):
        result = run_cli(
            ["evaluate", "--evaluator", "old-review", "doc.md"],
            cwd=project,
            env=env_without_keys,
        )
        assert result.returncode == 1
        assert "'old-review' is deprecated" in result.stdout + result.stderr

    def test_says_when_the_replacement_is_not_installed(self, project, run_cli, env_without_keys):
        (project / ".adversarial" / "evaluators" / "new-review.yml").unlink()
        result = run_cli(["old-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        assert result.returncode == 1
        assert "'new-review' is not installed" in output
        assert "adversarial library install" in output

    def test_deprecated_without_replacement(self, project, run_cli, env_without_keys):
        path = project / ".adversarial" / "evaluators" / "old-review.yml"
        path.write_text(BASE_YAML + "status: deprecated\n", encoding="utf-8")
        result = run_cli(["old-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        assert result.returncode == 1
        assert "no replacement" in output
        assert "--allow-deprecated" in output

    def test_allow_deprecated_runs_with_a_warning(self, project, run_cli, env_without_keys):
        result = run_cli(
            ["old-review", "doc.md", "--allow-deprecated"], cwd=project, env=env_without_keys
        )
        output = result.stdout + result.stderr
        assert "Warning" in output
        assert "'old-review' is deprecated" in output
        # It went on to the evaluation (may stop at key check or run to completion).
        assert "OLD-REVIEW: Evaluating doc.md" in output

    def test_active_and_preview_evaluators_are_unaffected(self, project, run_cli, env_without_keys):
        result = run_cli(["new-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        assert "deprecated" not in output
        # Evaluator proceeds: may stop at key check or run to completion.
        assert "NEW-REVIEW: Evaluating doc.md" in output

    def test_builtin_evaluators_are_unaffected(self, project, run_cli, env_without_keys):
        result = run_cli(["evaluate", "doc.md"], cwd=project, env=env_without_keys)
        assert "deprecated" not in result.stdout + result.stderr


class TestEnvWithoutKeysBlocksDotenv:
    """Regression: keys present only in .env must not leak into subprocesses.

    ``load_dotenv(override=False)`` skips a variable that already exists in
    the environment.  The ``env_without_keys`` fixture pre-sets common provider
    key names to empty strings, so even if a ``.env`` file on disk defines them,
    the subprocess sees the empty value and treats the key as absent.
    """

    def test_dotenv_key_does_not_leak_into_subprocess(self, project, run_cli, env_without_keys):
        """A key present only in .env is blocked by the blanked env variable."""
        # Plant a .env with a fake key in the project directory.
        (project / ".env").write_text(
            "OPENAI_API_KEY=sk-test-fake-key-should-not-leak\n",
            encoding="utf-8",
        )
        # Run a non-deprecated evaluator that would proceed to the key check.
        result = run_cli(["new-review", "doc.md"], cwd=project, env=env_without_keys)
        output = result.stdout + result.stderr
        # The subprocess must see the key as empty — not restored from .env.
        assert "OPENAI_API_KEY not set" in output
        # And the fake key value must never appear in the output.
        assert "sk-test-fake-key-should-not-leak" not in output


class TestCliShowsLifecycle:
    def test_no_unknown_field_noise(self, project, run_cli, env_without_keys):
        result = run_cli(["list-evaluators"], cwd=project, env=env_without_keys)
        assert "Unknown fields" not in result.stdout + result.stderr

    def test_list_evaluators_marks_deprecated(self, project, run_cli, env_without_keys):
        result = run_cli(["list-evaluators"], cwd=project, env=env_without_keys)
        assert result.returncode == 0
        assert "[deprecated → new-review]" in result.stdout

    def test_list_evaluators_marks_preview_only(self, project, run_cli, env_without_keys):
        result = run_cli(["list-evaluators"], cwd=project, env=env_without_keys)
        assert "[preview]" in result.stdout
        assert "[active]" not in result.stdout

    def test_help_marks_deprecated_commands(self, project, run_cli, env_without_keys):
        result = run_cli(["--help"], cwd=project, env=env_without_keys)
        assert "DEPRECATED" in result.stdout
        assert "new-review" in result.stdout

    def test_evaluator_help_offers_the_override(self, project, run_cli, env_without_keys):
        result = run_cli(["old-review", "--help"], cwd=project, env=env_without_keys)
        assert result.returncode == 0
        assert "--allow-deprecated" in result.stdout


class TestRefusalInProcess:
    """The same rules, called directly so the branches are easy to see."""

    def test_runnable_evaluator_prints_nothing(self, capsys):
        from adversarial_workflow.cli import _refuse_superseded_evaluator

        refused = _refuse_superseded_evaluator(
            make_config(), "doc.md", allow=False, known_names={"old-review"}
        )
        assert refused is False
        assert capsys.readouterr().out == ""

    def test_refuses_with_installed_replacement(self, capsys):
        from adversarial_workflow.cli import _refuse_superseded_evaluator

        config = make_config(status="deprecated", replaced_by="new-review")
        refused = _refuse_superseded_evaluator(
            config, "docs/a b.md", allow=False, known_names={"old-review", "new-review"}
        )
        out = capsys.readouterr().out
        assert refused is True
        assert "adversarial new-review 'docs/a b.md'" in out
        assert "not installed" not in out

    def test_refuses_with_missing_replacement(self, capsys):
        from adversarial_workflow.cli import _refuse_superseded_evaluator

        config = make_config(status="retired", replaced_by="new-review")
        refused = _refuse_superseded_evaluator(
            config, "doc.md", allow=False, known_names={"old-review"}
        )
        out = capsys.readouterr().out
        assert refused is True
        assert "is retired" in out
        assert "'new-review' is not installed" in out
        assert "Run instead" not in out

    def test_refuses_without_replacement(self, capsys):
        from adversarial_workflow.cli import _refuse_superseded_evaluator

        refused = _refuse_superseded_evaluator(
            make_config(status="deprecated"), "doc.md", allow=False, known_names=set()
        )
        out = capsys.readouterr().out
        assert refused is True
        assert "no replacement is named" in out
        assert "library install" not in out

    def test_allow_warns_and_lets_it_run(self, capsys):
        from adversarial_workflow.cli import _refuse_superseded_evaluator

        config = make_config(status="deprecated", replaced_by="new-review")
        refused = _refuse_superseded_evaluator(
            config, "doc.md", allow=True, known_names={"new-review"}
        )
        out = capsys.readouterr().out
        assert refused is False
        assert "Warning" in out
        assert "--allow-deprecated" in out


class TestMarkersInProcess:
    def test_marker_for_each_state(self):
        from adversarial_workflow.cli import _lifecycle_marker

        assert _lifecycle_marker(make_config()) == ""
        assert "[preview]" in _lifecycle_marker(make_config(status="preview"))
        assert "[deprecated]" in _lifecycle_marker(make_config(status="deprecated"))
        assert "[retired → new-review]" in _lifecycle_marker(
            make_config(status="retired", replaced_by="new-review")
        )

    def test_help_line_for_each_state(self):
        from adversarial_workflow.cli import _evaluator_help

        assert _evaluator_help(make_config()) == "Old review"
        assert _evaluator_help(make_config(status="preview")) == "Old review"
        assert _evaluator_help(make_config(status="deprecated")) == "[DEPRECATED] Old review"
        assert (
            _evaluator_help(make_config(status="deprecated", replaced_by="new-review"))
            == "[DEPRECATED, use new-review] Old review"
        )
