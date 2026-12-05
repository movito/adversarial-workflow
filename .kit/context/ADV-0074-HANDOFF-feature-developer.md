# ADV-0074: Text-in evaluation core and pipe mode - Implementation Handoff

**You are the feature-developer. Implement this task directly. Do not delegate or spawn other agents.**

**Date**: 2026-12-05
**From**: planner-f5
**To**: feature-developer-v5
**Task**: `.kit/tasks/3-in-progress/ADV-0074-text-in-evaluation-core-pipe-mode.md`
**Status**: Ready — interface decisions cleared 2026-12-05
**Evaluation**: N/A — the implementation already exists on the branch; bot and human review are the gates
**Review Flags**: none declared in the spec (code review only)

---

## Session topology (REQUIRED)

- **Target codebase**: `.` (single-repo mode: planning and code together)
- **Worktree**: `/Users/broadcaster_three/Github/adversarial-workflow-worktrees/ADV-0074`
- **Branch**: `feature/text-in-evaluation-core` — an EXISTING remote branch, the head of
  PR #82. It carries no task ID because the work predates one. Do not rename it and
  do not open a second PR.
- **Verify, never create**: run `pwd` and `git branch --show-current` first. If either
  is wrong, STOP and tell the operator. Never `git checkout -b` or `git switch -c`.
- The task is already in `3-in-progress/`. Do not run `project start`.

## Your mission

The feature is written and was green on CI before `main` moved. Your job is to land it:

1. Rebase the branch onto `origin/main` and resolve the two conflicts.
2. Re-verify locally; push; get CI green again.
3. Mark PR #82 ready, run the bot loop, hand off for human review.

You are not redesigning anything. The PR body is the authority for the design,
the error codes and the original test evidence:
`gh pr view 82 --json body --jq .body`

## What the planner verified, and how

| Claim | Status | Source |
|---|---|---|
| Branch is 1 commit ahead of `main` (`3a0af95`); the ruff-pin commit already dropped out | VERIFIED | `git log --oneline origin/main..origin/feature/text-in-evaluation-core` |
| Rebase/merge with `main` @ 6ef5655 conflicts in exactly `CHANGELOG.md` and `adversarial_workflow/cli.py` | VERIFIED (simulated) | `git merge-tree --write-tree --name-only origin/main origin/feature/text-in-evaluation-core` |
| `README.md` auto-merges | VERIFIED (simulated) | same command |
| `_run_evaluator_pipe_mode(args)` is on the branch at `cli.py:2532` | VERIFIED | `git grep` on `origin/feature/text-in-evaluation-core` |
| `_refuse_superseded_evaluator(config, file_arg, allow, known_names)` is on `main` at `cli.py:2345` | VERIFIED | `git grep` on `origin/main` |
| 30 checks green on `3a0af95` | VERIFIED on 2026-12-04, before `main` moved | `gh pr view 82 --json statusCheckRollup` |
| 706 tests pass; 100% / 99% coverage figures | UNVERIFIED | PR body |
| Any model was called through pipe mode | NOT DONE | PR body, "Not checked" |
| File mode output, log format and exit codes unchanged | UNVERIFIED after rebase | PR body claims it pre-rebase |

Line numbers are from the refs named; they will shift after the rebase.

## The rebase

```bash
git fetch origin
git rebase origin/main
```

- `CHANGELOG.md`: keep BOTH entries (ADV-0075's and this task's).
- `adversarial_workflow/cli.py`: `main` gained the ADV-0075 refusal
  (`_refuse_superseded_evaluator`, `--allow-deprecated`, `list-evaluators`
  markers, `--help` flag) in the same dispatch area this branch edits for pipe
  mode. Keep both behaviours. File-mode dispatch must still call the refusal
  exactly as it does on `main`.
