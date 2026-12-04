"""Lifecycle state of an evaluator.

The evaluator library publishes evaluators as immutable contracts. When a
model is retired or a prompt is reworked, the library ships a new evaluator
and marks the old one ``status: deprecated`` with ``replaced_by``. This module
answers one question for the CLI: has this evaluator been superseded?

Deciding what to do about it (refuse, warn, run) belongs to the caller.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import EvaluatorConfig

DEFAULT_STATUS = "active"

# Statuses that mean "do not run this by default". The library uses
# preview -> active -> deprecated -> retired.
SUPERSEDED_STATUSES = frozenset({"deprecated", "retired"})

# Fields the library writes into evaluator.yml alongside ``status``.
LIFECYCLE_FIELDS = ("status", "deprecated_at", "replaced_by", "released", "replaces")


def is_superseded(config: EvaluatorConfig) -> bool:
    """True when the evaluator is deprecated or retired."""
    return config.status in SUPERSEDED_STATUSES


def supersession_summary(config: EvaluatorConfig) -> str:
    """One clause saying what happened to the evaluator and what replaces it.

    Example: ``evaluator 'arch-review' is deprecated since 2026-12-04;
    replaced by 'arch-review-v2'``
    """
    summary = f"evaluator '{config.name}' is {config.status}"
    if config.deprecated_at:
        summary += f" since {config.deprecated_at}"
    if config.replaced_by:
        return f"{summary}; replaced by '{config.replaced_by}'"
    return f"{summary}; no replacement is named"
