# ADV-0076 Review Pass (Phase 5b)

**Date**: 2026-12-06
**Review flags declared**: none (code review only)
**Note**: `.kit/context/workflows/REVIEW-PIPELINE.md` does not exist in this repo, so `/code-review` ran at its default effort.

## Passes run

| Pass | Effort | Input | Result |
|---|---|---|---|
| `/code-review` | default | `main...HEAD` @ 9733fc7 | 5 findings (4 nit, 1 pre-existing) |
| Tier 2 `agentive-workflow:code-reviewer` (background, read-only) | — | diff scope from the spawn prompt, @ 9733fc7 | CHANGES_REQUESTED: 1 HIGH, 1 MEDIUM, 1 MINOR, 2 NIT; no correctness bugs in the refusal logic |
| Adversarial evaluator trio | — | — | NOT RUN, see `ADV-0076-evaluator-review.md` |

## Findings and dispositions

| # | Source | Severity | Finding | Disposition |
|---|---|---|---|---|
| 1 | /code-review | nit | With `--allow-deprecated` and an invalid `--timeout`, the deprecation warning leaked into the `invalid_arguments` JSON message (both used the `progress` buffer) | **Fixed**: the warning goes straight to stderr. Test `test_warning_stays_out_of_a_later_argument_error` |
| 2 | /code-review + Tier 2 | nit | "Run instead" drops flags other than the file and `--json` (`--source`, `--timeout`) | **Deferred**: file mode's hint has always dropped extra flags; the hint names the replacement command, not a replay. The docstring states the scope |
| 3 | /code-review + Tier 2 | nit / MEDIUM | In pipe mode `--check-citations` was rejected before the deprecation refusal, the reverse of file mode | **Fixed**: the guard now runs after the refusal. Tests `test_deprecation_outranks_check_citations`, `test_check_citations_still_unsupported_for_current_evaluators` |
| 4 | /code-review | pre_existing | `known_names` falls back to built-ins when discovery raises, so an installed replacement is reported as "not installed" | **Deferred**: pre-existing in file mode (ADV-0075); pipe mode now shares it. Candidate follow-up |
| 5 | /code-review | nit | `test_message_has_no_ansi_codes` could not fail (colour constants are fixed at import) | **Fixed**: the test patches `RED`/`YELLOW`/`RESET` to real codes |
| 6 | Tier 2 | HIGH | No real-process evidence for the pipe-mode refusal | **Fixed**: `TestRealProcess` (3 subprocess tests through a real OS pipe); manual console-script runs listed below |
| 7 | Tier 2 | MINOR | Pipe-mode stderr refusal has no colour or indentation, unlike file mode | **Deferred / intentional**: pipe mode reports through the shared `report_pipe_error`; the same text is the JSON `message` and must carry no ANSI codes |
| 8 | Tier 2 | NIT | No pipe-mode test for a filename that needs quoting | **Fixed**: `test_suggested_command_quotes_the_file` |

## Real-process verification (console script `.venv/bin/adversarial`, provider keys blank)

Before the fix (branch = `main` code): a deprecated evaluator via `-`, `--json`, file + `--json`, an alias and `evaluate --evaluator`
was **not refused**. Every run got as far as `missing_api_key`, which happens after stdin is read.

After the fix:

- `old-review -` → exit 1, stdout empty, refusal and `Run instead: adversarial new-review -` on stderr
- `old-review - --json`, `old-review doc.md --json`, `oldrev - --json`, `evaluate --evaluator old-review - --json` → exit 1, stdout one `deprecated_evaluator` object
- `--allow-deprecated` → warning on stderr only. With a stubbed model, exit 0, stdout is one result object, no log written
- `new-review - --json` → unchanged (`missing_api_key` without a key)
- stdin held open for 15s (`sleep 15 | adversarial old-review - --json`) → refused in 2s, so stdin was never read

## File-mode parity against `main`

The stubbed-model driver ran on the unmodified code (= `main`) and on the branch, after each code change. There were 9 cases:
deprecated, deprecated with a quoted filename, alias, `evaluate --evaluator`, retired with the replacement missing,
`--allow-deprecated`, normal, built-in `evaluate`, and `--source` in file mode. stdout, stderr, exit code and log files
are **identical**, apart from the `**Generated**:` timestamp line in logs.

## Bot round 1 (PR #84)

| Bot | Severity | Finding | Disposition |
|---|---|---|---|
| Cursor Bugbot | Low | `--check-citations` was rejected after the `--allow-deprecated` warning and timeout selection, so stderr showed setup lines for a run that never happens | **Fixed**: order is now select → refuse → citations → warn → timeout. Test `test_check_citations_refusal_prints_no_setup_lines` |
| CodeRabbit | Minor | The hint could suggest `adversarial review - --json` when `replaced_by` is a static command, and that would not parse | **Fixed in pipe mode**: static names are left out of `known_names`, and the replacement is named as a built-in command. Test `test_replacement_named_like_a_static_command_is_not_suggested`. File mode is unchanged (still byte-identical), so the same edge case there is a deferred pre-existing issue |

## Bot round 2 (PR #84)

| Bot | Severity | Finding | Disposition |
|---|---|---|---|
| CodeRabbit | Minor | Pipe-mode `known_names` still held aliases of an evaluator skipped at registration (e.g. `review-alt` of a local `review`), so the hint could suggest a command that does not exist | **Fixed**: `main()` records the names and aliases it actually registers (`evaluator_commands`). Pipe mode suggests only those; anything discovered but not registered is named without a command. Tests `test_alias_without_a_command_is_not_suggested`, `test_registered_alias_is_suggested`. File-mode parity re-verified |

## Bot round 3 (PR #84)

| Bot | Severity | Finding | Disposition |
|---|---|---|---|
| Cursor Bugbot | Medium | A `replaced_by` naming a static command that is not a discovered evaluator (`init`, `library`) fell through to "not installed, install it" | **Fixed**: `not_commands` now also contains `STATIC_COMMANDS`. Test `test_static_command_replacement_is_not_reported_missing` (parametrized) |
| Cursor Bugbot | Low | The hint claimed a name clash for aliases (`review-alt`) whose own name does not clash | **Fixed**: neutral wording, "'X' is not available as an evaluator command, so no command can be suggested." |
| CodeRabbit | — | Round 3 review: no new threads | — |
