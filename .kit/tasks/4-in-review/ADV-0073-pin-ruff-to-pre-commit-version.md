# ADV-0073: Pin ruff to the pre-commit version

**Status**: In Review
**Priority**: high
**Assigned To**: unassigned (implemented by Claude cloud session, 2026-12-04)
**Estimated Effort**: 0.5 hours (done)
**Created**: 2026-12-04

## Related Tasks

**Depends On**: none
**Blocks**: ADV-0074 (PR #82 is stacked on this branch)

## Overview

CI installed an unpinned ruff while pre-commit used 0.14.7, so the format step
failed before pytest ran. `pyproject.toml` now pins `ruff==0.14.7`.

**Context**: Filed retroactively. The work was done before a task ID existed,
so the branch carries none.

- PR: https://github.com/movito/adversarial-workflow/pull/81
- Branch: `chore/pin-ruff` @ abcd4a1
- Source handoff: Claude cloud session 2026-12-04
  (https://claude.ai/code/session_01KqGkNTayUnmo44jUdaTXRs)

## State at filing (verified 2026-12-04)

Query: `gh pr view 81 --json statusCheckRollup,mergeStateStatus,reviews`

- Checks: 17 SUCCESS
- Merge state: CLEAN
- Reviews: `coderabbitai APPROVED`

## Out of Scope

- `uv.lock` is stale (handoff reports project version 0.9.9 in it; UNVERIFIED
  by planner) and is untouched by this PR.

## Acceptance Criteria

- [x] `pyproject.toml` pins `ruff==0.14.7`
- [x] CI green on the PR
- [x] Bot review approved
- [ ] Human review: Fredrik merges PR #81
- [ ] After merge: `./scripts/core/project complete ADV-0073`

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Implementation | 0.5 hours | [x] |
| Human review and merge | — | [ ] |

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