- After resolving: `tests/test_evaluator_lifecycle.py` (ADV-0075's tests) and
  this branch's new tests must BOTH pass. A resolution that passes one suite
  and not the other is wrong.
- Push with `git push --force-with-lease` (the rebase rewrites the one commit).
  Never plain `--force`.
- If the conflict is larger than a mechanical keep-both, stop and report.

## Decisions (all cleared — do not reopen)

Confirmed as written by Fredrik on 2026-12-05; see the task spec:

1. Pipe-mode exit code: 0 = a result is on stdout whatever the verdict; 1 = no result.
2. Inputs over 700 lines are refused with exit 1 unless `ADVERSARIAL_UNATTENDED=1`.
3. `--json` failures print one `{"error": {"code", "message"}}` object.

Update the PR body: the section "Three interface choices to confirm" becomes
confirmed decisions, and the "sits on top of #81" note is obsolete (#81 merged).

## Known gap you must NOT close here: ADV-0076

After the rebase, pipe mode will run a deprecated evaluator without the refusal,
because `_run_evaluator_pipe_mode` does not call `_refuse_superseded_evaluator`.
That guard is ADV-0076 (`.kit/tasks/1-backlog/ADV-0076-pipe-mode-deprecation-guard.md`),
a separate task with its own tests and a new JSON error code. Leave it out, and
state the gap plainly in the PR body so the reviewer sees it. Nothing is released
until ADV-0076 lands.

If a bot flags the gap, reply that it is tracked as ADV-0076 rather than fixing it here.

## Environment notes

- A fresh worktree has no `.venv` and no `.env`. Create a venv and run
  `pip install -e ".[dev]"`. `ruff==0.14.7` is now pinned on `main`.
- `.env` (API keys) lives only in the main clone at
  `/Users/broadcaster_three/Github/adversarial-workflow/.env`. Ask the operator
  before copying or sourcing it. Do not change `.env` or 1Password setup — parked.
- Subprocess tests can pick up keys through `load_dotenv()` even with a scrubbed
  environment — see `.kit/context/REVIEW-INSIGHTS.md`, "ADV-0075: Scrubbing the
  environment...". This branch adds a no-key smoke path; check its tests against
  that insight.
- This repo's code-review evaluator is `code-reviewer` (o3). It needs API keys.
  If keys are unavailable, say so in the PR rather than skipping silently.

## Test approach

```bash
pytest tests/ -v
./scripts/core/ci-check.sh
python3 scripts/core/pattern_lint.py adversarial_workflow/cli.py adversarial_workflow/evaluators/*.py adversarial_workflow/utils/validation.py
```

**Exercise the failing inputs in a real process, not only pytest:**

- no API key: `echo "# Spec" | adversarial evaluate - --json` → exit 1, one
  `missing_api_key` error object, nothing else on stdout
- empty stdin → `input_empty`
- more than 700 lines without `ADVERSARIAL_UNATTENDED=1` → exit 1, `input_too_large`
- the same input with `ADVERSARIAL_UNATTENDED=1` → proceeds
- `--json` without `-`, and other bad argument combinations → `invalid_arguments` / `unsupported_option` as the PR body defines them
- file mode on a normal file → output, log file and exit code as on `main`
- file mode on a deprecated evaluator → still refused (ADV-0075 regression check)

**Live check (needs API key)**: one evaluator through pipe mode (plain and
`--json`, with `--source`), and one through file mode. If no key is available,
leave those acceptance boxes unticked and say so.

## Data shape verification

Read before trusting the rebase:

- `adversarial_workflow/evaluators/evaluation.py` — `evaluate_content`, `EvaluationResult`
- `adversarial_workflow/evaluators/runner.py` — the file adapter calling the core
- `adversarial_workflow/utils/validation.py` — `extract_verdict` and the log-file validator wrapping it
- `adversarial_workflow/evaluators/config.py` on `main` — `EvaluatorConfig` gained
  lifecycle fields in ADV-0075; confirm anything on this branch that constructs
  or copies a config still works with them

## Out of scope

- Pipe-mode deprecation guard (ADV-0076).
- Releasing: no version bump, tag or publish.
- "Rejections that exit 0" and "`{content}` never substituted" — found, not
  fixed; see the PR body. Do not fix them here.
- File-mode exit codes (#74).
- An MCP server over the core (planned later step).
- `uv.lock`.

## PR and bots

- Existing PR: https://github.com/movito/adversarial-workflow/pull/82 (draft).
  Mark ready with `gh pr ready 82` only after the rebase is pushed and CI is green.
- Add `ADV-0074` to the PR title or body so the task is traceable.
- Bots on this repo: both ran on PR #83 —
  `gh pr checks 83 --json name,state` → `Cursor Bugbot SUCCESS`, `CodeRabbit` present;
  `gh api repos/movito/adversarial-workflow/pulls/83/reviews` → `coderabbitai[bot]`.
  CodeRabbit has not reviewed #82 while it is a draft.
- No round cap on bot triage; always fix Major/Critical. The operator decides when to stop.
- When CI and bots are clean: `./scripts/core/project move ADV-0074 in-review` and
  write the review starter.

## If blocked

State what you tried, what failed, and what you need. Leave the branch as it is
(run `git rebase --abort` if mid-rebase) and report to the operator.

---

**Task File**: `.kit/tasks/3-in-progress/ADV-0074-text-in-evaluation-core-pipe-mode.md`
**Handoff Date**: 2026-12-05
**Coordinator**: planner-f5
