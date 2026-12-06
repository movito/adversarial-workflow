## ADV-0076 — Refuse deprecated evaluators in pipe mode (PR #84)

**Date**: 2026-12-06
**Agent**: feature-developer
**Mode**: single-repo
**Scorecard**: 5 threads, 0 regressions, 3 fix rounds, 5 commits

Bot rounds: 4 pushes reviewed. Rounds 1–3 produced 2, 1 and 2 findings. Round 4 was clean, with CodeRabbit APPROVED.
Merged 2026-12-06T08:54Z as 5d178ce. Not released: no version bump, tag or publish.

### What Worked

1. **Test-first with a real-process reproduction** — Before the fix, the gap was reproduced through the
   `adversarial` console script: `-`, `--json`, an alias and `evaluate --evaluator` all reached
   `missing_api_key`, so stdin was read and the evaluator was not refused. Of the 30 tests, 13 failed on
   unmodified code. The 3 `TestRealProcess` subprocess tests cover the OS pipe end to end. A
   `sleep 15 | adversarial old-review - --json` run returned in 2s, which proves stdin was never read.
2. **A file-mode parity diff against `main` after every code change** — A stubbed-model driver
   (scratchpad `parity.sh`, 9 cases) diffed stdout, stderr, exit code and log files against a `main`
   baseline. It was re-run after each of the 5 commits. This is what made it safe to refactor
   `_refuse_superseded_evaluator()` into a wrapper over the shared `_supersession_notice()`.
3. **Pre-PR review caught real ordering bugs** — `/code-review` found the `--allow-deprecated` warning
   leaking into a later `invalid_arguments` JSON message, because both used one `progress` buffer. The
   Tier 2 background `code-reviewer` found the `--check-citations` ordering inversion and the missing
   real-process evidence. All were fixed before the PR opened.
4. **One source for the refusal text** — `_supersession_notice()` returns `(summary, hints)` and both modes
   render it. The JSON `message` and the plain stderr text cannot drift apart.

### What Was Surprising

1. **All 5 bot findings were about one edge: the "Run instead" hint for unusual `replaced_by` values.**
   Round 1 was a static command name (`review`). Round 2 was an alias of an evaluator skipped at
   registration (`review-alt`). Round 3 was a static command that is not an evaluator (`init`,
   `library`), plus wording that claimed a name clash. Each fix narrowed one case and the next round
   found the next one. The root cause: `known_names` was "discovered evaluators", not "commands
   `main()` actually registered". Recording `evaluator_commands` at `add_parser` time (eb32be0) was the
   real fix. Doing that in round 1 would have saved one or two rounds.
