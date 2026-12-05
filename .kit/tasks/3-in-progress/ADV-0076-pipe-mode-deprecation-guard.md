# ADV-0076: Apply the deprecated-evaluator refusal in pipe mode

**Status**: In Progress
**Priority**: high
**Assigned To**: feature-developer-v5
**Estimated Effort**: 1.5-3 hours
**Created**: 2026-12-04
**Updated**: 2026-12-05 (unblocked; code references verified on `main` @ 56ed0cf)

## Related Tasks

**Depends On**: ADV-0074 (PR #82, merged 2026-12-05) and ADV-0075 (PR #83, merged 2026-12-05) — both in
**Blocks**: any adversarial-workflow release that includes pipe mode (RELEASE BLOCKER)

## Overview

ADV-0074 added a pipe-mode dispatch path; ADV-0075 added the refusal at the
file-mode dispatch point. On `main` today the pipe-mode branch returns before
the refusal runs, so `adversarial <deprecated-evaluator> - ` (or `--json`) runs
a deprecated or retired evaluator silently. This task closes that gap.

**Evidence** (`main` @ 56ed0cf, `adversarial_workflow/cli.py`):

- `main()` lines 3035-3036: `if args.file == "-" or args.json: return _run_evaluator_pipe_mode(args)`
- `main()` lines 3046-3052: `_refuse_superseded_evaluator(config_to_use, args.file, allow=..., known_names=set(evaluators))` — reached only in file mode
- `_run_evaluator_pipe_mode(args)` (line 2600) never calls the refusal

Also recorded as a deferred finding in `.kit/context/reviews/ADV-0074-review-pass.md`
(finding 1; bot round 1 thread 4, Major).

## Requirements

### Functional Requirements

1. In pipe mode, a `deprecated` or `retired` evaluator is refused **before any
   model call and before stdin is read**, with exit 1 (ADV-0074 decision 1:
   1 = no result).
2. With `--json`, the refusal prints exactly one
   `{"error": {"code": "deprecated_evaluator", "message": ...}}` object on stdout
   and nothing else. The message names the replacement (`replaced_by`) when there
   is one. `retired` uses the same code.
3. Without `--json`, stdout stays empty; the human-readable refusal goes to stderr.
4. `--allow-deprecated` runs the evaluator in pipe mode. The warning goes to
   **stderr**, so stdout carries only the result.
5. The refusal logic is shared with file mode — one source of truth for what
   counts as superseded and what the message says. File-mode output, exit codes
   and messages do not change.
6. `deprecated_evaluator` is documented wherever ADV-0074 lists its error codes
   (README) and noted in `CHANGELOG.md`.

### Design constraints (verified in the code)

- `_refuse_superseded_evaluator` **prints to stdout** and returns a bool. Calling
  it as-is from pipe mode would corrupt `--json` output. Capture or restructure;
  do not let its text reach stdout in pipe mode.
- It needs `known_names`, which is `set(evaluators)` — a local of `main()`.
  `_run_evaluator_pipe_mode(args)` does not receive it today.
- `_run_evaluator_pipe_mode` already captures progress output with
  `contextlib.redirect_stdout` and reports failures through
  `report_pipe_error(code, message, json_output=...)` from
  `adversarial_workflow/evaluators/runner.py`. Follow that pattern.
- The file-mode hint prints `Run instead: adversarial <replacement> <file>`.
  In pipe mode the file argument may be `-`; make sure the hint is still a
  command that works.

## TDD Workflow (Mandatory)

Failing tests first, in `tests/test_cli_pipe_mode.py` (or a sibling file):

- [ ] deprecated evaluator via `-`, plain: exit 1, stdout empty, stderr names the replacement
- [ ] deprecated evaluator via `-` with `--json`: exit 1, stdout is one JSON object with code `deprecated_evaluator`
- [ ] deprecated evaluator via a file path with `--json`: same
- [ ] `retired` evaluator: refused the same way
- [ ] `--allow-deprecated`: runs; stdout is only the result; warning on stderr
- [ ] deprecated evaluator reached via an alias, and via `evaluate --evaluator NAME`
- [ ] replacement not installed: message still valid, still one JSON object
- [ ] current evaluator in pipe mode: unchanged
- [ ] refusal happens without reading stdin and without a model call
- [ ] Coverage: 80%+ for new code

## Acceptance Criteria

- [ ] All six functional requirements implemented
- [ ] File mode byte-identical to `main` for deprecated, alias, normal and built-in evaluators (stdout, stderr, exit code) — use the parity method in `.kit/context/REVIEW-INSIGHTS.md`, "ADV-0074: Prove file mode unchanged"
- [ ] Failure paths exercised in a real process, not only pytest
- [ ] All tests passing; `./scripts/core/ci-check.sh` clean
- [ ] PR opened; CI green; bot threads resolved
- [ ] Human review approved
- [ ] NOT released: no version bump, tag or publish

## Out of Scope

- Releasing. ADV-0075's Release Gate still applies (see its spec in `5-done/`).
- ADV-0077 (verdict extraction), ADV-0078 (file-mode non-UTF-8), ADV-0079 (`python -m` exit code), ADV-0080 (stale library evaluators)
- File-mode exit codes (#74)
- Changing what counts as superseded (`evaluators/lifecycle.py`)

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Write failing tests | 0.5 hours | [ ] |
| Implement | 0.5-1 hours | [ ] |
| PR + bot rounds | 0.5-1.5 hours | [ ] |

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
