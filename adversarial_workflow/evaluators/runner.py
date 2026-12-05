"""Generic evaluator runner.

Supports dual-field model specification (ADV-0015):
- Legacy: model + api_key_env fields (backwards compatible)
- New: model_requirement field (resolved via ModelResolver)

Transport: Uses litellm.completion() for LLM calls (ADV-0065).

This module is the file-based adapter: it reads the input file, writes the
log file and prints progress. The evaluation itself (prompt, model call,
verdict) lives in ``evaluation.py`` and takes text, so other callers can
use it without a file or a project folder.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import litellm

from ..utils.colors import BOLD, GREEN, RED, RESET, YELLOW
from ..utils.config import load_config
from ..utils.validation import validate_evaluation_output
from .config import EvaluatorConfig
from .evaluation import (
    PASS_VERDICTS,
    REJECT_VERDICTS,
    REVISE_VERDICTS,
    EmptyEvaluationError,
    MissingApiKeyError,
    complete_evaluation,
    evaluate_content,
)
from .resolver import ModelResolver, ResolutionError

# Inputs longer than this need a deliberate yes: an interactive confirmation
# in file mode, ADVERSARIAL_UNATTENDED=1 in pipe mode.
_CONFIRM_LINE_LIMIT = 700


def _normalize_output_suffix(output_suffix: str) -> str:
    """Strip trailing .md extension from output suffix to avoid double extensions."""
    if output_suffix.lower().endswith(".md"):
        return output_suffix[:-3]
    return output_suffix


def run_evaluator(config: EvaluatorConfig, file_path: str, timeout: int = 180) -> int:
    """Run an evaluator on a file.

    All evaluators (built-in and custom) use the same LiteLLM transport path.

    Args:
        config: Evaluator configuration
        file_path: Path to file to evaluate
        timeout: Timeout in seconds (default: 180)

    Returns:
        0 on success, non-zero on failure
    """
    prefix = config.log_prefix or config.name.upper()
    print(f"{prefix}: Evaluating {file_path}")
    print()

    # 1. Validate file exists
    if not os.path.exists(file_path):
        print(f"{RED}Error: File not found: {file_path}{RESET}")
        return 1

    # 2. Load project config (check initialization first)
    config_path = Path(".adversarial/config.yml")
    if not config_path.exists():
        print(f"{RED}Error: Not initialized. Run 'adversarial init' first.{RESET}")
        return 1
    project_config = load_config()

    # 3. Resolve model (ADV-0015: dual-field support)
    resolver = ModelResolver()
    try:
        resolved_model, resolved_api_key_env = resolver.resolve(config)
    except ResolutionError as e:
        print(f"{RED}Error: {e}{RESET}")
        return 1

    # 4. Check API key (using resolved api_key_env)
    api_key = os.environ.get(resolved_api_key_env)
    if not api_key:
        print(f"{RED}Error: {resolved_api_key_env} not set{RESET}")
        print(f"   Set in .env or export {resolved_api_key_env}=your-key")
        return 1

    # 5. Pre-flight file size check
    line_count, estimated_tokens = _check_file_size(file_path)
    if line_count > 500 or estimated_tokens > 20000:
        _warn_large_file(line_count, estimated_tokens)
        if line_count > _CONFIRM_LINE_LIMIT and not _confirm_continue():
            print("Evaluation cancelled.")
            return 0

    # 6. Run evaluator via LiteLLM (all evaluators use the same path)
    return _run_custom_evaluator(
        config, file_path, project_config, timeout, resolved_model, resolved_api_key_env
    )


def _run_custom_evaluator(
    config: EvaluatorConfig,
    file_path: str,
    project_config: dict,
    timeout: int,
    resolved_model: str,
    resolved_api_key_env: str = "",
) -> int:
    """Run an evaluator via litellm.completion().

    Args:
        config: Evaluator configuration
        file_path: Path to file to evaluate
        project_config: Project configuration dict
        timeout: Timeout in seconds
        resolved_model: Resolved model ID from ModelResolver
        resolved_api_key_env: Resolved API key env var name (for error messages)
    """
    # Prepare output path
    logs_dir = Path(project_config["log_directory"])
    logs_dir.mkdir(parents=True, exist_ok=True)

    file_basename = Path(file_path).stem
    suffix = _normalize_output_suffix(config.output_suffix)
    output_file = logs_dir / f"{file_basename}-{suffix}.md"

    # Read input file
    file_content = Path(file_path).read_text(encoding="utf-8")

    prefix = config.log_prefix or config.name.upper()

    try:
        print(f"{prefix}: Using model {resolved_model}")

        # The evaluation itself is text-in, verdict-out (evaluation.py).
        # An empty response still gets its log written below, where the
        # size check fails it: a review that produced nothing never passes.
        try:
            output = complete_evaluation(
                config,
                file_content,
                model=resolved_model,
                source=file_path,
                timeout=timeout,
            ).report
        except EmptyEvaluationError:
            output = ""
            print(f"{YELLOW}Warning: Model returned empty response{RESET}")

        # Write output with metadata header
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        header = f"""# {suffix.replace("-", " ").replace("_", " ").title()}

