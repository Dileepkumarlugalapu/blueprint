export type RenderMode = "callout" | "grid_only";
export type ProviderMode = "replay" | "live";
export type CaseKind = "valid" | "invalid";

export interface BlueprintSpec {
  case_id: string;
  seed: number;
  archetype: string;
  width_m: number;
  height_m: number;
  cart_width_m: number;
  expected_pass: boolean;
  violation_note: string;
}

export interface OracleResult {
  passed: boolean;
  path: [number, number][];
  swept_collision_area: number;
  min_obstacle_clearance_m: number;
  reason: string;
}

export interface CaseEvaluation {
  seed: number;
  archetype: string;
  kind: CaseKind;
  mode: RenderMode;
  expected_pass: boolean;
  ocr_ok: boolean;
  vlm_verdict: string;
  vlm_ok: boolean;
  repeat_verdict: string | null;
  failure_class: string;
  source: "live" | "cache" | "replay" | "error";
  reason: string | null;
}

export interface EvaluateResponse {
  spec: BlueprintSpec;
  oracle: OracleResult;
  evaluation: CaseEvaluation;
  image_b64: string;
  overlay_b64: string;
}

export interface MutateResponse {
  spec: BlueprintSpec;
  oracle: OracleResult;
  image_b64: string;
  overlay_b64: string;
}

export interface BenchmarkSummary {
  total_cases: number;
  ocr_accuracy: number;
  reach_accuracy: number;
  pair_consistency: number;
  api_errors: number;
  failure_counts: Record<string, number>;
  cases: CaseEvaluation[];
}

export type Showcase3DCondition = "C_2d_only" | "B_unlabeled_3d" | "A_labeled_3d";

export interface Showcase3DOracle {
  floor_2d_passed: boolean;
  volumetric_3d_passed: boolean;
  vertical_penetration_m: number;
  min_vertical_clearance_m: number;
  colliding_ids: string[];
  reason: string;
  model_scope: string;
}

export interface Showcase3DEvalResult {
  verdict: string;
  reason: string;
  source: "replay" | "live" | "error";
  condition: string;
}

export interface Showcase3DResponse {
  case_id: string;
  seed: number;
  robot_width_m: number;
  robot_height_m: number;
  aisle_width_m: number;
  beam_z_min_m: number;
  oracle: Showcase3DOracle;
  evaluation: Showcase3DEvalResult;
  image_2d_b64: string;
  image_3d_dual_b64: string;
  image_vlm_input_b64: string;
}
