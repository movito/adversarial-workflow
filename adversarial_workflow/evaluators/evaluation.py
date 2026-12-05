"""Text-in, verdict-out evaluation core.

This module is the evaluation concept on its own: give it content and an
evaluator, get back a verdict and a report. It reads no files, writes no
files and prints nothing itself, so any caller can use it: the file-based CLI
in ``runner.py``, a stdin pipe, CI, or a server.

LiteLLM may print diagnostics to stdout on some errors (for example a
"Provider List" banner for an unknown model) unless
``litellm.suppress_debug_info`` is set. Callers that need a clean stdout must
guard it, as pipe mode does in ``run_evaluator_on_text``. The core does not set
the flag, because that would also change file mode's error output.

Error strategy (patterns.yml -> error_strategies): this is a domain module,
so it raises. Callers decide how to present a failure.

Outcomes, defined up front so no fallback path overloads one:

- ``pass``: the evaluator approved the content.
- ``revise``: the evaluator wants changes before the content proceeds.
- ``reject``: the evaluator says the approach itself should change.
- ``unknown``: a report came back, but it carries no verdict this package
  recognises. The report still exists and is returned.

A model that returns nothing is not an outcome. It raises
``EmptyEvaluationError``, so a review that never happened cannot be read
as a result.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

import litellm

from ..utils.validation import extract_verdict
from .config import EvaluatorConfig
from .resolver import ModelResolver

PASS_VERDICTS = frozenset({"APPROVED", "PROCEED", "COMPLIANT", "PASS"})
REVISE_VERDICTS = frozenset(
    {"NEEDS_REVISION", "REVISION_SUGGESTED", "MOSTLY_COMPLIANT", "CONCERNS"}
)
REJECT_VERDICTS = frozenset({"REJECTED", "RETHINK", "RESTRUCTURE_NEEDED", "NON_COMPLIANT", "FAIL"})

DEFAULT_SOURCE = "<text>"


class EvaluationError(Exception):
    """An evaluation could not be completed."""


class MissingApiKeyError(EvaluationError):
    """The environment variable holding the evaluator's API key is not set."""

    def __init__(self, env_var: str) -> None:
        self.env_var = env_var
        super().__init__(f"{env_var} not set")


class EmptyEvaluationError(EvaluationError):
    """The model returned no content, so there is nothing to report."""

    def __init__(self, evaluator: str, model: str) -> None:
        self.evaluator = evaluator
        self.model = model
        super().__init__(f"Evaluator '{evaluator}' ({model}) returned an empty response")


@dataclass(frozen=True)
class EvaluationResult:
    """What one evaluation produced.

    Attributes:
        evaluator: Name of the evaluator that ran.
        model: Model ID the evaluator resolved to.
        source: Caller's label for what was evaluated (a path, an issue ID).
        verdict: Verdict as the evaluator wrote it, upper-cased, or None.
        outcome: ``pass``, ``revise``, ``reject`` or ``unknown``.
        report: The evaluator's report, exactly as the model returned it.
        generated_at: UTC timestamp in ISO 8601 form.
    """

    evaluator: str
    model: str
    source: str
    verdict: str | None
    outcome: str
    report: str
    generated_at: str

    def to_dict(self) -> dict[str, str | None]:
        """Return a JSON-serialisable dict of the result."""
        return asdict(self)


def classify_verdict(verdict: str | None) -> str:
    """Map a verdict to its outcome: pass, revise, reject or unknown."""
    if verdict is None:
        return "unknown"
    # Set membership on whole verdict tokens, not substring matching.
    if verdict in PASS_VERDICTS:  # substring: frozenset membership
        return "pass"
    if verdict in REVISE_VERDICTS:  # substring: frozenset membership
        return "revise"
    if verdict in REJECT_VERDICTS:  # substring: frozenset membership
        return "reject"
    return "unknown"


def build_prompt(config: EvaluatorConfig, content: str, source: str = DEFAULT_SOURCE) -> str:
    """Assemble the prompt sent to the model.

    The layout is the one the file runner has always used, so an evaluator
    behaves the same whether its input arrives as a file or as text.
    """
    return f"""{config.prompt}

---

## Document to Evaluate

**File**: {source}

{content}
"""


def complete_evaluation(
    config: EvaluatorConfig,
    content: str,
    *,
    model: str,
    source: str = DEFAULT_SOURCE,
    timeout: int = 180,
) -> EvaluationResult:
    """Call an already-resolved model and turn its answer into a result.

    Use ``evaluate_content`` unless the model has been resolved and its API
    key checked already.

    Raises:
        EmptyEvaluationError: The model returned no content.
        litellm exceptions: Rate limit, authentication and timeout errors
            propagate unchanged.
    """
    response = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": build_prompt(config, content, source)}],
        timeout=timeout,
    )

    report = response.choices[0].message.content
    if report is None or not report.strip():
        raise EmptyEvaluationError(config.name, model)

    verdict = extract_verdict(report)
    return EvaluationResult(
        evaluator=config.name,
        model=model,
        source=source,
        verdict=verdict,
        outcome=classify_verdict(verdict),
        report=report,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def evaluate_content(
    config: EvaluatorConfig,
    content: str,
    *,
    source: str = DEFAULT_SOURCE,
    timeout: int = 180,
) -> EvaluationResult:
    """Evaluate text with an evaluator and return the verdict and report.

    Args:
        config: The evaluator to run.
        content: The text to evaluate.
        source: A label for the content, shown to the model and echoed in
            the result (a file path, an issue ID).
        timeout: Seconds to wait for the model.

    Raises:
        ResolutionError: The evaluator's model could not be resolved.
        MissingApiKeyError: The API key environment variable is not set.
        EmptyEvaluationError: The model returned no content.
        litellm exceptions: Rate limit, authentication and timeout errors
            propagate unchanged.
    """
    model, api_key_env = ModelResolver().resolve(config)
    if not os.environ.get(api_key_env):
        raise MissingApiKeyError(api_key_env)

    return complete_evaluation(config, content, model=model, source=source, timeout=timeout)
