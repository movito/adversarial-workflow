# ADV-0075: Refuse deprecated evaluators - Implementation Handoff

**You are the feature-developer. Implement this task directly. Do not delegate or spawn other agents.**

**Date**: 2026-12-04
**From**: planner-f5
**To**: feature-developer-v5
**Task**: `.kit/tasks/3-in-progress/ADV-0075-refuse-deprecated-evaluators.md`
**Status**: Ready for implementation
**Evaluation**: N/A — the implementation already exists as a patch; bot and human review are the gates
**Review Flags**: none declared in the spec (code review only)

---

## Session topology (REQUIRED)

- **Target codebase**: `.` (single-repo mode: planning and code together)
- **Worktree**: `/Users/broadcaster_three/Github/adversarial-workflow-worktrees/ADV-0075`
- **Branch**: `feature/ADV-0075-refuse-deprecated-evaluators` (created by the planner from `origin/main`)
- **Verify, never create**: run `git branch --show-current` and `pwd` first. If either
  is wrong, STOP and tell the operator. Never `git checkout -b` or `git switch -c`
  in this session.
- The task is already in `3-in-progress/`. Do not run `project start`.

## Your mission

The code is written. Your job is to land it:

1. Apply the patch with `git am`.
2. Re-verify every claim the authoring session made (it is unverified here).
3. Open the PR, run the CI and bot loop, hand off for human review.

You are not redesigning anything. If the patch needs more than review-driven
fixes, stop and report.

## Starting point

```bash
git am "/Users/broadcaster_three/Github/Claude outputs/adversarial-workflow-refuse-deprecated-evaluators.patch"
```

The patch file lives outside the repo; do not copy it into the repo or commit it.
Read the patch's commit message — it is the authority for what changed.

## What the planner verified, and on what

| Claim | Status | Source |
|---|---|---|
| Patch applies to `origin/main` @ 4c4b5ae | VERIFIED (dry run only) | `git apply --check --verbose <patch>`: 7 files, no errors |
| 7 files, 595 insertions, 2 deletions | VERIFIED | `git apply --stat <patch>` |
| 59 new tests; 700 pass locally | UNVERIFIED | authoring session's handoff |
| ruff 0.14.7 format and check clean; pattern lint clean | UNVERIFIED | authoring session's handoff |
| Refusal covers aliases and `evaluate --evaluator` | UNVERIFIED | patch commit message |
| Any model was called | NOT DONE | authoring session had no API keys |

`main` has moved since the dry run (one commit adding four task specs under
`.kit/tasks/`; none of the patch's 7 files). If `git am` fails anyway, run
`git am --abort` and report — do not hand-resolve silently.

## Environment notes

- A fresh worktree has no `.venv` and no `.env`. Create a venv and run
  `pip install -e ".[dev]"`. `.env` (API keys) lives only in the main clone at
  `/Users/broadcaster_three/Github/adversarial-workflow/.env`; ask the operator
  before copying or sourcing it. Do not change `.env` or 1Password setup — parked.
- **Ruff pin**: `pyproject.toml` on `main` still has `ruff>=0.14.7` (unpinned).
  PR #81 pins `ruff==0.14.7` and is not merged yet. Install `ruff==0.14.7`
  locally so your formatting matches pre-commit. Until #81 merges, the CI
  format step on your PR may fail for reasons unrelated to this task — see
  PR #81's description. If it does, do not reformat the repo to appease a newer
  ruff; report it and wait for #81, then rebase onto `main`.
- This repo's code-review evaluator is `code-reviewer` (o3). It needs API keys.
  If keys are unavailable, say so in the PR rather than skipping silently.

## Test approach

```bash
pytest tests/test_evaluator_lifecycle.py -v
pytest tests/ -v
./scripts/core/ci-check.sh
python3 scripts/core/pattern_lint.py adversarial_workflow/cli.py adversarial_workflow/evaluators/*.py
```

**Exercise the failing input, not only the happy path** (real process, not just pytest):

- an evaluator with `status: deprecated` + `replaced_by` → non-zero exit, message names the replacement
- an evaluator with `status: retired` → refused
- the same deprecated evaluator with `--allow-deprecated` → runs, with a warning
- a deprecated evaluator reached via an alias and via `evaluate --evaluator`
- a current evaluator → unchanged
- `adversarial list-evaluators` → `[deprecated → name]` marker
- an evaluator file with a genuinely unknown field → "Unknown fields" warning still fires

**Live check (needs API key)**: one deprecated and one current evaluator through
file mode. If no key is available, leave the acceptance box unticked and say so.

## Data shape verification

Read before trusting the patch:

- `adversarial_workflow/evaluators/config.py` — `EvaluatorConfig` and every place it is constructed
- `adversarial_workflow/evaluators/discovery.py` — the field allow-list and validation
- A real library evaluator carrying lifecycle fields, to confirm the field names
  and value formats the patch parses match what the library ships
  (`/Users/broadcaster_three/Github/adversarial-evaluator-library`, and
  https://github.com/movito/adversarial-evaluator-library/pull/26)

## Decisions

**Decided — do not reopen**: refuse, never auto-route (issue #78).

**Pending with Fredrik** (implement as the patch has them; note both in the PR body):

1. `retired` is refused as well as `deprecated`.
2. The refusal exits 1 (issue #74 on exit-code overloading is still open).

## Known seams

- **ADV-0074 / PR #82** also edits `adversarial_workflow/cli.py` and
  `CHANGELOG.md`. Whichever merges second rebases. Do not pre-empt #82's changes.
- **Pipe mode** is not on `main`. The pipe-mode guard is ADV-0076, not this task.

## Out of scope

- Releasing. Do NOT bump the version, tag, or publish. Release order is in the
  task spec, section "Release Gate".
- Pipe-mode guard (ADV-0076).
- Evaluator names in this repo's `.claude/` copies (arrive via kit #158).
- `library list` / `library install` lifecycle display (#76, #79).
- Verdict-word recognition, `{content}` substitution, built-in model defaults.
- `uv.lock`.

## PR

- Title: `feat: refuse deprecated evaluators and name the replacement (ADV-0075)`
- Body must include `Closes #77`, `Closes #78`, the two pending decisions, and
  what was and was not verified live.
- Bots: PR #81's history shows CodeRabbit reviewing on this repo
  (`gh pr view 81 --json reviews` → `coderabbitai APPROVED`). BugBot presence: UNVERIFIED.
- No round cap on bot triage; always fix Major/Critical. The operator decides when to stop.

## If blocked

State what you tried, what failed, and what you need. Leave the branch as it is
and report to the operator; the planner session picks it up from there.

---

**Task File**: `.kit/tasks/3-in-progress/ADV-0075-refuse-deprecated-evaluators.md`
**Handoff Date**: 2026-12-04
**Coordinator**: planner-f5
