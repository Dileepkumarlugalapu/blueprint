# Blueprint — Agent & Engineering Rules

## Project Identity
- **Name:** Blueprint — Spatial-Constraint Verification Factory
- **Track:** Innodata Frontier AI Hackathon 2026 — Track 2 (Visual Task Factory)
- **Deadline:** December 6, 2026
- **Workspace:** `/Users/dileep/.gemini/antigravity/scratch/blueprint`
- **Frozen Validation Evidence:** `/Users/dileep/.gemini/antigravity/scratch/blueprint-probe` (read-only reference; do not modify)

## Non-Negotiable Rules
1. **Work-Package Discipline:** Implement only the currently authorized Work Package (`WP-01` through `WP-05`). Do not jump ahead.
2. **Continuous Geometry Truth:** Any valid route found on a discretized grid MUST be independently post-validated as a continuous swept capsule (`LineString.buffer(cart_radius)`) against the original uninflated obstacles, walls, and 90-degree door-swing sectors.
3. **No Self-Certification:** Every Work Package requires separate Builder, Tester, and Hydrogen Independent Review passes before closure.
4. **No Fake Results or Secrets:** Never commit `.env` or API keys. Never fabricate, cherry-pick, or hide failed VLM/oracle results. Preserve raw model outputs and cold-run evidence.
5. **Project Memory Continuity:** Update `project-memory/status.md`, `work-ledger.md`, `next-task.md`, and `handoff.md` at the end of every session.
6. **Repository Isolation:** Do not modify or import from unrelated portfolio repositories or `blueprint-probe`.
