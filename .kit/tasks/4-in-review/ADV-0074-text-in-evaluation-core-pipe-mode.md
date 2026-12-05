# ADV-0074: Text-in evaluation core and pipe mode (`-`, `--json`, `--source`)

**Status**: In Review
**Priority**: high
**Assigned To**: unassigned (implemented by Claude cloud session, 2026-12-04)
**Estimated Effort**: implementation done; 1-3 hours for decisions, bot rounds, live check
**Created**: 2026-12-04

## Related Tasks

**Depends On**: ADV-0073 (PR #81 must merge first; the pin commit then drops out of this diff)
**Blocks**: ADV-0076 (pipe-mode deprecation guard)
**Conflicts With**: ADV-0075 in `adversarial_workflow/cli.py` and `CHANGELOG.md` — the second to merge needs a rebase

## Overview

Gives evaluation a text-in, verdict-out core and exposes it on the CLI as pipe
mode, so callers outside an initialised project folder (issue trackers, CI, a
planned MCP server) can request an evaluation.

**Context**: Filed retroactively; the branch name carries no task ID.

- PR (draft): https://github.com/movito/adversarial-workflow/pull/82
- Branch: `feature/text-in-evaluation-core` @ 3a0af95
- The PR body is the authority for design, error codes and test evidence — read
  it there, do not rely on a paraphrase here.

## State at filing (verified 2026-12-04)

Query: `gh pr view 82 --json body,statusCheckRollup,commits`

- Draft, MERGEABLE, 30 checks SUCCESS
- Commits: `abcd4a1` (ruff pin, from #81) + `3a0af95` (the feature)
- CodeRabbit has not reviewed (handoff: it skips drafts)

## Decisions from Fredrik (GATE — cleared 2026-12-05)

Listed in the PR body under "Three interface choices to confirm". All three
confirmed as written by Fredrik on 2026-12-05 (planner session):

- [x] 1. Pipe-mode exit code: 0 = a result is on stdout whatever the verdict; 1 = no result
- [x] 2. Inputs over 700 lines refused with exit 1 unless `ADVERSARIAL_UNATTENDED=1`
- [x] 3. `--json` failures print one `{"error": {"code", "message"}}` object

## Verification status

At filing (2026-12-04), no model had been called through the new path: the
authoring session had no API keys. Resolved 2026-12-05: live checks with gpt-4o
through pipe mode (plain and `--json --source`) and file mode passed. See the PR
body and `.kit/context/ADV-0074-REVIEW-STARTER.md`.

## Acceptance Criteria

- [x] `evaluate_content(config, content)` returns `EvaluationResult`; no file I/O; raises on failure
- [x] File mode unchanged: output, log format, exit codes (PR body: existing runner tests pass without edits)
- [x] CI green on the draft
- [x] Three interface decisions confirmed by Fredrik (2026-12-05)
- [x] PR #81 merged (2026-12-04)
- [x] Branch rebased onto `main` (now contains #81 and #83 / ADV-0075); pin commit leaves the diff; `cli.py` and `CHANGELOG.md` conflicts with ADV-0075 resolved
- [x] PR marked ready; bot review threads triaged and resolved
- [x] Live check with an API key: one evaluator through pipe mode (`-` and `--json`)
- [x] Live check: one evaluator through file mode (regression)
- [ ] Human review approved

## Out of Scope

- Deprecation guard in pipe mode (ADV-0076)
- "Rejections that exit 0" and "`{content}` never substituted" — found, not
  fixed; see PR body. Candidates for separate tasks.

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Implementation | — | [x] |
| Decisions + mark ready | 0.5 hours | [x] |
| Bot rounds | 1-2 hours | [x] |
| Live verification | 0.5 hours | [x] |

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
