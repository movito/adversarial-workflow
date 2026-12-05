# ADV-0074 Review Starter — Text-in evaluation core and pipe mode

**PR**: https://github.com/movito/adversarial-workflow/pull/82
**Branch**: `feature/text-in-evaluation-core` (predates the task ID; not renamed)
**Task**: `.kit/tasks/4-in-review/ADV-0074-text-in-evaluation-core-pipe-mode.md`
**Date**: 2026-12-05
**Status**: CI green (32 checks). CodeRabbit APPROVED `6a8908c`, the last commit that changes code; later commits change only the task file and this starter. Bugbot passed with no findings. All review threads resolved.

## What to review

The PR body is the authority for design, error codes and evidence. In short:

- `evaluators/evaluation.py` (new) — `evaluate_content()` / `EvaluationResult`: text in, verdict out; raises on failure.
- `evaluators/runner.py` — file adapter over the core, plus pipe-mode output (`run_evaluator_on_text`, `report_pipe_error`).
- `utils/validation.py` — `extract_verdict(text)`; the log validator wraps it.
- `cli.py` — `-`, `--json`, `--source`; `_select_evaluator` / `_select_timeout` helpers; `_run_evaluator_pipe_mode`.

### Commits

| Commit | What |
|--------|------|
| `2aa54cd` | The feature, rebased onto `main` @ c72e51f (ADV-0075 merged) |
| `08d29b3` | stdin decoded as UTF-8; `input_unreadable` (found by `/code-review`) |
| `9cbc471` | CodeRabbit round 1: LiteLLM stdout banner kept off pipe-mode stdout; `is_file()` OSError → `file_unreadable`; README examples |
| `6a8908c` | CodeRabbit round 2: core docstring states its stdout contract; valid JSON example |

## Where to look hardest

1. **Rebase resolution in `cli.py` main dispatch** — file mode must call
   `_refuse_superseded_evaluator` between `_select_evaluator` and `_select_timeout`, as on
   `main`. Verified: file-mode stdout, stderr, logs and exit codes byte-identical to `main`
   on a fixture project (stubbed model), including deprecated-evaluator refusal by name and alias.
2. **Pipe mode does NOT refuse deprecated evaluators** — known gap, **ADV-0076**. Verified in a
   real process. Nothing is released until ADV-0076 lands.
3. **Interface additions beyond the confirmed decisions** — one new error code,
   `input_unreadable` (shape unchanged); command lines argparse cannot parse exit 2 with no
   JSON (documented in README as the one exception).
4. **LiteLLM stdout banner** — pipe adapter redirects stdout to stderr around the model call.
   The core does not set `litellm.suppress_debug_info`, to keep file-mode error output
   identical; a stdio MCP server will need to (recorded requirement).

## Evidence

- 764 tests pass locally; `./scripts/core/ci-check.sh` clean (run with the main clone's venv,
  ruff 0.15.5; CI ran the pinned 0.14.7 — green).
- Failure paths exercised in real processes (no reachable key): `missing_api_key`,
  `input_empty`, `input_too_large` at 701 lines, 700 lines and `ADVERSARIAL_UNATTENDED=1`
  proceed, `unsupported_option`, `invalid_arguments`, `file_not_found`, `input_unreadable`,
  unknown-model `llm_error` with stdout still valid JSON.
- Live (gpt-4o): built-in `evaluate` via pipe mode (plain and `--json --source`) from a
  folder with no project; same evaluator via file mode.

## Deferred (with reasons in `.kit/context/reviews/ADV-0074-review-pass.md`)

- stdin fully buffered before the 700-line check; no token threshold in pipe mode (cost guard
  is decision 2; follow-up candidate).
- `invalid_arguments` message carries captured progress lines (`Error: Error:` on stderr) — cosmetic.
- A file literally named `-` now means stdin; `./-` works.

## Review gates

- Evaluators: `.kit/context/reviews/ADV-0074-evaluator-review.md` — fast: CONCERNS (no finding
  attributable to this PR); deep `code-reviewer` could not run (installed evaluator on retired
  `o1` → ADV-0080), substituted `gemini-code`: APPROVED; `claude-code` not run (no Anthropic key).
- Native pass: `.kit/context/reviews/ADV-0074-review-pass.md` — `/code-review` + 3 bot rounds.

## Follow-ups filed (pre-existing on `main`)

ADV-0077 verdict extraction gaps (built-in `evaluate`'s `**Verdict:** X` not detected, so pipe
mode returns `verdict: null` in practice) · ADV-0078 file mode crashes on non-UTF-8 input ·
ADV-0079 `python -m` exits 0 · ADV-0080 installed evaluators on retired `o1`.

## Process notes for the reviewer

- During testing, borrowing the main clone's venv let litellm's import-time `load_dotenv()`
  load the main clone's `.env`; ~4 gpt-4o calls ran before key use was approved. Disclosed
  and approved afterwards.
- Not released: no version bump, tag or publish.
