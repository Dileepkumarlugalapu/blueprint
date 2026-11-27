# Blueprint — Deadline-Based Development Roadmap

**Start:** 2026-11-27 · **Submission Deadline:** 2026-12-06 (9 days)

| Dates | Work Package | Objective | Exit Gate |
|---|---|---|---|
| **Nov 27 (Day 1)** | **Step 1: Foundation** | Workspace, Git, architecture, scope, roadmap, workflow, project memory, Python/uv env, smoke test | Clean repo, `pytest` smoke test passes, `ruff` clean |
| **Nov 28–29 (Days 2–3)** | **WP-01: Oracle, Generator & Renderer** | `core/` contracts, `oracle/` exact Shapely + swept-capsule validator, `generator/` (4 archetypes + grid-only mode + permutations), `renderer/` + overlap audit | Corner-case tests + 50-seed cold batch (0 oracle errors) + Hydrogen review |
| **Nov 30–Dec 1 (Days 4–5)** | **WP-02: API & VLM Evaluator** | `evaluator/` (OCR control, reachability, repeatability, failure taxonomy, raw logging) + `api/` FastAPI endpoints | API contract tests + multi-seed VLM benchmark run + Hydrogen review |
| **Dec 2–3 (Days 6–7)** | **WP-03: Interactive Workbench UI** | React/Vite UI (AI vs. Oracle side-by-side, overlay toggle, mutation/repair controls, Benchmark Mode view) | Frontend build/lint + end-to-end UI/API integration test + Hydrogen review |
| **Dec 4 (Day 8)** | **WP-04: Hardening & Regression Loop** | **Feature freeze at EOD.** Adversarial edge-case hardening, cold-session reproducibility run, full regression suite | Zero open HIGH/CRITICAL findings; clean cold run |
| **Dec 5 (Day 9)** | **WP-05: Demo Rehearsal & Submission** | **No new features.** 3-minute live demo script, verified offline `demo_bundle`, submission writeup, video/screenshots | Two consecutive clean demo rehearsals without manual repair |
| **Dec 6** | **Buffer & Submit** | **No code edits except critical blockers.** Final check, secret scan, submit before deadline | Submitted |
