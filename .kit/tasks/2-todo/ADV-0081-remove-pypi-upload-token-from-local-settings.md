# ADV-0081: Remove the PyPI upload token from local Claude settings

**Status**: Todo
**Priority**: high
**Assigned To**: Fredrik (steps 1-2 are operator-only), then unassigned
**Estimated Effort**: 0.5 hours
**Created**: 2026-12-06

## Related Tasks

**Depends On**: none
**Blocks**: none. Do this before the next PyPI release, which needs a working token.

## Overview

`.claude/settings.local.json` in the main clone holds a PyPI upload token in
plaintext. It was saved as a permission "allow" entry when a
`TWINE_USERNAME=__token__ TWINE_PASSWORD=... twine upload dist/*` command was
approved, so the whole command line, credential included, was written to the file.

The token must be revoked and the entry removed. **Do not copy the token into
this file, a commit message, a PR, or a chat message. This repository is public.**

## Evidence (2026-12-06, planner session; the token itself deliberately not reproduced)

- Location: `.claude/settings.local.json`, line 147 at the time of filing, inside `permissions.allow`.
  Query: `grep -n -o -E "(pypi-|TWINE_PASSWORD=)" .claude/settings.local.json` → two matches, both on line 147.
- No other credential-like pattern in that file or in `~/.claude/settings.json`
  (same query extended with `sk-`, `ghp_`, `gho_`, `AIza`, `*_API_KEY=`, `*_TOKEN=`, `*_SECRET=`): no further matches.
- Not in git history: `git log --all --oneline -G "pypi-AgEI[A-Za-z0-9_-]{20,}"` → no output.
  Not in tracked files at HEAD: `git grep -I -l -E "pypi-AgEI[A-Za-z0-9_-]{20,}" HEAD` → no output.
- The file is untracked, but ignored only by the user's **global** gitignore:
  `git check-ignore -v .claude/settings.local.json` → `/Users/broadcaster_three/.config/git/ignore:1`.
  The repo's own `.gitignore` does not protect it for other clones or contributors.
- Whether the token is still valid on PyPI: UNVERIFIED. Treat it as live.
- Whether the token reached anywhere else (session transcripts, backups, synced folders): UNVERIFIED.

## Requirements

1. **Revoke the token on PyPI** (operator only): pypi.org → Account settings → API tokens.
   Identify it by its name/scope there, not by pasting the value anywhere.
2. **Create a replacement** only when the next release needs it, scoped to the
   `adversarial-workflow` project, and store it outside the repo and outside any
   Claude settings file (for example the system keychain or `~/.pypirc` with
   restricted permissions). 1Password / `.env` changes are parked; this task does
   not reopen that decision.
3. **Delete the allow entry** containing the token from `.claude/settings.local.json`.
   Keep the file valid JSON.
4. **Prevent recurrence**: the release procedure must not put the credential on the
   command line. Use `twine upload` with the token supplied from the environment or
   `~/.pypirc`, so an approved command can be saved as a permission rule safely.
   Update the `pypi-publisher` instructions or release docs if they show the inline form.
5. **Add `.claude/settings.local.json` to the repo's `.gitignore`**, so the file is
   protected in every clone and not only on this machine.

## Acceptance Criteria

- [ ] Token revoked on PyPI (Fredrik confirms)
- [ ] The entry is gone: `grep -c -E "pypi-|TWINE_PASSWORD=" .claude/settings.local.json` → `0`
- [ ] `.claude/settings.local.json` still parses as JSON
- [ ] No other secrets in Claude settings files (re-run the pattern query above)
- [ ] `.gitignore` in the repo lists `.claude/settings.local.json`; `git check-ignore -v` now cites the repo file
- [ ] Release docs / `pypi-publisher` instructions do not show a credential on the command line
- [ ] The token value appears nowhere in the commit, PR, or task files for this work

## Out of Scope

- Rewriting git history (nothing to rewrite: the token was never committed).
- 1Password / `.env` restructuring (parked).
- The `pip install` deny rule in `.claude/settings.json` (separate open decision).

## Notes

- Steps 3-5 can be done by an agent, but step 3 edits a permissions file: do it
  only on Fredrik's instruction in that session.
- Order matters: revoke first. Deleting the entry does not make a leaked token safe.

---

**Template Version**: 2.0.0
**Project**: adversarial-workflow
