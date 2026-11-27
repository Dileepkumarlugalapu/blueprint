# Acceptance Tracker

Last updated: 2026-11-27

| ID | Work Package | Criterion & Exit Gate | Rubric Axis | Status | Evidence |
|---|---|---|---|---|---|
| AC-01 | Step 1 | Clean workspace, locked `uv.lock`, Git baseline commit, `make validate` passes | Implementation (25%) | PASS | `make validate` (`ruff` + `1 passed`) |
| AC-02 | WP-01 | Continuous swept-capsule oracle (`swept_collision_area <= 1e-4`), corner cases (exact-width, 2cm-pinch, door-swing, touching obstacles, rounding/OOB/same-pt), 50-seed cold batch (`0` oracle errors) | Validity (25%) | PASS | `tests/test_oracle.py` + `tests/test_generator_and_renderer.py` (`21 passed`); WP01-R01..R03 closed |
| AC-03 | WP-01 | 4+ archetypes, paired valid/invalid mutations, layout permutations, `grid-only` mode (no bottleneck callouts), `0` misleading label overlaps | Variation (20%) | PASS | `50` seeds (`100` blueprints), `mirror_x`/`rotate_180`, `GRID_ONLY`, and `LayoutAudit` obstacle-overlap tests |
| AC-04 | WP-02 | FastAPI endpoints + `VLMProvider` (30s timeout, bounded retry, disk cache, offline replay, redacted logs) + OCR/reachability/repeatability + failure taxonomy | Implementation & Validity (50%) | PASS | `tests/test_evaluator.py` + `tests/test_api.py`; `replay_index.json` reproduces 10-seed `1.0/0.75/0.50`; WP02-R01..R02 closed |
| AC-05 | WP-03 | Demo-first Workbench UI (30s AI-vs-Oracle reveal, overlay toggle, Inject/Repair mutation, Benchmark Mode) + `npm run build && npm run lint` | Originality & Impact (30%) | PASS | `frontend/` (`tsc --noEmit` + `vite build` 0 errors, `0` npm vulnerabilities); WP03-R01..R02 closed |
| AC-06 | WP-04 | Adversarial review, regression tests for all findings, fresh-dir cold run, secret scan | Hardening (25%) | PASS | `tests/test_wp04_hardening.py` (`33` total passed), secret scan clean, `WP04-R01` closed |
| AC-07 | WP-05 | 2x consecutive clean demo rehearsals (live + offline fallback) + submission checklist | Impact (15%) | PASS | Browser subagent completed 2x consecutive clean rehearsals (`0` console/UI errors, `100%`/`75%`/`50%`/`0` KPIs) + `docs/DEMO_SCRIPT.md`; WP05-R01..R02 closed |
