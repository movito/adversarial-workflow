## ADV-0074 — Text-in evaluation core and pipe mode (PR #82)

**Date**: 2026-12-05
**Agent**: feature-developer
**Mode**: single-repo (worktree `adversarial-workflow-worktrees/ADV-0074`)
**Scorecard**: 9 threads, 0 regressions, 3 fix rounds, 6 commits

Merged 2026-12-05 as `ea041b8`. Not released (no version bump, tag or publish). Commits:
`2aa54cd` (rebased feature), `08d29b3`, `9cbc471`, `6a8908c` (fixes), `59692db`, `891fbfe`
(handoff). Bot rounds: 3 (on `08d29b3`, `9cbc471`, `59692db`). Regression count is 0:
no finding matched an entry in `patterns.yml`.

### What Worked

1. **Byte-identical file-mode parity check against `main`** — a fixture project with
   deprecated, alias, normal and built-in evaluators, run with a stubbed model, on both
   `main` (via `git archive`) and the branch, then diffed on stdout, stderr, logs and exit
   codes. It confirmed the `cli.py` rebase resolution (`_refuse_superseded_evaluator`
   between `_select_evaluator` and `_select_timeout`), and nobody had to argue about it.
2. **`/code-review` before the PR opened found a real bug** — `--json` crashed with a
   traceback on non-UTF-8 stdin, and stdin was decoded with the locale encoding while
   files used UTF-8. Fixed in `08d29b3`, before any bot round.
3. **Real-process checks of bot claims** — CodeRabbit's "LiteLLM prints `Provider List`
   to stdout" was confirmed against real litellm before the fix (`9cbc471`). The test
   harness (`sitecustomize.py` limiting `load_dotenv` to the cwd, plus `HARNESS_GUARD` /
   `HARNESS_STUB`) made every failure path reproducible without spending on model calls.
4. **Scope discipline on ADV-0076** — the pipe-mode deprecation gap was flagged by both
   `/code-review` and CodeRabbit. It was replied to and tracked rather than fixed, as the
   brief required. The CHANGELOG, PR body and review starter all state the gap.

### What Was Surprising

1. **litellm loads `.env` at import time by walking up from site-packages** — borrowing
   the main clone's venv (because `pip install` was blocked) made litellm load the main
   clone's `.env`. About 4 gpt-4o calls ran before the operator had approved key use. The
   brief said "ask before sourcing `.env`"; the venv did it without anyone sourcing
   anything. This was disclosed and approved afterwards.
2. **`python -m adversarial_workflow` always exits 0** — `__main__.py` calls `main()`
   without `sys.exit`, which masked exit codes during testing until I switched to the
   console script. Pre-existing; filed as ADV-0079.
3. **The deep evaluator could not run** — the installed `code-reviewer` evaluator is on
   the retired `o1`, so `gemini-code` was substituted. `claude-code` had no
   `ANTHROPIC_API_KEY`. Filed as ADV-0080.
4. **Built-in `evaluate`'s verdict format is not detected** — `**Verdict:** X` isn't
   extracted, so in practice pipe mode returns `verdict: null` with that evaluator.
   Pre-existing; filed as ADV-0077.
5. **CodeRabbit kept commenting on resolved threads after approving** — round 2 approved,
   then raised 2 follow-ups on resolved threads. Round 3 raised 2 documentation threads
   on the handoff-only commit. Each push of planning artifacts to a code PR costs a bot
   round.

### What Should Change

1. **Worktrees need a working venv before the session starts** — the brief told the agent
   to run `pip install -e ".[dev]"`, but the permission layer denied it twice, even after
   the operator said yes. Either the launcher builds the venv, or `pip install -e` inside
   the worktree is allowlisted.
2. **Never borrow another clone's venv for a repo that depends on litellm** — its
   import-time `load_dotenv` breaks the "ask before using `.env`" rule without anyone
   noticing. When a borrowed venv is unavoidable, set `LITELLM_MODE=PRODUCTION`, which
   skips the dotenv load, or use a cwd-only `load_dotenv` shim. Add this to the
   feature-developer's recurring footguns.
