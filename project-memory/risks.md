# Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Explicit bottleneck callouts allow frontier VLMs to solve via arithmetic shortcut | High | Add `grid-only` mode in WP-01 (no bottleneck callout labels) |
| Free-tier VLM API rate limits (`20 req/day` on `gemini-3-flash-preview`) | Medium | Support multi-provider/model config (`gemini-3.1-flash-lite`, OpenAI) + incremental caching + offline demo fallback bundle |
| Discretized A* grid grazes continuous corners | High | Mandatory `LineString.buffer(cart_radius)` check against uninflated original geometry |
