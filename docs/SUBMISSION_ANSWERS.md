# Blueprint — Official Hackathon Submission Writeup (Track 2)

## Project Title
**Blueprint — Spatial-Constraint Verification Factory**

## Track
**Track 2 — Visual Task Factory** (Innodata Frontier AI Hackathon 2026)

## 1. Problem Statement
Multimodal AI models are increasingly asked to inspect facility floorplans, warehouse layouts, and technical diagrams. However, models can accurately extract printed dimensions (`1.11m` corridor vs. `1.40m` cart) and still issue confident, physically impossible `PASS` verdicts. Existing VQA benchmarks rarely separate OCR extraction from genuine spatial-constraint reasoning or provide mathematically verifiable ground truth.

## 2. What Blueprint Builds
Blueprint combines a **Visual Task Factory (Level 1)** with an **Explainable Spatial Verification Engine (Level 2)**:
- **Compositional Procedural Generator:** Deterministically synthesizes paired `valid` and `invalid` 2D facility floorplans across four archetypes (`corridor_pinch`, `door_swing_block`, `rack_detour_trap`, `choke_pillar`) with both `callout` and `grid_only` rendering modes.
- **Independent Continuous Geometry Oracle:** Unions walls, rectangular obstacles, and 90° door-swing sectors in `shapely`, runs 8-connected A\* on inflated geometry, and independently validates the continuous swept cart footprint (`LineString.buffer(cart_radius)`) against uninflated obstacles.
- **VLM Evaluator & Failure Taxonomy:** Pairs an OCR dimension-reading control with spatial reachability evaluation and 2× repeatability checks, classifying errors into `FALSE_SAFE`, `DETOUR_BLINDNESS`, `BRANCH_LOGIC_COLLAPSE`, `OCR_ERROR`, `PARSE_ERROR`, or `API_ERROR`.
- **Interactive Workbench & Exported Dataset:** A React/TypeScript/Vite UI backed by FastAPI, plus a self-contained verifiable dataset (`data/dataset/blueprint_v1.json`, 20 cases, 40 PNGs, 20 geometry traces).

## 3. Validation & Evidence
- **Automated Suite:** `34` passing pytest tests (including 50-seed cold batch of 100 blueprints with `0` oracle errors, continuous corner-case tests, permutation invariance, failure-injection, and clean-clone verification), `ruff` lint clean, `tsc --noEmit` clean, `vite build` clean.
- **Controlled VLM Findings (`gemini-3.1-flash-lite`, 10 paired seeds / 20 cases):**
  - OCR Control: **100% (20/20)**
  - Spatial Reachability: **75% (15/20)**
  - Paired Valid/Invalid Consistency: **50% (5/10)**
  - Failure Repeatability: **5/5** (`2` `FALSE_SAFE`, `2` `DETOUR_BLINDNESS`, `1` `BRANCH_LOGIC_COLLAPSE`)
- **Offline Replay & Live Honesty:** Replay mode serves recorded `gemini-3.1-flash-lite` outputs with explicit `REPLAY` attribution; Live mode never silently falls back to Replay.

## 4. Honest Limitations
These results demonstrate controlled synthetic spatial-reasoning failures on a specific model and 10-pair sample—not universal multimodal model failure or real-world architectural safety certification.

## 5. How to Reproduce from a Clean Clone
```bash
uv sync --frozen
cd frontend && npm install && cd ..
make validate
make dev-backend   # http://127.0.0.1:8000
make dev-frontend  # http://127.0.0.1:5173
```
