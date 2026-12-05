# ADV-0074 Review Pass (Phase 5b)

**Date**: 2026-12-05
**Diff**: `origin/main...HEAD` after the rebase (2aa54cd)
**Review Flags**: none declared (spec and handoff agree) → code review only
**REVIEW-PIPELINE.md**: not present in this repo; `/code-review` run at its default effort

## Passes run

| Pass | Effort | Result |
|------|--------|--------|
| `/code-review` | default | 5 findings (2 important, 3 nit) |
| Flagged dimensions | — | none declared |

## Findings and dispositions

1. **[important] Pipe mode bypasses the deprecated-evaluator refusal** (`cli.py`, early
   return to `_run_evaluator_pipe_mode`). **Deferred — ADV-0076**, per the handoff. Verified
   in a real process; stated in the PR body and CHANGELOG. Nothing is released before
   ADV-0076 lands.
2. **[important] stdin that is not valid UTF-8 crashes `--json` with a traceback**, and stdin
   was decoded with the locale encoding while files use UTF-8. Reproduced under
   `LC_ALL=en_US.UTF-8` (traceback, no JSON on stdout); under `LC_ALL=C` the bytes passed
   through. **Fixed**: stdin is read from `sys.stdin.buffer` and decoded as UTF-8; failure
   returns one `input_unreadable` error object, exit 1. Two tests added
   (`test_stdin_that_is_not_utf8_is_a_json_error`,
   `test_stdin_is_decoded_as_utf8_whatever_the_locale`); real-process recheck passes.
   Adds one error code to the decision-3 list (shape unchanged).
3. **[nit] Few-line, very large input passes the 700-line guard** (`runner.py`). File mode
   also warns on estimated tokens. **Deferred** — decision 2 fixed the guard as a line
   count; a token threshold is a follow-up candidate (pairs with the evaluator's LOW on
   unbounded `stdin.read()`).
4. **[nit] `invalid_arguments` message carries captured progress lines** (e.g. `Using
   evaluator: X`), and stderr shows `Error: Error: ...`. **Deferred** — cosmetic; the code
   and exit status are correct. Follow-up candidate.
5. **[nit] A file literally named `-` is now read as stdin.** **Deferred** — standard CLI
   convention; `./-` still works. Noted in the PR body.

## Skips

- Security dimension not flagged. The `claude-code` evaluator tier could not run (no
  `ANTHROPIC_API_KEY`); see `ADV-0074-evaluator-review.md`.

## Bot round 1 (CodeRabbit, on 08d29b3) — 7 threads; Bugbot passed with no comments

| # | Severity | Thread | Disposition |
|---|----------|--------|-------------|
| 1 | Minor | stdin fully buffered before the 700-line check | **Deferred** — the line limit is a cost guard (decision 2), not a memory guard; same as the evaluator LOW. Follow-up candidate with a token threshold. |
| 2 | Minor | `Path.is_file()` raises `PermissionError` before the `try` → no JSON | **Fixed** — `OSError` → `file_unreadable`; test added. |
| 3 | Minor | argparse failures (`--timeout abc`) exit 2 with no JSON | **Documented** — standard argparse behaviour; README now states the exception. |
| 4 | Major | pipe mode bypasses the deprecation refusal | **Tracked as ADV-0076** (handoff: do not fix here). |
| 5 | Minor | LiteLLM prints `Provider List` to stdout before raising → breaks `--json` | **Fixed** — verified real litellm prints to stdout; pipe adapter redirects stdout to stderr around the model call (file mode unchanged); test + real-process check. |
| 6 | Minor | README examples use `arch-review-fast`, not installed by default | **Fixed** — examples use built-in `evaluate`; install command shown for library evaluators. |
| 7 | Minor | README should note argparse exit 2 | **Fixed** with #3. |

## Bot round 2 (on 9cbc471) — CodeRabbit APPROVED; Bugbot passed; 2 follow-ups on resolved threads

| Thread | Follow-up | Disposition |
|--------|-----------|-------------|
| `evaluation.py` (LiteLLM banner) | Direct `evaluate_content` callers can still get the banner on stdout; the docstring promised "prints nothing" | **Docstring corrected** — the core prints nothing itself and documents that callers needing a clean stdout must guard it. Not setting `litellm.suppress_debug_info` in the core: the file adapter calls the same core, so it would change file mode's error output, which this PR keeps identical to `main`. **Requirement for the MCP step**: a stdio MCP server must suppress LiteLLM diagnostics (not redirect process-wide stdout, which would also divert protocol output). |
| README failure contract | `{"error": {"code", "message"}}` shorthand is not valid JSON | **Fixed** — concrete example. |
