# Security & Quality Findings Ledger

Last updated: 2026-11-27

| ID | WP | Severity | Finding | Status | Remediation & Regression |
|---|---|---|---|---|---|
| WP01-R01 | WP-01 | HIGH | `start`/`exit_pt` 0.10m grid rounding allowed a 2cm obstacle overlap (`start=3.56` -> `3.60`) to return a false `PASS`, and OOB coordinates were silently clamped | CLOSED | Added explicit interior bounds + continuous `Point.buffer(cart_r)` check on `start`/`exit_pt` and anchored A* endpoints; regression in `tests/test_oracle.py`; Probe 3 confirmed `False` |
| WP01-R02 | WP-01 | MEDIUM | `start == exit_pt` returned false `FAIL` (`Path has fewer than two points`) | CLOSED | Handled `start == exit_pt` via continuous `Point` clearance check; regression in `tests/test_oracle.py`; Probe 2 confirmed `True` |
| WP01-R03 | WP-01 | MEDIUM | `LayoutAudit` ignored callout overlaps against obstacles, `START`, and `EXIT` | CLOSED | Added obstacle and endpoint bounding-box overlap checks to `LayoutAudit`; regression in `tests/test_generator_and_renderer.py`; Probe 4 confirmed `passed=False` |