**Source**: {file_path}
**Evaluator**: {config.name}
**Model**: {resolved_model}
**Generated**: {timestamp}

---

"""
        output_file.write_text(header + output, encoding="utf-8")

        print(f"{prefix}: Output written to {output_file}")

        # Validate output and determine verdict
        is_valid, verdict, message = validate_evaluation_output(str(output_file))

        if not is_valid:
            print(f"{RED}Evaluation failed: {message}{RESET}")
            return 1

        return _report_verdict(verdict, output_file, config)

    except litellm.RateLimitError:
        _print_rate_limit_error(file_path)
        return 1
    except litellm.AuthenticationError:
        api_key_name = resolved_api_key_env or config.api_key_env or "API key"
        print(f"{RED}Error: Invalid API key for {api_key_name}{RESET}")
        print(f"   Check your {api_key_name} environment variable")
        return 1
    except litellm.Timeout:
        _print_timeout_error(timeout)
        return 1
    except Exception as e:
        print(f"{RED}Error: LLM call failed: {e}{RESET}")
        return 1


def report_pipe_error(code: str, message: str, *, json_output: bool) -> int:
    """Report a pipe-mode failure and return exit code 1.

    The message goes to stderr. With ``json_output`` stdout also gets one
    ``{"error": {...}}`` object, so a caller parsing stdout can never
    mistake a failure for a result. ``code`` is a stable identifier.
    """
    print(f"Error: {message}", file=sys.stderr)
    if json_output:
        json.dump({"error": {"code": code, "message": message}}, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return 1


def run_evaluator_on_text(
    config: EvaluatorConfig,
    content: str,
    *,
    source: str,
    timeout: int = 180,
    json_output: bool = False,
) -> int:
    """Pipe mode: evaluate text and write the result to stdout.

    Needs no project folder and writes nothing to disk. stdout carries the
    report (or, with ``json_output``, the whole result as JSON); the verdict
    summary and any error message go to stderr.

    The exit code says whether the evaluation ran, never what it concluded:
    0 means a result is on stdout, whatever its verdict; 1 means there is no
    result. The verdict is data in the output.

    Args:
        config: Evaluator configuration
        content: Text to evaluate
        source: Label for the content (a path, an issue ID, "<stdin>")
        timeout: Timeout in seconds (default: 180)
        json_output: Print the result as JSON instead of the bare report

    Returns:
        0 when the evaluation produced a result, 1 otherwise
    """
    if not content.strip():
        return report_pipe_error("input_empty", "No content to evaluate", json_output=json_output)

    # Pipe mode cannot ask, so a large input needs the explicit opt-in and a
    # refusal is a failure (exit 1), never a silent success.
    line_count = len(content.splitlines())
    if line_count > _CONFIRM_LINE_LIMIT and os.environ.get("ADVERSARIAL_UNATTENDED") != "1":
        return report_pipe_error(
            "input_too_large",
            f"Input is {line_count:,} lines (limit {_CONFIRM_LINE_LIMIT}). "
            "Set ADVERSARIAL_UNATTENDED=1 to evaluate large inputs in pipe mode.",
            json_output=json_output,
        )

    try:
        # stdout carries only the result. LiteLLM prints banners (for example
        # "Provider List: ...") to stdout before raising; send them to stderr.
        with contextlib.redirect_stdout(sys.stderr):
            result = evaluate_content(config, content, source=source, timeout=timeout)
    except ResolutionError as e:
        return report_pipe_error("model_resolution", str(e), json_output=json_output)
    except MissingApiKeyError as e:
        return report_pipe_error(
            "missing_api_key",
            f"{e.env_var} not set. Set it in .env or export {e.env_var}=your-key",
            json_output=json_output,
        )
    except EmptyEvaluationError as e:
        return report_pipe_error("empty_response", str(e), json_output=json_output)
    except litellm.RateLimitError:
        return report_pipe_error("rate_limit", "API rate limit exceeded", json_output=json_output)
    except litellm.AuthenticationError:
        return report_pipe_error(
            "authentication",
            f"Invalid API key for evaluator '{config.name}'",
            json_output=json_output,
        )
    except litellm.Timeout:
        return report_pipe_error(
            "timeout", f"Evaluation timed out (>{timeout}s)", json_output=json_output
        )
    except Exception as e:
        return report_pipe_error("llm_error", f"LLM call failed: {e}", json_output=json_output)

    if json_output:
        json.dump(result.to_dict(), sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(result.report)
        if not result.report.endswith("\n"):
            sys.stdout.write("\n")
        verdict = result.verdict or "not detected"
        print(f"Verdict: {verdict} ({result.outcome})", file=sys.stderr)
    return 0


# One definition of the verdict sets, shared with the text-in core.
_PASS_VERDICTS = PASS_VERDICTS
_REVISE_VERDICTS = REVISE_VERDICTS
_REJECT_VERDICTS = REJECT_VERDICTS


def _report_verdict(verdict: str | None, log_file: Path, config: EvaluatorConfig) -> int:
    """Report the evaluation verdict to terminal."""
    print()
    if verdict in _PASS_VERDICTS:
        print(f"{GREEN}Evaluation {verdict}!{RESET}")
        print(f"   Review output: {log_file}")
        return 0
    elif verdict in _REVISE_VERDICTS:
        print(f"{YELLOW}Evaluation {verdict}{RESET}")
        print(f"   Details: {log_file}")
        return 1
    elif verdict in _REJECT_VERDICTS:
        print(f"{RED}Evaluation {verdict}{RESET}")
        print(f"   Details: {log_file}")
        return 1
    else:
        print(f"{YELLOW}Evaluation complete (verdict: {verdict}){RESET}")
        print(f"   Review output: {log_file}")
        return 0


# Helper functions
def _check_file_size(file_path: str) -> tuple[int, int]:
    """Return (line_count, estimated_tokens)."""
    with open(file_path, encoding="utf-8") as f:
        lines = f.readlines()
        f.seek(0)
        content = f.read()
    return len(lines), len(content) // 4


def _warn_large_file(line_count: int, tokens: int) -> None:
    """Print large file warning."""
    print(f"{YELLOW}Large file detected:{RESET}")
    print(f"   Lines: {line_count:,}")
    print(f"   Estimated tokens: ~{tokens:,}")
    print()


def _confirm_continue() -> bool:
    """Ask user to confirm continuing with large file.

    Behavior by context:

    - **TTY (interactive)**: prompt as before; default is No.
    - **Non-TTY with `ADVERSARIAL_UNATTENDED=1`**: auto-confirm with a
      printed notice. This is the explicit opt-in for CI runs and
      agentic harnesses that want to spend the tokens unattended.
    - **Non-TTY without the env var**: auto-cancel (return False) with
      a printed notice. Calling `input()` in this context would raise
      EOFError and abort the run; cancelling is the safer default
      because it avoids both the crash and silently-approved expensive
      evaluations.

    See: ID2-0043 / ID2-0046 retros (ixda-services-2.0) for the
    original non-TTY EOFError friction; CodeRabbit re-review on PR
    movito/adversarial-workflow#69 for the opt-in gate rationale.
    """
    if not sys.stdin.isatty():
        unattended = os.environ.get("ADVERSARIAL_UNATTENDED")
        if unattended == "1":
            print(
                "Non-TTY context detected and ADVERSARIAL_UNATTENDED=1 set "
                "— auto-confirming large input."
            )
            return True
        if unattended is None:
            print(
                "Non-TTY context detected and ADVERSARIAL_UNATTENDED is unset "
                "— auto-cancelling. Set ADVERSARIAL_UNATTENDED=1 to opt into "
                "unattended approval of large inputs."
            )
        else:
            print(
                "Non-TTY context detected and ADVERSARIAL_UNATTENDED is set to "
                f"{unattended!r} (expected '1') — auto-cancelling."
            )
        return False
    response = input("Continue anyway? [y/N]: ").strip().lower()
    return response in ["y", "yes"]


def _print_rate_limit_error(file_path: str) -> None:
    """Print rate limit error with suggestions."""
    print(f"{RED}Error: API rate limit exceeded{RESET}")
    print()
    print(f"{BOLD}SOLUTIONS:{RESET}")
    print("   1. Split into smaller documents (<500 lines)")
    print("   2. Upgrade your API tier")
    print("   3. Wait and retry")


def _print_timeout_error(timeout: int) -> None:
    """Print timeout error."""
    print(f"{RED}Error: Evaluation timed out (>{timeout}s){RESET}")
