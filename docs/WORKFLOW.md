# Blueprint — Engineering Workflow, Quality Loop & Continuity

## 1. Builder / Tester / Reviewer Workflow
Every Work Package (`WP-01`..`WP-05`) follows three distinct passes:
1. **Builder Pass:** Implement only the authorized WP scope, keeping modules small and deterministic.
2. **Tester Pass:** Run `pytest`, `ruff check`, corner-case/mutation tests, and (when applicable) `npm run build && npm run lint` + cold batch reproducibility checks.
3. **Hydrogen Independent Review Pass:** Read-only adversarial review of the WP's actual code, oracle edge cases, test validity (no vacuous tests), and acceptance gates before the next WP is authorized.

## 2. Hardening & Regression Loop
- Every bug or false-PASS/false-FAIL discovered during testing or review is logged in `project-memory/security-findings.md` or `failure-ledger.md`.
- Remediation requires: (a) code fix, (b) a regression test reproducing the exact failure, and (c) independent verification that the regression passes and no existing gate regressed.
- Clean-room cold runs write to a fresh output directory to prove repeatability without stale state.

## 3. Backup-Agent Transition Strategy
If a session hits context limits, tool failures, or switches to a backup agent:
1. **Single Source of Truth:** `project-memory/handoff.md`, `status.md`, `next-task.md`, and `decisions.md` always reflect the exact current WP, last verified command output, and next authorized action.
2. **5-Minute Cold-Start Protocol:** A new agent reads `AGENTS.md`, `docs/ARCHITECTURE.md`, `project-memory/handoff.md`, and `project-memory/status.md`, runs `pytest` + `git status`, and resumes without re-inventing architecture or repeating closed WPs.
3. **Secret Hygiene:** Credentials live exclusively in local `.env` (gitignored); `.env.example` documents required keys.
