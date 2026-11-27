# Blueprint — Feature Scope & Priorities

## P0 — Must-Have (Core Submission)
1. **Independent Geometric Oracle:** Shapely union of walls, rectangular obstacles, and 90° door-swing sectors; cart-radius inflation; 8-connected A*; mandatory continuous swept-capsule validation against uninflated geometry; violation/bottleneck localization.
2. **Compositional Paired Generator:** 4+ distinct archetypes (`corridor_pinch`, `door_swing_block`, `rack_detour_trap`, `choke_pillar`), paired valid/invalid mutations, layout permutations, and **grid-only mode** (no bottleneck callout shortcuts).
3. **Deterministic Architectural Renderer:** Crisp SVG -> PNG with `1.0m` grid, door-swing arcs, dimension callouts, automated overlap audit, and Level-2 verification overlay (green corridor / red violation zone).
4. **VLM Evaluator & Failure Taxonomy:** OCR dimension control, spatial reachability evaluation, repeatability check, and automated classification (`FALSE_SAFE`, `DETOUR_BLINDNESS`, `BRANCH_LOGIC_COLLAPSE`, `OCR_ERROR`) with preserved raw responses.
5. **FastAPI Backend & Interactive Workbench UI:** Live generate -> AI verdict -> Oracle verify -> Overlay reveal -> Mutate/Repair flow, plus **Benchmark Mode** showing repeatable metrics across seeds.

## P1 — High-Value Polish (Only After P0 Passes Review)
1. **Interactive Obstacle/Door Editor:** Drag or adjust obstacle coordinates/door swing in the UI and re-verify live.
2. **Multi-Model Comparison:** Side-by-side comparison of 2+ VLM models on the same stratified seed set.
3. **Exportable Verification Report:** One-click JSON + annotated PNG bundle download.

## Explicit Non-Goals (Out of Scope)
- 3D/BIM/IFC/DWG/DXF CAD file parsing.
- Continuous multi-agent robotics physics simulation.
- User authentication, multi-tenancy, or cloud database hosting.
- Custom model fine-tuning or training.
