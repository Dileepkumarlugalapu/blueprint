# Next Task

Authorize and implement **WP-02**:
- `blueprint/evaluator/`: `VLMProvider` abstraction (30s timeout, bounded retries, key redaction), disk cache (`data/vlm_cache.jsonl`), offline `replay` bundle, OCR control, repeatability runner, and failure classifier (`FALSE_SAFE`, `DETOUR_BLINDNESS`, `BRANCH_LOGIC_COLLAPSE`, `OCR_ERROR`).
- `blueprint/api/`: FastAPI endpoints (`/health`, `/api/generate`, `/api/verify`, `/api/mutate`, `/api/evaluate`, `/api/benchmark/run`) + API tests.
