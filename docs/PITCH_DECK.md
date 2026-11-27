# Blueprint — 6-Slide Pitch Deck

## Slide 1 — The Problem: AI Says `PASS`, Physics Says `FAIL`
- **Visual:** `seed_00_invalid` floorplan (`1.11m` corridor, `1.40m` cart) with AI Verdict `PASS` vs. Oracle `FAIL`.
- **Headline:** Multimodal AI can read `1.11m` and `1.40m` with **100% OCR accuracy**—and still approve a physically impossible route.
- **Takeaway:** Standard VQA benchmarks miss spatial-constraint collapse.

## Slide 2 — The Solution: Blueprint (Level 1 + Level 2)
- **Level 1 (Evaluation Factory):** Procedural 2D facility floorplans with exact paired valid/invalid mutations and deterministic ground truth.
- **Level 2 (Verification Product):** Independent **continuous swept-capsule geometry oracle** (`shapely`) that reveals the exact green clearance corridor or red bottleneck zone.

## Slide 3 — How the Independent Oracle Works
- **Pipeline:** Union walls + obstacles + 90° door-swing sectors -> inflate by `cart_radius + eps` -> 8-connected A\* -> **continuous `LineString.buffer(cart_radius)` post-validation** against uninflated geometry.
- **Why It Matters:** Zero grid-rounding false `PASS`es; every `PASS`/`FAIL` is mathematically verifiable.

## Slide 4 — Three Observable Spatial Failure Classes
- **10-Seed Stratified Study (`gemini-3.1-flash-lite`, `20` cases):**
  - **OCR Control:** `100% (20/20)`
  - **Reachability:** `75% (15/20)` | **Paired Consistency:** `50% (5/10)` | **Repeatability:** `5/5`
- **Taxonomy:** `FALSE_SAFE` (approves pinched corridor), `DETOUR_BLINDNESS` (misses open detour), `BRANCH_LOGIC_COLLAPSE` (rejects valid layout because an unused branch is narrow).

## Slide 5 — Interactive Workbench & Exported Dataset
- **Workbench UI:** Live AI vs. Oracle comparison, Level-2 overlay reveal, valid/invalid variant switching, and Benchmark Mode.
- **Verifiable Dataset (`data/dataset/blueprint_v1.json`):** 20 cases, 40 PNGs, 20 continuous geometry traces, and recorded VLM evaluations—100% reproducible from a clean `git clone`.

## Slide 6 — Impact & Scope Honesty
- **Impact:** Turns multimodal spatial evaluation from subjective grading into deterministic geometric verification.
- **Honest Scope:** Demonstrates controlled synthetic spatial-reasoning failures on tested models—not universal VLM failure or real-world building safety certification.
