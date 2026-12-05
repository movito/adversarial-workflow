# ADV-0080: Refresh library evaluators still pointing at retired `o1`

**Status**: Backlog
**Priority**: medium
**Assigned To**: unassigned
**Estimated Effort**: 0.5-1 hours
**Created**: 2026-12-05

## Related Tasks

**Related**: ADV-0075 (refuses evaluators marked deprecated)
**Found in**: ADV-0074 evaluator gate, 2026-12-05

## Overview

The deep code-review gate (`adversarial code-reviewer`) cannot run in this repo. The
installed evaluator `.adversarial/evaluators/openai-code-reviewer.yml` (name
`code-reviewer`) uses `model: o1`, and OpenAI now rejects it:

```
litellm.NotFoundError: OpenAIException - The model `o1` has been deprecated
```

The installed files are not marked `status: deprecated`, so ADV-0075's refusal does not
catch them — the call goes out and fails. ADV-0074 substituted `gemini-code` for the deep tier.

Installed evaluators on `o1` / `o1-mini` (main clone, 2026-12-05): `architecture-planner`,
`architecture-reviewer`, `openai-arch-review`, `openai-code-reviewer`,
`openai-o1-code-review`, `openai-o1-mini-code`.

Also: no `ANTHROPIC_API_KEY` in `.env`, so the `claude-code` security tier cannot run.

## Requirements

1. Check adversarial-evaluator-library for current versions (or `replaced_by`) of these
   evaluators; update the installed copies (`adversarial library ...`).
2. If the library itself still ships `o1`, file it upstream.
3. Confirm `adversarial code-reviewer` runs end to end.
4. Decide whether the Anthropic key should be added (operator decision; `.env`/1Password
   setup is parked — do not change it without approval).

## Acceptance Criteria

- [ ] `adversarial code-reviewer` completes on a sample input
- [ ] No installed evaluator points at a retired model
- [ ] Anthropic-key decision recorded
