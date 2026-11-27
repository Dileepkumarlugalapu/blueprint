# Blueprint — 3-Minute Live Demo Script & Submission Checklist

## 1. Pre-Flight (30 Seconds Before Demo)
1. Run `make validate` (confirm `ruff`, `pytest`, `tsc --noEmit`, `vite build` all pass).
2. Start backend and frontend in two terminals:
   - `make dev-backend` (`http://127.0.0.1:8000`)
   - `make dev-frontend` (`http://127.0.0.1:5173`)
3. Confirm header shows **`API Connected`** and **`Replay (Recorded Offline)`** (or `Live VLM API` if `GEMINI_API_KEY` is active; Replay works 100% offline with zero network dependency).

## 2. 3-Minute Judge Narrative
- **0:00–0:30 — The Problem & Immediate Hook (`Seed 0 · Corridor False-Safe`):**
  - Show the `14m x 9m` facility floorplan (`Cart Diameter: 1.40m`).
  - Point to the right-hand panel: **Multimodal AI Verdict: `PASS`** (even though OCR Control passed and the AI read `1.11m`!). **Independent Geometry Oracle: `FAIL`**.
  - *"The AI read the exact number, yet approved an impossible route."*
- **0:30–1:15 — Level-2 Proof & Controlled Repair:**
  - Click **`Reveal Level-2 Overlay`**: the red dashed collision zone highlights the `1.11m < 1.40m` bottleneck.
  - Click **`Repair Layout`**: the rack shifts to `1.90m`, the Oracle flips to **`PASS (CLEAR)`**, and the green swept cart corridor proves physical clearance end-to-end.
  - Click **`Inject Violation`** to flip it back to **`FAIL`**.
- **1:15–2:15 — Distinct Spatial Failure Taxonomy:**
  - Switch to **`Seed 2 · Detour Blindness`**: AI sees the `0.90m` narrow top gap and falsely says `FAIL`, missing the `2.40m` lower detour (Oracle `PASS` with green route).
  - Switch to **`Seed 7 · Branch-Logic Collapse`**: AI explicitly notes the `1.95m` bottom gap is wider than the `1.40m` cart, yet says `FAIL` because the top gap is narrow.
- **2:15–3:00 — Repeatable Benchmark Factory (`Benchmark & Forensics` tab):**
  - Click **`Run Benchmark`** on `seeds 0..9` (`20` paired cases):
    - **OCR Control Accuracy:** `100%`
    - **Reachability Accuracy:** `75%`
    - **Paired Consistency:** `50%`
    - **API Errors:** `0`
  - Show the failure taxonomy (`FALSE_SAFE: 2`, `DETOUR_BLINDNESS: 2`, `BRANCH_LOGIC_COLLAPSE: 1`) and click **`Inspect`** on any row to jump straight back to its geometric proof.

## 3. Submission Checklist
- [x] Track 2 alignment: synthetic images, visual questions, independently verifiable answers, meaningful variation, repeatability.
- [x] Continuous swept-capsule geometric oracle (`shapely`).
- [x] Real recorded VLM outputs in `data/demo_bundle/replay_index.json` (zero fabricated AI verdicts).
- [x] `.env` excluded by `.gitignore`; secret scan clean.
- [x] Two consecutive clean browser demo rehearsals completed.
