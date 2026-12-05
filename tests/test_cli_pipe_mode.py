"""Tests for pipe mode: `adversarial <evaluator> -` and `--json`.

In pipe mode the evaluator reads text (stdin or a file), writes the result
to stdout and nothing to disk. The exit code says whether the evaluation
ran; the verdict is data in the output.
"""

import io
import json
from unittest.mock import MagicMock, patch

import litellm
import pytest

from adversarial_workflow.cli import main

COMPLETION = "adversarial_workflow.evaluators.evaluation.litellm.completion"
REPORT = "Findings follow. " * 40 + "\n\n**Verdict**: REVISION_SUGGESTED\n"


def _response(text):
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message.content = text
    return response


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    """An empty directory: no `.adversarial/`, so no project is initialised."""
    path = tmp_path / "no-project-here"
    path.mkdir()
    monkeypatch.chdir(path)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("ADVERSARIAL_UNATTENDED", raising=False)
    return path


def _run(argv, stdin_text=""):
    with patch("sys.argv", ["adversarial", *argv]), patch("sys.stdin", io.StringIO(stdin_text)):
        return main()


class TestStdinJson:
    def test_stdout_is_one_json_result_and_nothing_else(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run(["evaluate", "-", "--json"], stdin_text="# My spec\n")

        assert code == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["evaluator"] == "evaluate"
        assert payload["source"] == "<stdin>"
        assert payload["verdict"] == "REVISION_SUGGESTED"
        assert payload["outcome"] == "revise"
        assert payload["report"] == REPORT
        assert "error" not in payload

    def test_non_pass_verdict_still_exits_zero(self, workdir, capsys):
        """The verdict is data; the exit code only says the evaluation ran."""
        rejected = "Details. " * 80 + "\nVerdict: REJECTED\n"
        with patch(COMPLETION, return_value=_response(rejected)):
            code = _run(["evaluate", "-", "--json"], stdin_text="# My spec\n")

        assert code == 0
        assert json.loads(capsys.readouterr().out)["outcome"] == "reject"

    def test_needs_no_project_and_writes_nothing(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run(["evaluate", "-", "--json"], stdin_text="# My spec\n")

        assert code == 0
        assert list(workdir.rglob("*")) == []

    def test_source_label_reaches_prompt_and_result(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            code = _run(["evaluate", "-", "--json", "--source", "LIN-42"], stdin_text="# Spec\n")

        assert code == 0
        assert json.loads(capsys.readouterr().out)["source"] == "LIN-42"
        prompt = completion.call_args.kwargs["messages"][0]["content"]
        assert "**File**: LIN-42" in prompt
        assert "# Spec" in prompt

    def test_timeout_flag_is_passed_through(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            _run(["evaluate", "-", "--json", "--timeout", "45"], stdin_text="# Spec\n")

        assert completion.call_args.kwargs["timeout"] == 45
        json.loads(capsys.readouterr().out)  # progress lines stayed off stdout


class TestStdinText:
    def test_report_on_stdout_verdict_on_stderr(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run(["evaluate", "-"], stdin_text="# My spec\n")

        captured = capsys.readouterr()
        assert code == 0
        assert captured.out == REPORT
        assert "REVISION_SUGGESTED" in captured.err


class TestFileJson:
    def test_reads_the_file_and_writes_no_log(self, workdir, capsys):
        spec = workdir / "spec.md"
        spec.write_text("# My spec\n", encoding="utf-8")

        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            code = _run(["evaluate", "spec.md", "--json"])

        assert code == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["source"] == "spec.md"
        assert "# My spec" in completion.call_args.kwargs["messages"][0]["content"]
        assert [p.name for p in workdir.rglob("*")] == ["spec.md"]

    def test_missing_file_is_a_structured_error(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "nope.md", "--json"])

        assert code == 1
        assert json.loads(capsys.readouterr().out)["error"]["code"] == "file_not_found"
        completion.assert_not_called()

    def test_unreadable_file_is_a_structured_error(self, workdir, capsys):
        (workdir / "binary.md").write_bytes(b"\xff\xfe\x00 not utf-8")

        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "binary.md", "--json"])

        assert code == 1
        assert json.loads(capsys.readouterr().out)["error"]["code"] == "file_unreadable"
        completion.assert_not_called()

    def test_path_that_cannot_be_checked_is_a_structured_error(self, workdir, capsys):
        # e.g. a parent directory without search permission: is_file() raises.
        with patch(COMPLETION) as completion:
            with patch("pathlib.Path.is_file", side_effect=PermissionError("denied")):
                code = _run(["evaluate", "locked/spec.md", "--json"])

        assert code == 1
        assert json.loads(capsys.readouterr().out)["error"]["code"] == "file_unreadable"
        completion.assert_not_called()


class TestInvalidArguments:
    def test_non_positive_timeout(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json", "--timeout", "0"], stdin_text="# Spec\n")

        captured = capsys.readouterr()
        error = json.loads(captured.out)["error"]
        assert code == 1
        assert error["code"] == "invalid_arguments"
        assert "Timeout must be positive" in error["message"]
        assert "\x1b" not in error["message"]
        completion.assert_not_called()

    def test_unknown_evaluator_override(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json", "--evaluator", "nope"], stdin_text="# Spec\n")

        error = json.loads(capsys.readouterr().out)["error"]
        assert code == 1
        assert error["code"] == "invalid_arguments"
        assert "No evaluators installed" in error["message"]
        completion.assert_not_called()

    def test_timeout_above_maximum_is_clamped_and_stdout_stays_clean(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            code = _run(["evaluate", "-", "--json", "--timeout", "900"], stdin_text="# Spec\n")

        captured = capsys.readouterr()
        assert code == 0
        assert completion.call_args.kwargs["timeout"] == 600
        json.loads(captured.out)
        assert "clamping" in captured.err


class TestFailuresNeverLookLikeResults:
    def _error(self, capsys):
        captured = capsys.readouterr()
        payload = json.loads(captured.out)
        assert set(payload) == {"error"}
        assert payload["error"]["message"]
        return payload["error"], captured.err

    def test_missing_api_key(self, workdir, monkeypatch, capsys):
        monkeypatch.delenv("OPENAI_API_KEY")

        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json"], stdin_text="# Spec\n")

        error, stderr = self._error(capsys)
        assert code == 1
        assert error["code"] == "missing_api_key"
        assert "OPENAI_API_KEY" in error["message"]
        assert "OPENAI_API_KEY" in stderr
        completion.assert_not_called()

    def test_empty_stdin(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json"], stdin_text="  \n")

        error, _ = self._error(capsys)
        assert code == 1
        assert error["code"] == "input_empty"
        completion.assert_not_called()

    def test_stdin_that_is_not_utf8_is_a_json_error(self, workdir, capsys):
        # A text wrapper over the raw bytes, as in a real process. Latin-1 would
        # accept any byte, so this also checks stdin is decoded as UTF-8 like files.
        stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe not utf-8"), encoding="latin-1")
        with patch(COMPLETION) as completion, patch("sys.stdin", stdin):
            with patch("sys.argv", ["adversarial", "evaluate", "-", "--json"]):
                code = main()

        error, _ = self._error(capsys)
        assert code == 1
        assert error["code"] == "input_unreadable"
        completion.assert_not_called()

    def test_stdin_is_decoded_as_utf8_whatever_the_locale(self, workdir, capsys):
        stdin = io.TextIOWrapper(io.BytesIO("# Café spec\n".encode()), encoding="latin-1")
        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            with patch("sys.stdin", stdin), patch("sys.argv", ["adversarial", "evaluate", "-"]):
                code = main()

        assert code == 0
        prompt = completion.call_args.kwargs["messages"][0]["content"]
        assert "# Café spec" in prompt

    def test_empty_model_response(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(None)):
            code = _run(["evaluate", "-", "--json"], stdin_text="# Spec\n")

        error, _ = self._error(capsys)
        assert code == 1
        assert error["code"] == "empty_response"

    @pytest.mark.parametrize(
        ("exception", "expected"),
        [
            (litellm.RateLimitError, "rate_limit"),
            (litellm.AuthenticationError, "authentication"),
            (litellm.Timeout, "timeout"),
        ],
    )
    def test_transport_errors(self, workdir, capsys, exception, expected):
        error = exception(message="boom", model="gpt-4o", llm_provider="openai")
        with patch(COMPLETION, side_effect=error):
            code = _run(["evaluate", "-", "--json"], stdin_text="# Spec\n")

        payload, _ = self._error(capsys)
        assert code == 1
        assert payload["code"] == expected

    def test_unexpected_error(self, workdir, capsys):
        with patch(COMPLETION, side_effect=RuntimeError("socket closed")):
            code = _run(["evaluate", "-", "--json"], stdin_text="# Spec\n")

        payload, _ = self._error(capsys)
        assert code == 1
        assert payload["code"] == "llm_error"
        assert "socket closed" in payload["message"]

    def test_transport_output_does_not_reach_stdout(self, workdir, capsys):
        # LiteLLM prints banners such as "Provider List: ..." to stdout before
        # raising; with --json stdout must still be exactly one JSON object.
        def noisy(**_kwargs):
            print("Provider List: https://docs.litellm.ai/docs/providers")
            raise RuntimeError("unknown model")

        with patch(COMPLETION, side_effect=noisy):
            code = _run(["evaluate", "-", "--json"], stdin_text="# Spec\n")

        payload, stderr = self._error(capsys)
        assert code == 1
        assert payload["code"] == "llm_error"
        assert "Provider List" in stderr

    def test_text_mode_error_leaves_stdout_empty(self, workdir, monkeypatch, capsys):
        monkeypatch.delenv("OPENAI_API_KEY")

        code = _run(["evaluate", "-"], stdin_text="# Spec\n")

        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert "OPENAI_API_KEY" in captured.err


class TestLargeInput:
    LARGE = "line\n" * 701

    def test_refused_without_opt_in_and_never_exits_zero(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json"], stdin_text=self.LARGE)

        payload = json.loads(capsys.readouterr().out)
        assert code == 1
        assert payload["error"]["code"] == "input_too_large"
        assert "ADVERSARIAL_UNATTENDED" in payload["error"]["message"]
        completion.assert_not_called()

    def test_runs_with_opt_in(self, workdir, monkeypatch, capsys):
        monkeypatch.setenv("ADVERSARIAL_UNATTENDED", "1")

        with patch(COMPLETION, return_value=_response(REPORT)) as completion:
            code = _run(["evaluate", "-", "--json"], stdin_text=self.LARGE)

        assert code == 0
        completion.assert_called_once()

    def test_at_the_limit_runs(self, workdir, capsys):
        with patch(COMPLETION, return_value=_response(REPORT)):
            code = _run(["evaluate", "-", "--json"], stdin_text="line\n" * 700)

        assert code == 0


class TestUnsupportedCombinations:
    def test_check_citations_is_rejected_in_pipe_mode(self, workdir, capsys):
        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "-", "--json", "--check-citations"], stdin_text="# Spec\n")

        payload = json.loads(capsys.readouterr().out)
        assert code == 1
        assert payload["error"]["code"] == "unsupported_option"
        completion.assert_not_called()

    def test_source_without_pipe_mode_is_rejected(self, workdir, capsys):
        spec = workdir / "spec.md"
        spec.write_text("# My spec\n", encoding="utf-8")

        with patch(COMPLETION) as completion:
            code = _run(["evaluate", "spec.md", "--source", "LIN-42"])

        assert code == 1
        assert "--source" in capsys.readouterr().out
        completion.assert_not_called()
