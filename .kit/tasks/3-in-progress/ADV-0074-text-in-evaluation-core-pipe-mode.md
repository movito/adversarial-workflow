# ADV-0074: Text-in evaluation core and pipe mode (`-`, `--json`, `--source`)

**Status**: In Progress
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

## Decisions required from Fredrik (GATE — before marking ready)

Listed in the PR body under "Three interface choices to confirm":

- [ ] 1. Pipe-mode exit code: 0 = a result is on stdout whatever the verdict; 1 = no result
- [ ] 2. Inputs over 700 lines refused with exit 1 unless `ADVERSARIAL_UNATTENDED=1`
- [ ] 3. `--json` failures print one `{"error": {"code", "message"}}` object

## Not Verified

No model was called through the new path (PR body, "Not checked"). The
authoring session had no API keys.

## Acceptance Criteria

- [x] `evaluate_content(config, content)` returns `EvaluationResult`; no file I/O; raises on failure
- [x] File mode unchanged: output, log format, exit codes (PR body: existing runner tests pass without edits)
- [x] CI green on the draft
- [ ] Three interface decisions confirmed by Fredrik
- [ ] PR #81 merged; this branch rebased/updated so the pin commit leaves the diff
- [ ] PR marked ready; bot review threads triaged and resolved
- [ ] Live check with an API key: one evaluator through pipe mode (`-` and `--json`)
- [ ] Live check: one evaluator through file mode (regression)
- [ ] Human review approved

## Out of Scope

- Deprecation guard in pipe mode (ADV-0076)
- "Rejections that exit 0" and "`{content}` never substituted" — found, not
  fixed; see PR body. Candidates for separate tasks.

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Implementation | — | [x] |
| Decisions + mark ready | 0.5 hours | [ ] |
| Bot rounds | 1-2 hours | [ ] |
| Live verification | 0.5 hours | [ ] |

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
