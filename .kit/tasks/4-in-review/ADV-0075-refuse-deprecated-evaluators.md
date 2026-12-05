# ADV-0075: Refuse deprecated evaluators and name the replacement

**Status**: In Review
**Priority**: high
**Assigned To**: unassigned
**Estimated Effort**: 2-4 hours (apply patch, PR, bot rounds, live check)
**Created**: 2026-12-04

## Related Tasks

**Depends On**: none to open the PR. **RELEASE is gated** — see Release Gate.
**Blocks**: ADV-0076 (pipe-mode deprecation guard)
**Conflicts With**: ADV-0074 in `adversarial_workflow/cli.py` and `CHANGELOG.md` — the second to merge needs a rebase

## Overview

The evaluator library marks superseded evaluators with `status: deprecated`
and `replaced_by`. The CLI drops those fields with an "Unknown fields" warning
and runs the evaluator on its old model. This task makes the CLI refuse a
`deprecated` or `retired` evaluator with a pointer to the replacement, with
`--allow-deprecated` as the override.

Closes #77 and #78. Covers the schema half of #70.

**Context**: The implementation already exists as one commit in a patch file.
It is NOT on GitHub. This task is: apply, open the PR, shepherd review.

- Patch: `/Users/broadcaster_three/Github/Claude outputs/adversarial-workflow-refuse-deprecated-evaluators.patch`
- The patch's commit message is the authority for what it changes.

## Patch verification (2026-12-04)

Run on a tree whose content equals `origin/main` @ 4c4b5ae for every file the
patch touches:

```
git apply --check --verbose <patch>   -> 7 files checked, no errors
git apply --stat <patch>              -> 7 files changed, 595 insertions(+), 2 deletions(-)
```

Files: `CHANGELOG.md`, `README.md`, `adversarial_workflow/cli.py`,
`adversarial_workflow/evaluators/config.py`,
`adversarial_workflow/evaluators/discovery.py`,
`adversarial_workflow/evaluators/lifecycle.py` (new),
`tests/test_evaluator_lifecycle.py` (new).

Verified ON: `git apply --check` only. The handoff's claims of 700 passing
tests, ruff clean and pattern lint clean are UNVERIFIED by planner — the
implementer must re-run them after `git am`.

## Decided — do not reopen

- Refuse, never auto-route (issue #78; planner ruling 2026-09-14 per handoff).

## Decisions from Fredrik (2026-12-04)

- [x] `retired` is refused as well as `deprecated` — **Yes** (confirmed)
- [ ] The refusal exits 1 — **Wait for #74** (exit-code overloading still open; ship as-is for now, revisit when #74 lands)

## Release Gate (do NOT release early)

Per the 2026-12-04 handoff: the kit pins `adversarial_cli_version: "1.0.1"`
and its agent bodies call `code-reviewer-fast`, which a refusing CLI would stop
at every review gate (UNVERIFIED by planner — check the kit before release).
Required order across repos:

1. `movito/adversarial-evaluator-library#26` merged and tagged `v0.11.0`
2. `movito/agentive-starter-kit#158` merged (bodies move to `-v2` names)
3. agentive-workflow plugin release
4. adversarial-workflow release containing this task, then the kit's CLI pin bump

Merging the PR to `main` is allowed before steps 1-3; publishing to PyPI is not.

## Acceptance Criteria

- [ ] Branch `feature/ADV-0075-refuse-deprecated-evaluators` from `origin/main`; patch applied with `git am`
- [ ] Full test suite passes locally; `./scripts/core/ci-check.sh` clean
- [ ] Refusal exercised on the FAILING input: a `status: deprecated` evaluator exits non-zero and names `replaced_by`
- [ ] `--allow-deprecated` runs it with a warning
- [ ] A current evaluator still runs unchanged (happy path)
- [ ] `list-evaluators` shows the `[deprecated → name]` marker
- [ ] No "Unknown fields" warning for lifecycle fields; warning still fires for other unknown fields
- [ ] PR opened with `Closes #77`, `Closes #78`; CI green; bot threads resolved
- [ ] Live check with an API key: one deprecated and one current evaluator through file mode
- [ ] Fredrik's two decisions confirmed
- [ ] Human review approved
- [ ] NOT released until the Release Gate order is satisfied

## Out of Scope

- Pipe-mode guard (ADV-0076)
- Hand-editing evaluator names in this repo's `.claude/` copies — those arrive through kit #158
- `library list` / `library install` lifecycle display (#76, #79)

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Apply patch, local checks | 0.5 hours | [ ] |
| PR + bot rounds | 1-3 hours | [ ] |
| Live verification | 0.5 hours | [ ] |

## Review

- **PR**: https://github.com/movito/adversarial-workflow/pull/83
- **Review Starter**: `.kit/context/ADV-0075-REVIEW-STARTER.md`
- **Bot reviews**: BugBot pass, CodeRabbit 2+1 findings fixed and resolved
- **CI**: ✅ All green (rebased onto main after PR #81 merged)
- **Commits**: 5 (1 feat + 3 fixes from bot review + 1 chore)
- **Tests**: 700 passing, 53 new lifecycle tests
- **Decisions**: `retired` confirmed, exit code 1 ships as-is (revisit in #74)

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
