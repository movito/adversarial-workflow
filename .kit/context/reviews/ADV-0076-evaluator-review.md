# ADV-0076 Evaluator Review

**Date**: 2026-12-06
**Commit reviewed**: 9733fc7 (`fix(ADV-0076): refuse deprecated evaluators in pipe mode`)
**Change shape**: logic (a new refusal branch in the pipe-mode dispatch, plus refactoring the shared refusal text)

## Outcome: evaluator trio NOT RUN (recorded skip)

The input was generated
(`agentive review-input ADV-0076` → `.adversarial/inputs/ADV-0076-code-review-input.md`, full format,
5,846 lines), but the trio could not run from this worktree:

- The worktree has **no `.env`**, so no provider keys are available. The handoff forbids
  borrowing another clone's environment (litellm loads a `.env` at import time;
  ADV-0074 retro incident 1), and agents must never create or modify `.env`.
- The worktree has **no library-installed evaluators** (`.adversarial/evaluators/` is gitignored and
  empty here). The installed `code-reviewer` is in any case on a retired model (ADV-0080).

This is not a silent skip. Compensating coverage:

- Phase 5b `/code-review` on `main...HEAD` (see `ADV-0076-review-pass.md`)
- Tier 2 background `code-reviewer` agent (read-only), same record
- Real-process verification and a file-mode parity diff against `main` (see review-pass record)

If the operator wants the trio anyway, run it from a clone that has `.env` and the evaluators installed,
against the input file above.
