"""Output validation utilities."""

from __future__ import annotations

import os
import re

# All recognized verdicts across built-in and custom evaluators
_ALL_VERDICTS = (
    "APPROVED|NEEDS_REVISION|REJECTED"  # built-in
    "|PROCEED|RETHINK"  # architecture-planner
    "|REVISION_SUGGESTED|RESTRUCTURE_NEEDED"  # architecture-reviewer
    "|COMPLIANT|MOSTLY_COMPLIANT|NON_COMPLIANT"  # spec-compliance
    "|PASS|CONCERNS|FAIL"  # code-reviewer
)

# Ordered by specificity: keyed ``Verdict:`` forms first, bare lines last.
_VERDICT_PATTERNS = [
    rf"^\s*Verdict:\s*({_ALL_VERDICTS})\s*$",
    rf"^\s*\*\*Verdict\*\*:\s*({_ALL_VERDICTS})\s*$",
    rf"^\s*\*\*Verdict\*\*:\s*\*\*({_ALL_VERDICTS})\*\*\s*$",  # **Verdict**: **FAIL**
    rf"^\s*[-*]\s+\*\*({_ALL_VERDICTS})\*\*(?::|\s*$)",  # list item verdict line
    rf"^\s*\*\*({_ALL_VERDICTS})\*\*\s*$",  # bold verdict as full line
    rf"^({_ALL_VERDICTS})\s*$",  # FAIL (bare line)
]


def extract_verdict(text: str) -> str | None:
    """Return the verdict an evaluation report states, upper-cased, or None.

    Works on text, so it serves a report held in memory as well as one read
    from a log file. Supports built-in and custom evaluator verdict names.
    """
    for pattern in _VERDICT_PATTERNS:
        match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        if match:
            return match.group(1).upper()
    return None


def validate_evaluation_output(
    log_file_path: str,
) -> tuple[bool, str | None, str]:
    """
    Validate that evaluation log contains actual evaluation content.

    Args:
        log_file_path: Path to the evaluation log file

    Returns:
        (is_valid, verdict, message):
            - is_valid: True if valid evaluation, False if failed
            - verdict: "APPROVED", "NEEDS_REVISION", "REJECTED", or None
            - message: Descriptive message about validation result
    """
    if not os.path.exists(log_file_path):
        return False, None, f"Log file not found: {log_file_path}"

    with open(log_file_path, encoding="utf-8") as f:
        content = f.read()

    # Check minimum content size
    if len(content) < 500:
        return (
            False,
            None,
            f"Log file too small ({len(content)} bytes) - evaluation likely failed",
        )

    verdict = extract_verdict(content)

    if verdict:
        return True, verdict, f"Valid evaluation with verdict: {verdict}"
    else:
        # Has content but no clear verdict
        return True, None, "Evaluation complete (verdict not detected)"
