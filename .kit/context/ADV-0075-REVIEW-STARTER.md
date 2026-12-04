# ADV-0075 Review Starter: Refuse deprecated evaluators

**PR**: https://github.com/movito/adversarial-workflow/pull/83
**Branch**: `feature/ADV-0075-refuse-deprecated-evaluators`
**Closes**: #77, #78

## What this does

The evaluator library marks superseded evaluators with `status: deprecated`
and `replaced_by`. Before this PR, the CLI silently dropped those fields with
an "Unknown fields" warning and ran the evaluator on its old model. Now:

1. **Refuses** deprecated/retired evaluators at exit 1, naming the replacement
2. **`--allow-deprecated`** overrides the refusal with a warning
3. **`list-evaluators`** shows `[deprecated -> name]` markers
4. **`--help`** flags deprecated commands with `[DEPRECATED, use ...]`
5. **No "Unknown fields" warning** for lifecycle fields

## Files changed (7 files, +620 / -2)

| File | Lines | What |
|------|-------|------|
| `adversarial_workflow/evaluators/lifecycle.py` | +44 | **New**: `is_superseded()`, `supersession_summary()`, `SUPERSEDED_STATUSES`, `LIFECYCLE_FIELDS` |
| `adversarial_workflow/evaluators/config.py` | +12 | Lifecycle fields on `EvaluatorConfig`: `status`, `deprecated_at`, `replaced_by`, `released`, `replaces` |
| `adversarial_workflow/evaluators/discovery.py` | +50 | `_normalise_lifecycle_fields()`, lifecycle fields in `known_fields` set |
| `adversarial_workflow/cli.py` | +85/-2 | `_refuse_superseded_evaluator()`, `_lifecycle_marker()`, `_evaluator_help()`, `--allow-deprecated` arg |
| `tests/test_evaluator_lifecycle.py` | +402 | **New**: 53 tests across 7 test classes |
| `CHANGELOG.md` | +8 | Unreleased section |
| `README.md` | +21 | Lifecycle fields table and "Deprecated Evaluators" section |

## Commits (5)

1. `4d268d9` **feat**: refuse deprecated evaluators and name the replacement (the patch)
2. `a9699d6` **fix(tests)**: make lifecycle subprocess tests robust against LiteLLM key resolution
3. `6f824ff` **fix**: quote filenames in replacement command and harden env_without_keys
4. `51c4de6` **fix(tests)**: blank common provider keys explicitly in env_without_keys
5. `353b22f` **chore**: move ADV-0075 to in-review, add review starter

## Review focus areas

1. **`_refuse_superseded_evaluator()` in cli.py** (~30 lines): The core refusal logic. Check the message format, the `shlex.quote()` on filenames, and the `--allow-deprecated` override path.

2. **`_normalise_lifecycle_fields()` in discovery.py** (~40 lines): Type validation and YAML date coercion. Validates that `status` is a non-empty string, `replaced_by`/`replaces` are strings, `deprecated_at`/`released` are strings or dates.

3. **`env_without_keys` fixture** in tests: Blanks API keys to empty strings (not removed) so `load_dotenv(override=False)` cannot restore them from a developer `.env`.

## Decisions for Fredrik

- [ ] `retired` is refused (same as `deprecated`) — currently implemented, but flag in task spec
- [ ] Exit code is 1 for refusal — #74 on exit-code overloading is still open

## CI Status

- ✅ All CI checks green (PR #81 merged, branch rebased onto main)

## NOT released

Per the Release Gate in the task spec: merging to main is allowed, but
publishing to PyPI is gated on upstream evaluator library and kit changes.

## Bot review summary

| Bot | Result |
|-----|--------|
| BugBot | Pass, no findings |
| CodeRabbit | 2 findings fixed + 1 follow-up fixed, all threads resolved |

## Test coverage

- 700 tests passing (full suite)
- 53 new lifecycle tests
- 67% overall coverage
- lifecycle.py and config.py at 100%