2. **The evaluator trio could not run from a worktree** — The worktree has no `.env` (correctly, since
   borrowing another clone's environment is forbidden) and no library-installed evaluators
   (`.adversarial/evaluators/` is gitignored). Gate 5 passed on a recorded skip. The real adversarial
   gate for this task was therefore `/code-review`, the Tier 2 agent and the bots.
3. **`.kit/context/workflows/REVIEW-PIPELINE.md` does not exist in this repo** — The feature-developer
   agent cites it as the authority for Phase 5b effort levels and flags. `/code-review` ran at its
   default effort, and the gap is noted in the review-pass record.
4. **The PR merged soon after preflight** — `git log origin/main..HEAD` was empty when this retro was
   collected. The commit count came from `gh pr view 84`.

### What Should Change

1. **When a hint or suggestion names a CLI command, derive it from the parser's registered commands**,
   not from discovery data. Add a `patterns.yml` entry along the lines of "suggest only commands the
   parser actually registered". The same class remains in file mode as a deferred item.
2. **Give worktrees a supported evaluator path** — Either a documented, operator-run way to run the trio
   for a worktree task from the primary clone (the input file is already generated in the worktree), or
   a planner step that runs it. Today the gate degrades to a recorded skip for every worktree task.
3. **Ship or stop citing `REVIEW-PIPELINE.md`** — Either sync the file from the kit into
   `.kit/context/workflows/`, or adjust this project's agent override so Phase 5b does not cite a
   missing authority.
4. **File follow-ups for the three deferred items** — These are listed in
   `.kit/context/ADV-0076-REVIEW-STARTER.md`: the hint drops `--source`/`--timeout`; the
   discovery-failure fallback reports an installed replacement as "not installed"; file mode suggests a
   static-command replacement.

### Permission Prompts Hit

- **A multi-step combined Bash command for the real-process repro was denied.** It was a chained shell
  command that built a temporary project and piped stdin into `adversarial`. Moving the steps into a
  script under the session scratchpad (`repro.sh`) and running that worked straight away, so the block
  lasted about one turn and needed no user approval. This is not an allow-list gap. The fix is the
  existing Shell Rules (no `&&` chains); scripts in the scratchpad are the working pattern.

### Process Actions Taken

- [ ] Add a `patterns.yml` entry: CLI suggestions must come from registered parser commands (ADV-0076 rounds 1–3)
- [ ] Decide how worktree tasks get the evaluator trio (operator run from the primary clone, or a planner step)
- [ ] Sync `REVIEW-PIPELINE.md` into `.kit/context/workflows/`, or drop the citation from the local agent override
- [ ] File follow-up tasks for the 3 deferred items in the ADV-0076 review starter
- [ ] Run the trio retroactively against `.adversarial/inputs/ADV-0076-code-review-input.md` if wanted (the file is uncommitted in the ADV-0076 worktree)

### Incident Closure

This repo has no `scripts/core/doctor.d/`, so the "doctor check" and "not-checkable note" closures have
nowhere to land.

1. **No `.env` or installed evaluators in the worktree, so the trio could not run** — **Triage-guide
   entry**: recorded in `.kit/context/reviews/ADV-0076-evaluator-review.md`, which gives the symptom, the
   cause and the remedy (run from a clone that has `.env` and the evaluators, against the generated
   input). The broader process question is Action 2.
2. **`REVIEW-PIPELINE.md` cited but missing** — **ESCALATED — awaiting planner classification.**
   - (a) What happened: the feature-developer agent's Phase 5b names
     `.kit/context/workflows/REVIEW-PIPELINE.md` as the authority, but the file is absent in this repo.
     `/code-review` ran at its default effort.
   - (b) Why the other closures do not fit: there is no `doctor.d` here, so neither a doctor check nor a
     not-checkable note can be added. A triage-guide entry would document a gap that should simply be
     closed by syncing the file.
   - (c) The planner's question: is this repo meant to carry `REVIEW-PIPELINE.md` (kit sync) and a
     `doctor.d` (so this becomes a doctor check)? Or is the citation stale for this project?
   **Planner classification (planner-f5, 2026-12-06): not stale — this repo's kit sync is behind.**
   - Evidence: `grep -rn -l "REVIEW-PIPELINE\|doctor.d" .claude/agents .claude/skills .claude/commands
     .kit/context/workflows scripts/core` in this repo → no matches, so the citation comes from the
     plugin-distributed agent body, not from a local override. The kit clone has both:
     `agentive-starter-kit/.kit/context/workflows/REVIEW-PIPELINE.md` and `scripts/core/doctor.d/`
     (12 checks, including `55-worktree-provisioning.sh`). This repo's last recorded kit sync is
     2026-03-15 (ADV-0039).
   - Closure: **a kit-sync task**, not a hand copy — kit-derived files arrive through a sync so they
     do not drift. Proposed to Fredrik; not filed until he confirms. Once `doctor.d` exists here, the
     worktree `.env`/evaluator gap (incident 1) can become a doctor check as well.
   - The trio-from-a-worktree question (Action 2) is an operator decision, also put to Fredrik.
3. **Self-inflicted: the review-input file was deleted and then regenerated** — This was an agent
   mistake, not an environment incident. It was fixed in-session with `agentive review-input ADV-0076`,
   and no closure is needed.
