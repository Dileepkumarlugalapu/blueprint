# Blueprint — Spatial-Constraint Verification Factory

**Innodata Frontier AI Hackathon 2026 · Track 2 (Visual Task Factory)**

Blueprint is a two-level multimodal verification system and synthetic visual task factory for 2D facility/warehouse floorplans:

1. **Level 1 — Evaluation Factory:** Procedurally generates paired valid/invalid architectural floorplans from a formal geometric specification, computes exact ground truth via continuous computational geometry, runs OCR-controlled VLM evaluations, and classifies repeatable spatial reasoning failures (`False-safe corridor`, `Detour blindness`, `Branch-logic collapse`).
2. **Level 2 — Spatial Verification Product:** Independently verifies whether a cart of diameter $W$ can traverse from `START` to `EXIT` without violating walls, obstacles, or 90° door-swing arcs, rendering an explainable green swept-clearance corridor or red collision/bottleneck overlay.

## Status
- **Phase:** Step 1 — Foundation, Architecture, and Planning (no feature implementation yet).
- **Docs:** [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [ROADMAP.md](docs/ROADMAP.md) · [SCOPE.md](docs/SCOPE.md) · [WORKFLOW.md](docs/WORKFLOW.md)
- **Memory:** [project-memory/status.md](project-memory/status.md) · [project-memory/handoff.md](project-memory/handoff.md)
