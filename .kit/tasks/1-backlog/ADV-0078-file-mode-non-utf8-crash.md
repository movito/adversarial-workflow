# ADV-0078: File mode crashes with a traceback on non-UTF-8 input

**Status**: Backlog
**Priority**: medium
**Assigned To**: unassigned
**Estimated Effort**: 1 hour
**Created**: 2026-12-05

## Related Tasks

**Related**: ADV-0074 (pipe mode already reports `file_unreadable` / `input_unreadable` for the same input)
**Found in**: ADV-0074 evaluator review (code-reviewer-fast), reproduced 2026-12-05

## Overview

Evaluating a file that is not valid UTF-8 in file mode raises an unhandled
`UnicodeDecodeError` out of `main()`: the user sees a Python traceback, not an error
message.

## Reproduction (verified on `main` @ c72e51f and on the ADV-0074 branch, identical)

```bash
printf '# Caf\xe9 doc\n\nLatin-1 text\n' > latin1.md
adversarial <evaluator> latin1.md
# → exit 1, stderr ends with:
# UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 5: invalid continuation byte
```

## Requirements

1. Catch `UnicodeDecodeError` (and `OSError`) where file mode reads the input
   (`evaluators/runner.py`, and any earlier read such as the file-size check) and print a
   clear error naming the file and the encoding problem; exit 1.
2. Keep exit codes otherwise unchanged.
3. Test with a Latin-1 file, asserting no traceback and exit 1.

## Acceptance Criteria

- [ ] No traceback for non-UTF-8 input in file mode
- [ ] Error message names the file; exit 1
- [ ] Test added
