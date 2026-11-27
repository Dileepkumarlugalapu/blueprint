# Blueprint — Spatial-Constraint Verification Factory

**Innodata Frontier AI Hackathon 2026 · Track 2 (Visual Task Factory)**

Multimodal AI models can read floorplan numbers accurately and still declare a physically impossible route `PASS`. **Blueprint** pairs a deterministic 2D architectural floorplan factory with an independent **continuous swept-capsule geometry oracle** (`shapely`) to expose, localize, and benchmark spatial reasoning failures against verifiable mathematical ground truth.

---

## What It Demonstrates

1. **Independent Continuous Oracle:** Unions walls, obstacles, and 90° door-swing sectors, plans an 8-connected A\* route on inflated geometry, and post-validates the continuous swept cart footprint (`LineString.buffer(cart_radius)`) against uninflated obstacles.
2. **Three Observable VLM Failure Classes** (with `100%` OCR accuracy on `gemini-3.1-flash-lite`, `10` paired seeds / `20` cases):
   - **`FALSE_SAFE`** (Seed 0, 4): Reads `1.11m < 1.40m` cart accurately, yet approves the invalid corridor (`PASS`).
   - **`DETOUR_BLINDNESS`** (Seed 2, 6): Sees a `0.90m` narrow gap and says `FAIL`, missing the open `2.40m` detour.
   - **`BRANCH_LOGIC_COLLAPSE`** (Seed 7): Notes the `1.95m` bottom gap fits the `1.40m` cart, yet says `FAIL` because the unused top gap is narrow.
3. **Exported Verifiable Benchmark Dataset:** [`data/dataset/blueprint_v1.json`](data/dataset/blueprint_v1.json) bundles 20 self-contained cases with input PNGs, Level-2 verification overlays, continuous geometry traces (`traces/*.json`), and recorded VLM evaluations.

---

## Clean-Clone Quickstart (Works 100% Offline in Replay Mode)

```bash
uv sync
cd frontend && npm install && cd ..
make validate
```

Run locally in two terminals:

```bash
make dev-backend   # FastAPI on http://127.0.0.1:8000
make dev-frontend  # Workbench UI on http://127.0.0.1:5173
```

To use **Live VLM API** mode, copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Live mode never silently falls back to Replay if a key is missing or an API call fails.

---

## Repository Layout

- `backend/src/blueprint/` — `core/`, `oracle/`, `generator/`, `renderer/`, `evaluator/`, `api/`
- `frontend/` — React + TypeScript + Vite Workbench & Benchmark UI
- `data/demo_bundle/replay_index.json` — Recorded `gemini-3.1-flash-lite` outputs for offline replay
- `data/dataset/` — Exported verifiable benchmark package (`blueprint_v1.json`, `images/`, `traces/`)
- `scripts/export_dataset.py` — Deterministic dataset exporter
- `docs/` — [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) · [ROADMAP.md](docs/ROADMAP.md) · [SCOPE.md](docs/SCOPE.md) · [WORKFLOW.md](docs/WORKFLOW.md)
