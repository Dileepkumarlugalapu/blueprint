import type {
  BenchmarkSummary,
  CaseKind,
  EvaluateResponse,
  MutateResponse,
  ProviderMode,
  RenderMode,
  Showcase3DCondition,
  Showcase3DResponse,
} from "./types";

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return (await res.json()) as T;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch("/health");
    return res.ok;
  } catch {
    return false;
  }
}

export function evaluateCase(params: {
  seed: number;
  kind: CaseKind;
  mode: RenderMode;
  provider_mode: ProviderMode;
}): Promise<EvaluateResponse> {
  return postJson<EvaluateResponse>("/api/evaluate", params);
}

export function mutateLayout(params: {
  seed: number;
  target: CaseKind;
  mode: RenderMode;
}): Promise<MutateResponse> {
  return postJson<MutateResponse>("/api/mutate", params);
}

export function runBenchmark(params: {
  seeds: number[];
  mode: RenderMode;
  provider_mode: ProviderMode;
}): Promise<BenchmarkSummary> {
  return postJson<BenchmarkSummary>("/api/benchmark/run", params);
}

export function evaluateShowcase3D(params: {
  seed: number;
  kind: CaseKind;
  condition: Showcase3DCondition;
  provider_mode: ProviderMode;
  beam_z_min_m?: number;
}): Promise<Showcase3DResponse> {
  return postJson<Showcase3DResponse>("/api/showcase3d/evaluate", params);
}
