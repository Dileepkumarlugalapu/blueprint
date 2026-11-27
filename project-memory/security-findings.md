# Security & Quality Findings Ledger

Last updated: 2026-11-27

| ID | WP | Severity | Finding | Status | Remediation & Regression |
|---|---|---|---|---|---|
| WP01-R01 | WP-01 | HIGH | `start`/`exit_pt` 0.10m grid rounding allowed a 2cm obstacle overlap (`start=3.56` -> `3.60`) to return a false `PASS`, and OOB coordinates were silently clamped | CLOSED | Added explicit interior bounds + continuous `Point.buffer(cart_r)` check on `start`/`exit_pt` and anchored A* endpoints; regression in `tests/test_oracle.py`; Probe 3 confirmed `False` |
| WP01-R02 | WP-01 | MEDIUM | `start == exit_pt` returned false `FAIL` (`Path has fewer than two points`) | CLOSED | Handled `start == exit_pt` via continuous `Point` clearance check; regression in `tests/test_oracle.py`; Probe 2 confirmed `True` |
| WP01-R03 | WP-01 | MEDIUM | `LayoutAudit` ignored callout overlaps against obstacles, `START`, and `EXIT` | CLOSED | Added obstacle and endpoint bounding-box overlap checks to `LayoutAudit`; regression in `tests/test_generator_and_renderer.py`; Probe 4 confirmed `passed=False` |
| WP02-R01 | WP-02 | MEDIUM | `ReplayVLMProvider` keyed by `seed:kind:mode` could serve stale base replay results for permuted or mutated `case_id`s | CLOSED | Keyed replay bundle by `case_id:mode`; regression in `tests/test_evaluator.py` confirms permuted `case_id` misses stale replay |
| WP02-R02 | WP-02 | LOW | `BenchmarkRequest.seeds` lacked per-element `[0, 100_000]` bounds | CLOSED | Added `Annotated[int, Field(ge=0, le=100_000)]` on `BenchmarkRequest.seeds`; regression in `tests/test_api.py` |
| WP03-R01 | WP-03 | MEDIUM | `handleMutate` discarded `mutateLayout` result before `evaluateCase`, risking stale UI on evaluation failure | CLOSED | Applied `mutateLayout` geometry/overlay state immediately before `evaluateCase` in `frontend/src/App.tsx` |
| WP03-R02 | WP-03 | LOW | Preset `<select>` rendered duplicate `<option>` when `seed:kind` matched a preset | CLOSED | Guarded custom `<option>` with `!PRESETS.some(...)` in `frontend/src/App.tsx` |
| WP04-R01 | WP-04 | MEDIUM | Changing `Provider`, `Layout`, or `Render` mode in UI left stale image/verdict on screen until `Evaluate AI` was clicked | CLOSED | Wired `onChange` handlers in `frontend/src/App.tsx` to immediately re-evaluate and sync UI state |
| WP05-R01 | WP-05 | LOW | Long `ORACLE: FAIL` badge in `Seed 1` Level-2 overlay slightly overlapped `Callouts: ON` in SVG header | CLOSED | Shortened left header label and reduced header/badge font size in `renderer/svg.py` |
| WP05-R02 | WP-05 | LOW | Benchmark table rightmost `Source`/`Inspect` columns clipped on narrow card container | CLOSED | Added `overflowX: "auto"` wrapper around Benchmark table in `frontend/src/App.tsx` |
