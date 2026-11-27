import { useEffect, useState } from "react";
import { checkHealth, evaluateCase, mutateLayout, runBenchmark } from "./api";
import type {
  BenchmarkSummary,
  CaseEvaluation,
  CaseKind,
  EvaluateResponse,
  ProviderMode,
  RenderMode,
} from "./types";

const PRESETS: { label: string; seed: number; kind: CaseKind }[] = [
  { label: "Seed 0 · Corridor False-Safe", seed: 0, kind: "invalid" },
  { label: "Seed 2 · Detour Blindness", seed: 2, kind: "valid" },
  { label: "Seed 7 · Branch-Logic Collapse", seed: 7, kind: "valid" },
  { label: "Seed 1 · Door-Swing Block", seed: 1, kind: "invalid" },
];

export default function App() {
  const [tab, setTab] = useState<"inspector" | "benchmark">("inspector");
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [providerMode, setProviderMode] = useState<ProviderMode>("replay");
  const [renderMode, setRenderMode] = useState<RenderMode>("callout");

  // Inspector state
  const [seed, setSeed] = useState<number>(0);
  const [kind, setKind] = useState<CaseKind>("invalid");
  const [showOverlay, setShowOverlay] = useState<boolean>(false);
  const [evalData, setEvalData] = useState<EvaluateResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Benchmark state
  const [benchSeedsText, setBenchSeedsText] = useState<string>("0,1,2,3,4,5,6,7,8,9");
  const [benchData, setBenchData] = useState<BenchmarkSummary | null>(null);
  const [benchLoading, setBenchLoading] = useState<boolean>(false);

  useEffect(() => {
    checkHealth().then(setBackendOk);
  }, []);

  async function handleEvaluate(
    targetSeed = seed,
    targetKind = kind,
    targetMode = renderMode,
    targetProvider = providerMode
  ) {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await evaluateCase({
        seed: targetSeed,
        kind: targetKind,
        mode: targetMode,
        provider_mode: targetProvider,
      });
      setEvalData(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void handleEvaluate(0, "invalid", "callout", "replay");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleMutate(target: CaseKind) {
    setLoading(true);
    setErrorMsg(null);
    setKind(target);
    try {
      await mutateLayout({ seed, target, mode: renderMode });
      setShowOverlay(true);
      const res = await evaluateCase({
        seed,
        kind: target,
        mode: renderMode,
        provider_mode: providerMode,
      });
      setEvalData(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleRunBenchmark() {
    setBenchLoading(true);
    setErrorMsg(null);
    try {
      const parsed = benchSeedsText
        .split(",")
        .map((s) => Number.parseInt(s.trim(), 10))
        .filter((n) => !Number.isNaN(n) && n >= 0);
      const res = await runBenchmark({
        seeds: parsed.length > 0 ? parsed : [0, 1, 2, 3],
        mode: renderMode,
        provider_mode: providerMode,
      });
      setBenchData(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBenchLoading(false);
    }
  }

  function inspectFromBenchmark(c: CaseEvaluation) {
    setSeed(c.seed);
    setKind(c.kind);
    setTab("inspector");
    setShowOverlay(true);
    void handleEvaluate(c.seed, c.kind, renderMode, providerMode);
  }

  const ev = evalData?.evaluation;
  const oracle = evalData?.oracle;
  const aiDisagrees =
    ev !== undefined &&
    oracle !== undefined &&
    (ev.vlm_verdict === "PASS" || ev.vlm_verdict === "FAIL") &&
    (ev.vlm_verdict === "PASS") !== oracle.passed;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <h1>Blueprint — Spatial-Constraint Verification Workbench</h1>
          <span>Innodata Track 2 · Continuous Geometry Oracle + Multimodal Forensics</span>
        </div>
        <div className="topbar-controls">
          <span className={`pill ${backendOk ? "ok" : "fail"}`}>
            {backendOk === null ? "Checking API..." : backendOk ? "API Connected" : "API Offline"}
          </span>
          <select
            className="select-dark"
            value={providerMode}
            onChange={(e) => {
              const next = e.target.value as ProviderMode;
              const nextRender = next === "replay" ? "callout" : renderMode;
              setProviderMode(next);
              if (next === "replay" && renderMode !== "callout") {
                setRenderMode("callout");
              }
              if (tab === "inspector") {
                void handleEvaluate(seed, kind, nextRender, next);
              }
            }}
            aria-label="Provider Mode"
          >
            <option value="replay">Replay (Recorded Offline)</option>
            <option value="live">Live VLM API</option>
          </select>
          <button
            className={`tab-btn ${tab === "inspector" ? "active" : ""}`}
            onClick={() => setTab("inspector")}
          >
            Inspector (30s Demo)
          </button>
          <button
            className={`tab-btn ${tab === "benchmark" ? "active" : ""}`}
            onClick={() => setTab("benchmark")}
          >
            Benchmark & Forensics
          </button>
        </div>
      </header>

      {errorMsg && <div className="disagreement-banner">Error: {errorMsg}</div>}

      {tab === "inspector" && (
        <>
          <div className="toolbar">
            <label>
              <strong>Preset:</strong>{" "}
              <select
                value={`${seed}:${kind}`}
                onChange={(e) => {
                  const [s, k] = e.target.value.split(":");
                  const ns = Number(s);
                  const nk = k as CaseKind;
                  setSeed(ns);
                  setKind(nk);
                  void handleEvaluate(ns, nk, renderMode, providerMode);
                }}
              >
                {PRESETS.map((p) => (
                  <option key={p.label} value={`${p.seed}:${p.kind}`}>
                    {p.label}
                  </option>
                ))}
                {!PRESETS.some((p) => p.seed === seed && p.kind === kind) && (
                  <option value={`${seed}:${kind}`}>
                    Custom (Seed {seed} · {kind})
                  </option>
                )}
              </select>
            </label>

            <label>
              <strong>Seed:</strong>{" "}
              <input
                type="number"
                min={0}
                max={10000}
                value={seed}
                onChange={(e) => setSeed(Math.max(0, Number(e.target.value)))}
                style={{ width: 74 }}
              />
            </label>

            <label>
              <strong>Layout:</strong>{" "}
              <select
                value={kind}
                onChange={(e) => {
                  const nk = e.target.value as CaseKind;
                  setKind(nk);
                  void handleEvaluate(seed, nk, renderMode, providerMode);
                }}
              >
                <option value="valid">Valid</option>
                <option value="invalid">Invalid</option>
              </select>
            </label>

            <label>
              <strong>Render:</strong>{" "}
              <select
                value={renderMode}
                onChange={(e) => {
                  const nm = e.target.value as RenderMode;
                  setRenderMode(nm);
                  void handleEvaluate(seed, kind, nm, providerMode);
                }}
              >
                <option value="callout">Callouts ON</option>
                <option value="grid_only" disabled={providerMode === "replay"}>
                  {providerMode === "replay"
                    ? "Grid-Only (Live API only)"
                    : "Grid-Only (No Shortcuts)"}
                </option>
              </select>
            </label>

            <button
              className="btn primary"
              disabled={loading}
              onClick={() => void handleEvaluate(seed, kind, renderMode, providerMode)}
            >
              {loading ? "Evaluating..." : "Evaluate AI"}
            </button>
            <button
              className="btn danger"
              disabled={loading}
              onClick={() => void handleMutate("invalid")}
            >
              Switch to Invalid Variant
            </button>
            <button
              className="btn success"
              disabled={loading}
              onClick={() => void handleMutate("valid")}
            >
              Switch to Valid Variant
            </button>
            <button
              className="btn"
              disabled={!evalData}
              onClick={() => setShowOverlay((v) => !v)}
            >
              {showOverlay ? "Hide Level-2 Overlay" : "Reveal Level-2 Overlay"}
            </button>
          </div>

          <div className="split-grid">
            <div className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 10,
                }}
              >
                <strong>
                  {evalData
                    ? `${evalData.spec.case_id} (${evalData.spec.archetype}) · Cart ${evalData.spec.cart_width_m.toFixed(2)}m`
                    : "Loading blueprint..."}
                </strong>
                <span className={`pill ${showOverlay ? "info" : "warn"}`}>
                  {showOverlay ? "Level-2 Verification Overlay" : "Raw AI Input Image"}
                </span>
              </div>
              {evalData && (
                <img
                  className="canvas-img"
                  src={`data:image/png;base64,${
                    showOverlay ? evalData.overlay_b64 : evalData.image_b64
                  }`}
                  alt="Facility Blueprint"
                />
              )}
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0 }}>AI Verdict vs. Independent Oracle</h3>

              {aiDisagrees && (
                <div className="disagreement-banner">
                  AI–ORACLE DISAGREEMENT DETECTED ({ev?.failure_class})
                </div>
              )}

              {ev && (
                <div
                  className={`verdict-card ${
                    ev.vlm_verdict === "PASS" ? "pass" : "fail"
                  }`}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>Multimodal AI Verdict: {ev.vlm_verdict}</strong>
                    <span className="pill info">{ev.source.toUpperCase()}</span>
                  </div>
                  <p style={{ margin: "8px 0 6px", fontSize: 13 }}>
                    {ev.reason || "No explanation returned."}
                  </p>
                  <div style={{ fontSize: 12, color: "#475569", display: "flex", gap: 10 }}>
                    <span>OCR Control: {ev.ocr_ok ? "PASS" : "FAIL"}</span>
                    <span>Repeat: {ev.repeat_verdict ?? "N/A"}</span>
                    <span>Class: {ev.failure_class}</span>
                  </div>
                </div>
              )}

              {oracle && (
                <div className={`verdict-card ${oracle.passed ? "pass" : "fail"}`}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>Independent Geometry Oracle: {oracle.passed ? "PASS" : "FAIL"}</strong>
                    <span className={`pill ${oracle.passed ? "ok" : "fail"}`}>
                      VERIFIED TRUTH
                    </span>
                  </div>
                  <p style={{ margin: "8px 0 6px", fontSize: 13 }}>
                    {oracle.passed
                      ? oracle.reason
                      : evalData?.spec.violation_note || oracle.reason}
                  </p>
                  <div style={{ fontSize: 12, color: "#475569", display: "flex", gap: 12 }}>
                    <span>Min Clearance: {oracle.min_obstacle_clearance_m.toFixed(3)}m</span>
                    <span>Collision Area: {oracle.swept_collision_area.toFixed(4)}m²</span>
                  </div>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {tab === "benchmark" && (
        <>
          <div className="toolbar">
            <label>
              <strong>Seeds (comma-separated):</strong>{" "}
              <input
                type="text"
                value={benchSeedsText}
                onChange={(e) => setBenchSeedsText(e.target.value)}
                style={{ width: 220 }}
              />
            </label>
            <label>
              <strong>Render:</strong>{" "}
              <select
                value={renderMode}
                onChange={(e) => setRenderMode(e.target.value as RenderMode)}
              >
                <option value="callout">Callouts ON</option>
                <option value="grid_only" disabled={providerMode === "replay"}>
                  {providerMode === "replay"
                    ? "Grid-Only (Live API only)"
                    : "Grid-Only (No Shortcuts)"}
                </option>
              </select>
            </label>
            <button
              className="btn primary"
              disabled={benchLoading}
              onClick={() => void handleRunBenchmark()}
            >
              {benchLoading ? "Running..." : "Run Benchmark"}
            </button>
          </div>

          {benchData && (
            <>
              <div className="kpi-grid">
                <div className="kpi-card">
                  <span>OCR Control Accuracy</span>
                  <div className="kpi-value">{(benchData.ocr_accuracy * 100).toFixed(0)}%</div>
                </div>
                <div className="kpi-card">
                  <span>Reachability Accuracy</span>
                  <div className="kpi-value">{(benchData.reach_accuracy * 100).toFixed(0)}%</div>
                </div>
                <div className="kpi-card">
                  <span>Paired Consistency</span>
                  <div className="kpi-value">{(benchData.pair_consistency * 100).toFixed(0)}%</div>
                </div>
                <div className="kpi-card">
                  <span>API Errors</span>
                  <div className="kpi-value">{benchData.api_errors}</div>
                </div>
              </div>

              <div className="card" style={{ marginBottom: 18 }}>
                <strong>Failure Taxonomy Counts:</strong>{" "}
                {Object.entries(benchData.failure_counts).map(([cls, count]) => (
                  <span key={cls} className="pill warn" style={{ marginLeft: 8 }}>
                    {cls}: {count}
                  </span>
                ))}
              </div>

              <div className="card" style={{ overflowX: "auto" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Seed</th>
                      <th>Archetype</th>
                      <th>Kind</th>
                      <th>Expected</th>
                      <th>AI Verdict</th>
                      <th>Repeat</th>
                      <th>Failure Class</th>
                      <th>Source</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchData.cases.map((c) => (
                      <tr key={`${c.seed}-${c.kind}`}>
                        <td>{c.seed}</td>
                        <td>{c.archetype}</td>
                        <td>{c.kind}</td>
                        <td>{c.expected_pass ? "PASS" : "FAIL"}</td>
                        <td>
                          <span className={`pill ${c.vlm_ok ? "ok" : "fail"}`}>
                            {c.vlm_verdict}
                          </span>
                        </td>
                        <td>{c.repeat_verdict ?? "—"}</td>
                        <td>{c.failure_class}</td>
                        <td>{c.source}</td>
                        <td>
                          <button className="btn" onClick={() => inspectFromBenchmark(c)}>
                            Inspect
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
