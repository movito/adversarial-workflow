# ADV-0076: Apply the deprecated-evaluator refusal in pipe mode

**Status**: Backlog
**Priority**: high
**Assigned To**: unassigned
**Estimated Effort**: 1-2 hours
**Created**: 2026-12-04

## Related Tasks

**Depends On**: ADV-0074 (pipe mode) AND ADV-0075 (refusal) — both merged to `main`
**Blocks**: the adversarial-workflow release that contains ADV-0075

## Overview

ADV-0074 adds a pipe-mode dispatch path; ADV-0075 adds the refusal at the
file-mode dispatch point. Neither branch contains the other, so once both are
merged, pipe mode would run a deprecated evaluator silently. This task closes
that gap. Nothing is written yet.

**Context**: 2026-12-04 handoff, ordering constraint 3. Function names below
come from the handoff and the ADV-0075 patch commit message — confirm them in
the merged code before starting.

## Requirements

### Functional Requirements

1. `_run_evaluator_pipe_mode` calls the same refusal as file mode
   (`_refuse_superseded_evaluator()`), before any model call.
2. With `--json`, the refusal prints one `{"error": {"code", "message"}}`
   object with a dedicated code (proposed: `deprecated_evaluator`) and the
   message names `replaced_by`. Exit code follows the ADV-0074 pipe-mode
   decision (1 = no result).
3. `--allow-deprecated` works in pipe mode; the warning goes to stderr so
   stdout stays a single JSON result.

## TDD Workflow (Mandatory)

- [ ] Failing tests first: deprecated evaluator via `-` (plain and `--json`), `retired` evaluator, `--allow-deprecated` override, current evaluator unaffected
- [ ] Coverage: 80%+ for new code

## Acceptance Criteria

- [ ] All three functional requirements implemented
- [ ] New error code documented wherever ADV-0074 lists its codes
- [ ] No change to file-mode behaviour
- [ ] All tests passing, CI green, bot threads resolved
- [ ] Human review approved

## Time Estimate

| Phase | Time | Status |
|-------|------|--------|
| Write failing tests | 0.5 hours | [ ] |
| Implement | 0.5 hours | [ ] |
| PR + bot rounds | 0.5-1 hours | [ ] |

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
