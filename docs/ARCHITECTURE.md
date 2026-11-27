# Blueprint — System Architecture

## 1. High-Level Data Flow

```text
Seed + Archetype + Mode (grid-only vs. explicit callouts)
   │
   ▼
[1. Generator] ──► BlueprintSpec (walls, obstacles, 90° door swings, start, exit, cart_width)
   │                    │
   │                    ├──► [2. Independent Geometry Oracle]
   │                    │       • Union walls + obstacles + door-swing sectors (Shapely)
   │                    │       • Inflate by cart_radius + safety_eps
   │                    │       • 8-connected A* path search
   │                    │       • Continuous swept-capsule validation vs. uninflated geometry
   │                    │       • Bottleneck / violation localization
   │                    │       ▼
   │                    │    OracleResult (PASS/FAIL, path, min_clearance, collision_area, violation)
   │                    │
   ▼                    ▼
[3. Deterministic SVG/PNG Renderer] (resvg-py)
   ├──► Clean Floorplan PNG (input to VLM & UI)
   └──► Level-2 Verified Overlay PNG (green swept corridor / red collision zone)
   │
   ▼
[4. VLM Evaluator & Failure Classifier]
   ├──► OCR / Dimension Control Prompt
   ├──► Spatial Reachability Prompt (+ 2x repeatability check)
   └──► Failure Taxonomy: FALSE_SAFE | DETOUR_BLINDNESS | BRANCH_LOGIC_COLLAPSE | OCR_ERROR
   │
   ▼
[5. FastAPI Backend] ◄──► [6. React / TypeScript / Vite Workbench UI]
```

## 2. Backend Module Boundaries (`backend/src/blueprint/`)

| Package | Responsibility | Key Invariants |
|---|---|---|
| `core/` | Pydantic v2 contracts (`BlueprintSpec`, `OracleResult`, `VLMReport`, `FailureClass`), settings (`pydantic-settings`), deterministic seeding | Immutable models (`frozen=True`), strict schema validation |
| `oracle/` | Shapely polygon union, Minkowski inflation, A* search, continuous swept-capsule post-validation, bottleneck finder | Zero false-PASSes; continuous check against uninflated geometry is mandatory |
| `generator/` | Compositional archetypes (`corridor_pinch`, `door_swing_block`, `rack_detour_trap`, `choke_pillar`), paired valid/invalid mutations, layout permutations, grid-only mode | Every generated pair must pass oracle differential check (`valid=PASS`, `invalid=FAIL`) |
| `renderer/` | Architectural SVG generation (`1.0m` grid, walls, obstacles, door-swing arcs, callouts, Level-2 overlays) + PNG rasterization (`resvg-py`) + overlap audit | Zero misleading label/wall overlaps; exact world-to-pixel coordinate mapping |
| `evaluator/` | Multi-provider VLM client (`gemini-3.1-flash-lite`, `gemini-3-flash-preview`, OpenAI optional), OCR control, repeatability runner, failure classifier, raw artifact logger | Never swallow API errors as model verdicts; preserve raw responses |
| `api/` | FastAPI routers (`/health`, `/api/generate`, `/api/verify`, `/api/mutate`, `/api/evaluate`, `/api/benchmark/run`) | Stateless or local artifact-backed; CORS configured for Vite dev/preview |

## 3. AI Provider Resilience & Demo-First Design
- **Provider Abstraction (`evaluator/`):** Unified `VLMProvider` interface with `timeout_s=30`, `max_retries=2` (exponential backoff on 429/503), strict JSON extraction with raw-response preservation, and **log/artifact redaction** (API keys never logged or serialized).
- **Disk Cache & Offline Demo Mode:** Every VLM call is keyed by `(model, prompt_version, sha256(image_bytes))` in `data/vlm_cache.jsonl`. Demo Mode supports `live` (real API with graceful timeout fallback) and `replay` (deterministic pre-verified bundle from `data/demo_bundle/`), guaranteeing zero stage failure on rate limits or outages.
- **30-Second Judge Flow (Demo-First):**
  1. **0–10s:** Clean facility floorplan (`START`, `EXIT`, `1.20m` cart, `1.0m` grid, door-swing arc).
  2. **10–20s:** Side-by-side **AI Verdict** (`PASS — route is clear`) vs. **Independent Oracle** (`FAIL — 0.85m clearance < 1.20m cart`).
  3. **20–30s:** Click **Reveal Verification** -> red collision zone lights up; click **Repair Layout** -> flipped door swing passes continuous swept-capsule check with green corridor.

## 4. Frontend Architecture (`frontend/` — WP-03)
- **Framework:** React + TypeScript + Vite.
- **Views:**
  1. **Interactive Inspector:** Floorplan canvas, AI Verdict vs. Verified Oracle Verdict card, toggleable Level-2 swept-corridor/collision overlay, and one-click `Inject Violation` / `Repair Layout` mutation controls.
  2. **Benchmark & Forensics Mode:** Batch runner over `N` seeds, live OCR vs. Reachability vs. Pair Consistency metrics, and breakdown by failure class (`FALSE_SAFE`, `DETOUR_BLINDNESS`, `BRANCH_LOGIC_COLLAPSE`).
