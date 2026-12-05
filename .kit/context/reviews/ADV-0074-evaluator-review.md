# ADV-0074 Evaluator Review

**Date**: 2026-12-05
**Branch**: `feature/text-in-evaluation-core` @ 2aa54cd (rebased onto `main` @ c72e51f)
**Input**: `agentive review-input ADV-0074 --format full` (7,649 lines; logic change → full)
**Run from**: the main clone (`/Users/broadcaster_three/Github/adversarial-workflow`), because the
worktree has no library evaluators and no `.env`. Key use approved by Fredrik on 2026-12-05.

## Tiers

| Tier | Evaluator | Model | Result |
|------|-----------|-------|--------|
| Fast | `code-reviewer-fast` | gemini-2.5-flash | CONCERNS (4 findings) |
| Deep | `code-reviewer` | o1 | **Did not run**: `NotFoundError — The model o1 has been deprecated` |
| Deep (substitute) | `gemini-code` | gemini-3.1-pro-preview | APPROVED (1 LOW) |
| Security | `claude-code` | claude-sonnet-4-5 | **Did not run**: no `ANTHROPIC_API_KEY` in `.env` |

The installed `code-reviewer` evaluator in the main clone still points at the retired `o1`.
That is the stale-evaluator problem ADV-0075 detects; the globally installed `adversarial`
(1.0.1) predates ADV-0075, so it called the retired model instead of refusing. Follow-up:
refresh the main clone's library evaluators.

## Findings and dispositions

### code-reviewer-fast

1. **`extract_verdict` misses lowercase / punctuated / custom verdicts** (`validation.py`).
   Speculative as written (`re.IGNORECASE` is set). A concrete related gap was found in the
   live check: `**Verdict:** NEEDS_REVISION` (colon inside the bold) is not detected, which
   is exactly what the built-in `evaluate` evaluator emits. Verified pre-existing on `main`.
   **Deferred** — follow-up task candidate; recorded in the PR body.
2. **Non-UTF-8 file crashes file mode** (`runner.py`). Reproduced: `UnicodeDecodeError`
   traceback, exit 1 — **identical on `main`**. File mode is meant to be unchanged in this PR.
   **Deferred** — pre-existing; recorded in the PR body.
3. **`_select_evaluator` error hidden by `redirect_stdout` in file mode**. **False**: file mode
   never enters the redirect; the parity run shows file-mode output byte-identical to `main`.
   **No change.**
4. **`ResolutionError` may propagate from direct `complete_evaluation` callers**. By design:
   the core's contract is "raises on failure"; adapters catch. **No change.**

### gemini-code (deep substitute)

1. **[LOW] `sys.stdin.read()` is unbounded before the 700-line check** (`cli.py`).
   **Deferred** — pipe mode targets specs and issues; the 700-line guard is the agreed
   interface (decision 2). Candidate hardening for the MCP step.

## Verdict

No correctness finding attributable to this PR. Two pre-existing defects surfaced and are
recorded for follow-up. Security tier not run (no key) — stated in the PR.
