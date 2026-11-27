# Decisions Log (Append-Only)

- **D-001 (2026-11-27):** Selected **Blueprint & Spatial-Constraint Verification Factory (Track 2)** after the 4-hour `blueprint-probe` validation passed Gates A–E (`25/25` oracle, `10/10` visual audit, `gemini-3.1-flash-lite` `100%` OCR vs `75%` reachability / `50%` pair consistency / `5/5` repeatable failures). `blueprint-probe` remains frozen as reference evidence.
- **D-002 (2026-11-27):** Enforce continuous swept-capsule post-validation (`LineString.buffer(cart_radius)`) against uninflated original geometry on every `PASS` route from the discretized A* grid.
- **D-003 (2026-11-27):** Include a **grid-only mode** (no explicit bottleneck dimension callouts) in `WP-01` to eliminate arithmetic-shortcut leakage on stronger frontier VLMs.
