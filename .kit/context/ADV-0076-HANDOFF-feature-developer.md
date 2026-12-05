# ADV-0076: Pipe-mode deprecation guard - Implementation Handoff

**You are the feature-developer. Implement this task directly. Do not delegate or spawn other agents.**

**Date**: 2026-12-05
**From**: planner-f5
**To**: feature-developer-v5
**Task**: `.kit/tasks/3-in-progress/ADV-0076-pipe-mode-deprecation-guard.md`
**Status**: Ready for implementation
**Evaluation**: Skipped — small change in one dispatch path, design constraints verified in code; the gap itself was found by `/code-review` and CodeRabbit on PR #82
**Review Flags**: none declared in the spec (code review only)

---

## Session topology (REQUIRED)

- **Target codebase**: `.` (single-repo mode: planning and code together)
- **Worktree**: `/Users/broadcaster_three/Github/adversarial-workflow-worktrees/ADV-0076`
- **Branch**: `feature/ADV-0076-pipe-mode-deprecation-guard` (created by the planner from `origin/main`)
- **Verify, never create**: run `pwd` and `git branch --show-current` first. If either
  is wrong, STOP and tell the operator. Never `git checkout -b` or `git switch -c`.
- The task is already in `3-in-progress/`. Do not run `project start`.

## Your mission

Unlike ADV-0074 and ADV-0075, nothing is written. This is a real TDD task:
make pipe mode refuse deprecated and retired evaluators, with a JSON error
object under `--json`, without changing file mode. The spec's Requirements and
"Design constraints" sections are the authority — read them first.

## What the planner verified, and how

All from `main` @ 56ed0cf, read directly in `adversarial_workflow/cli.py`:

| Claim | Status | Source |
|---|---|---|
| Pipe mode returns before the refusal | VERIFIED | `main()` lines 3035-3036 vs 3046-3052 |
| `_refuse_superseded_evaluator(config, file_arg, allow, known_names) -> bool` prints to stdout | VERIFIED | lines 2345-2386 (`print(...)` calls, no `file=`) |
| `known_names` is `set(evaluators)`, a local of `main()` | VERIFIED | line 3050 |
| Pipe mode captures progress with `contextlib.redirect_stdout` and reports via `report_pipe_error(code, message, json_output=...)` | VERIFIED | lines 2600-2667 |
| `report_pipe_error` lives in `adversarial_workflow/evaluators/runner.py` | VERIFIED (import only) | line 2610; its body NOT read by planner |
| A deprecated evaluator actually runs in pipe mode today | PREDICTED from the code path; reproduced by the ADV-0074 implementer per `.kit/context/reviews/ADV-0074-review-pass.md` finding 1 | not re-run by planner |
| Where the error codes are listed in README | UNVERIFIED | find it; ADV-0074 added the list |

Line numbers are from 56ed0cf and will drift.

## Starting point

1. Reproduce the gap in a real process before writing code (a `status: deprecated`
   evaluator with `replaced_by`, run with `-` and with `--json`). Confirm it runs
   instead of refusing. That is your failing input.
2. Write the failing tests listed in the spec.
3. Implement. One reasonable shape — yours to improve on: split the decision and
   message out of `_refuse_superseded_evaluator` so file mode prints them exactly
   as now and pipe mode routes them to stderr / `report_pipe_error`. Whatever
   shape you choose, file mode's printed output must not change by a byte.

## Things that will bite

- **stdout discipline.** In pipe mode stdout carries only the result or one JSON
  error object. The `--allow-deprecated` warning and the plain-mode refusal text
  go to stderr.
- **Refuse before reading stdin.** The refusal must not block on, or consume, piped input.
- **`-` in the hint.** The file-mode hint is `Run instead: adversarial <replacement> <file>`;
  with `-` as the file argument, check the suggested command is still runnable.
- **`evaluate --evaluator NAME`** selects a different config inside
  `_select_evaluator`; the refusal must apply to the evaluator that will actually run.
- **Existing ADV-0075 tests** (`tests/test_evaluator_lifecycle.py`) pin file-mode
  behaviour. If one of them needs editing, stop and ask why.

## Environment notes

- **Venv**: see the starter's LAUNCH block for whether the worktree already has
  a `.venv`. If it does not and `pip install -e ".[dev]"` is denied, STOP and ask
  the operator. **Do not borrow another clone's venv**: litellm calls
  `load_dotenv()` at import time and will load that clone's `.env` and API keys
  without anyone sourcing them (`.kit/context/REVIEW-INSIGHTS.md`,
  "ADV-0074: litellm loads a `.env` at import time"; ADV-0074 retro incident 1).
- No model call is needed for this task: the refusal happens before any call, and
  the `--allow-deprecated` path can use the stubbed-model harness from
  `tests/test_cli_pipe_mode.py`. If you believe a live call is needed, ask first.
- `.env` and 1Password setup are parked. Do not change them.
- The installed `code-reviewer` evaluator is on a retired model (ADV-0080; see the
  ADV-0074 retro, "What Was Surprising" 3). If the evaluator tier cannot run, say
  so in the review notes rather than skipping silently.
- `git push --force-with-lease` was denied in the ADV-0074 session. Avoid needing
  it: do not rebase after the first push unless you must.

## Test approach

```bash
pytest tests/test_cli_pipe_mode.py tests/test_evaluator_lifecycle.py -v
pytest tests/ -v
./scripts/core/ci-check.sh
python3 scripts/core/pattern_lint.py adversarial_workflow/cli.py adversarial_workflow/evaluators/*.py
```

Real-process checks (console script `adversarial`, not `python -m`, which always
exits 0 — ADV-0079):

- deprecated evaluator, `-`, plain → exit 1, empty stdout, replacement named on stderr
- deprecated evaluator, `--json` → exit 1, stdout parses as one JSON object, code `deprecated_evaluator`
- retired evaluator → same
- `--allow-deprecated` → proceeds; warning on stderr only
- current evaluator in pipe mode → unchanged
- file mode, deprecated and current evaluators → byte-identical to `main`

## Out of scope

- Releasing: no version bump, tag or publish.
- ADV-0077, ADV-0078, ADV-0079, ADV-0080 — even where you trip over them.
- File-mode exit codes (#74); what counts as superseded (`lifecycle.py`).

## PR and bots

- Title: `fix(ADV-0076): refuse deprecated evaluators in pipe mode`
- Body: what was the gap, the new error code, what was verified in a real process,
  and that nothing is released.
- Bots on this repo: CodeRabbit and Cursor Bugbot both ran on PR #83
  (`gh pr checks 83 --json name,state`; `gh api repos/movito/adversarial-workflow/pulls/83/reviews`).
- Planning artifacts pushed after approval cost an extra bot round (ADV-0074 retro).
  Push the review starter and task move together with your last code commit where you can.
- No round cap on bot triage; always fix Major/Critical. The operator decides when to stop.

## If blocked

State what you tried, what failed, and what you need. Leave the branch as it is
and report to the operator.

---

**Task File**: `.kit/tasks/3-in-progress/ADV-0076-pipe-mode-deprecation-guard.md`
**Handoff Date**: 2026-12-05
**Coordinator**: planner-f5
