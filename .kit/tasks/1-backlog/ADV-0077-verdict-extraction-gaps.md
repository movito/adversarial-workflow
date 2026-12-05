# ADV-0077: Verdict extraction misses common formats and verdict words

**Status**: Backlog
**Priority**: high
**Assigned To**: unassigned
**Estimated Effort**: 2-3 hours (plus one exit-code decision)
**Created**: 2026-12-05

## Related Tasks

**Related**: ADV-0072 (bold-markdown verdict fix), ADV-0074 (pipe mode reports `outcome`), #74 (file-mode exit codes)
**Found in**: ADV-0074 live check and review, 2026-12-05

## Overview

`extract_verdict()` (`adversarial_workflow/utils/validation.py`) returns no verdict for
formats and words that real evaluators emit. File mode then prints "Evaluation complete
(verdict: None)" and exits 0; pipe mode returns `verdict: null`, `outcome: unknown`.

The built-in `evaluate` evaluator itself writes `**Verdict:** NEEDS_REVISION`, so in the
ADV-0074 live check (gpt-4o) every pipe-mode result came back `unknown`.

## Evidence (verified on `main` @ c72e51f, via `validate_evaluation_output`)

| Line in report | Detected |
|---|---|
| `**Verdict:** NEEDS_REVISION` (colon inside the bold) | None |
| `**Verdict:** APPROVED` | None |
| `**APPROVED**: No critical/high issues` (no leading `- `; gemini-code emits this) | None |
| `**Verdict**: REJECT` (word not in the vocabulary) | None |
| `Verdict: CHANGES_REQUESTED` | None |
| `**Verdict**: NEEDS_REVISION` | NEEDS_REVISION |
| `- **APPROVED**: fine` | APPROVED |
| `**FAIL**` | FAIL |

The ADV-0074 PR body counts 15 of 37 library evaluators offering words this package does
not recognise (`REJECT`, `CHANGES_REQUESTED`, `UNRELIABLE`, `SOUND`).

## Requirements

1. Recognise `**Verdict:** X` and line-anchored `**WORD**: text` without a list marker,
   keeping ADV-0072's line anchoring (no mid-sentence false positives).
2. Add the library's verdict words to the pass / revise / reject sets, each placed
   deliberately (e.g. is `SOUND` a pass? `UNRELIABLE` a reject?).
3. Parametrised tests for every row above.

## Decision needed before implementing (GATE)

Detecting more verdicts **changes file-mode exit codes**: a run that today exits 0 with
"verdict: None" will exit 1 when it now parses as `NEEDS_REVISION` or `REJECT`. Decide
whether this ships alone or together with #74 (file-mode exit codes). Pipe mode is
unaffected (exit 0 whenever a result is printed — ADV-0074 decision 1).

## Acceptance Criteria

- [ ] Exit-code decision recorded
- [ ] All rows in the evidence table detected correctly
- [ ] ADV-0072's false-positive tests still pass
- [ ] CHANGELOG notes the exit-code impact