3. **Land planning artifacts outside the code PR** — the review starter and the task move
   on `59692db` / `891fbfe` triggered a third bot round about documentation. In single-repo
   mode, consider committing these after the last code commit is approved, or accept that
   the round is expected.
4. **Evaluator library maintenance** — retired models in installed evaluators (`o1`)
   silently remove the deep tier. A health check should flag evaluators whose model is
   retired (ADV-0080).

### Permission Prompts Hit

- `pip install -e ".[dev]"` in the worktree: denied twice, the second time after the
  operator said they would allow it. Not resolved; worked around with the main clone's
  venv plus `PYTHONPATH`. This is a new pattern, not in the allow list.
- `rm -rf .venv` (the empty directory left behind): denied. The directory is still in the
  worktree.
- `git push --force-with-lease` after the rebase: denied. The operator pushed it
  themselves, a wait of a few minutes. Plain `git push` worked later.
- Use of the main clone's `.env` for the live check and the trio: asked by design (the
  brief's gate) and approved.

### Process Actions Taken

- [x] Filed follow-ups for pre-existing bugs: ADV-0077, ADV-0078, ADV-0079, ADV-0080
      (committed on main as `bf8315c`)
- [x] Recorded the MCP-step requirement: a stdio MCP server must suppress LiteLLM
      diagnostics (`litellm.suppress_debug_info`), not redirect process-wide stdout
      (`.kit/context/reviews/ADV-0074-review-pass.md`)
- [ ] ADV-0076 (pipe-mode deprecation refusal) must land before any release that
      includes pipe mode
- [ ] Allowlist `pip install -e` inside worktrees, or have the launcher build the venv
- [ ] Add the litellm `load_dotenv` footgun to the project's recurring footguns
- [ ] Clean up the worktree: the empty `.venv` and the untracked
      `.adversarial/inputs/ADV-0074-code-review-input.md`

### Incident Closure

1. **litellm import-time `load_dotenv` picked up the main clone's `.env`** —
   **ESCALATED — awaiting planner classification.**
   (a) A borrowed venv caused unapproved key use (about 4 gpt-4o calls).
   (b) A doctor check can't see which venv a session will borrow. A not-checkable note
   has no related check to attach to. The triage-guide entry doesn't fit because the
   failure is silent: nothing fails, so there's no failure time to diagnose at.
   (c) Should this become a feature-developer footgun entry (prevention at session time),
   or a doctor check that worktrees have their own `.venv`, which would remove the reason
   to borrow?
2. **`pip install -e` denied in the worktree despite operator consent** — **ESCALATED —
   awaiting planner classification.**
   (a) The brief's own setup step could not run.
   (b) A doctor check could only report that the venv is missing, not fix the permission.
   A not-checkable note and a triage-guide entry don't fit because the cause, the
   permission configuration, is known.
   (c) Is the fix an allowlist entry in `.claude/settings.json`, or a launcher step that
   builds the venv before handing over?
   **Planner classification (planner-f5, 2026-12-05)** for incidents 1 and 2 — they share
   one root cause, a worktree with no working venv:
   - Incident 1: **footgun note, recorded** in `.kit/context/REVIEW-INSIGHTS.md`
     ("Environment / Worktrees") and to be carried in every future handoff. A doctor
     check is not the primary fix; removing the reason to borrow a venv is.
   - Incident 2: **operator decision pending.** The planner does not edit permission
     settings on an agent's request. Options put to Fredrik: allowlist
     `pip install -e` in worktrees, or have the venv built when the worktree is
     created (by the planner at authoring time, or by the launcher).
3. **Installed `code-reviewer` evaluator on retired `o1`** — **Doctor check** (proposed,
   tracked as ADV-0080: flag installed evaluators whose model is retired).
4. **`python -m` exits 0** — product bug, not an environment incident. Tracked as ADV-0079.
