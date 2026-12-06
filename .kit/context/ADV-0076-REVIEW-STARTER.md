# ADV-0076 Review Starter: Refuse deprecated evaluators in pipe mode

**PR**: https://github.com/movito/adversarial-workflow/pull/84
**Branch**: `feature/ADV-0076-pipe-mode-deprecation-guard`
**Task**: `.kit/tasks/4-in-review/ADV-0076-pipe-mode-deprecation-guard.md`
**Release blocker for**: any release that includes pipe mode (ADV-0074)

## What this does

On `main`, pipe mode (`-` or `--json`) returned before ADV-0075's refusal ran, so a deprecated or
retired evaluator ran silently. Now pipe mode:

1. Refuses deprecated and retired evaluators with exit 1, **before stdin is read and before any model call**.
   This covers aliases and `evaluate --evaluator NAME`.
2. With `--json`, prints exactly one `{"error": {"code": "deprecated_evaluator", "message": ...}}`.
   The message names the replacement and a runnable command (`adversarial new-review - --json`).
3. Without `--json`, keeps stdout empty; the refusal goes to stderr.
4. With `--allow-deprecated`, runs, with the warning on stderr only.

File mode is unchanged byte for byte (see Verification).

## Files changed

| File | What |
|------|------|
| `adversarial_workflow/cli.py` | `_supersession_notice()` (new, the single source of the refusal text), `_print_supersession_warning()` (new), `_refuse_superseded_evaluator()` (now a file-mode wrapper), `_run_evaluator_pipe_mode()` (refusal and reordered setup), call site in `main()` |
| `tests/test_cli_pipe_deprecation.py` | **New**: 30 tests, 3 of them real subprocess tests through an OS pipe |
| `README.md` | Pipe-mode section: `deprecated_evaluator` |
| `CHANGELOG.md` | Unreleased: pipe-mode entry updated |
| `.kit/context/reviews/ADV-0076-*.md` | Evaluator record (recorded skip) and review-pass record |

## Review focus areas

1. **Order in `_run_evaluator_pipe_mode`**: select the evaluator → deprecation refusal → `--check-citations`
   rejection → `--allow-deprecated` warning → timeout → read input. Each print step is captured and sent to
   stderr. An `invalid_arguments` message now holds only the failing step's text.
2. **`_supersession_notice(..., shadowed=...)`**: pipe mode suggests only names `main()` actually registered as commands (`evaluator_commands`, names and aliases).
   A replacement that is not an evaluator command (a built-in command such as `init`, or an evaluator or alias skipped at registration such as `review`) is named but neither suggested nor reported missing.
   File mode passes no `shadowed` set and the full `known_names`, so its text is unchanged.
3. **Small behaviour change in pipe mode only**: `--check-citations` used to be rejected before the evaluator was
   chosen. Now an unknown `--evaluator` or a deprecated evaluator is reported first (file-mode order).

## Verification

- TDD: the tests were written first, and 13 failed on unmodified code.
- Real process (`.venv/bin/adversarial`, keys blank): the gap was reproduced before the fix, and every spec case
  passes after it. With stdin held open for 15s, the refusal returned in about 2s.
- **File-mode parity against `main`**: 9 cases with a stubbed model, run after each code change. stdout, stderr,
  exit codes and logs are identical apart from log timestamps.
- `./scripts/core/ci-check.sh`: 794 passed. GitHub CI: green on round 0.

## Reviews

- `/code-review` and a read-only code-reviewer agent (pre-PR): see `.kit/context/reviews/ADV-0076-review-pass.md`.
- Adversarial evaluator trio: **not run**. The worktree has no `.env` and no installed evaluators
  (`.kit/context/reviews/ADV-0076-evaluator-review.md`).
- Bots, round 1: Bugbot (Low, setup lines printed before the `--check-citations` rejection) and CodeRabbit
  (Minor, the hint could suggest a static command). Round 2: CodeRabbit (Minor, alias of a skipped evaluator). Round 3: Bugbot (Medium, static-command replacement reported missing; Low, hint wording). All fixed.

## Deferred (decide whether to file follow-ups)

- The "Run instead" hint drops `--source`/`--timeout` (file mode has always done the same).
- Pre-existing: if evaluator discovery fails, `known_names` falls back to built-ins, so an installed replacement
  is reported as "not installed".
- Pre-existing in file mode: a replacement named like a static command (e.g. `review`) is still suggested as
  `adversarial review <file>`. Left alone to keep file mode byte-identical.

## NOT released

No version bump, tag or publish. ADV-0075's Release Gate still applies.
