# ADV-0079: `python -m adversarial_workflow` always exits 0

**Status**: Backlog
**Priority**: medium
**Assigned To**: unassigned
**Estimated Effort**: 0.5 hours
**Created**: 2026-12-05

## Related Tasks

**Found in**: ADV-0074 real-process testing, 2026-12-05

## Overview

`adversarial_workflow/__main__.py` calls `main()` without passing its return value to
`sys.exit`, so `python -m adversarial_workflow ...` exits 0 even when the command fails.
The `adversarial` console script is unaffected (its entry point wraps `sys.exit(main())`).

Anyone scripting through `python -m` — CI, or pipe-mode callers relying on ADV-0074's
"1 = no result" exit code — gets a false success.

## Evidence

```python
# adversarial_workflow/__main__.py (main @ c72e51f)
from .cli import main

if __name__ == "__main__":
    main()
```

Observed: `python -m adversarial_workflow evaluate doc.md --source X` printed the
`--source` error and exited 0; the console script exits 1 for the same command.

## Requirements

1. `sys.exit(main())` in `__main__.py`.
2. A subprocess test: a failing command via `python -m adversarial_workflow` exits non-zero.
   Scrub provider keys and avoid `.env` pickup (see REVIEW-INSIGHTS, ADV-0075 entry).

## Acceptance Criteria

- [ ] `python -m` exit code matches the console script's
- [ ] Test added
