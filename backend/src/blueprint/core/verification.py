from __future__ import annotations

import math
from typing import Literal

from blueprint.core.contracts import BlueprintSpec, StrictModel
from blueprint.oracle import verify_blueprint
from blueprint.showcase_3d.oracle import Scene3D, verify_scene_3d

EvidenceQuality = Literal["exact", "measured", "estimated", "inferred", "missing"]
Verdict = Literal["PASS", "FAIL", "UNKNOWN"]

_SUFFICIENT_QUALITIES: frozenset[EvidenceQuality] = frozenset({"exact", "measured"})


class EvidenceItem(StrictModel):
    key: str
    value: float | tuple[float, ...] | None = None
    units: Literal["meters", "radians", "none"] = "meters"
    quality: EvidenceQuality
    source: str


class ConstraintSpec(StrictModel):
    constraint_id: str
    category: str
    required_evidence: tuple[str, ...] = ()
    params: dict[str, object] = {}


class SpatialClaim(StrictModel):
    claim_id: str
    claim_type: str
    subject_id: str
    subject_dimensions_m: dict[str, float]
    orientation_mode: Literal["fixed", "yaw_free", "full_6dof"] = "fixed"
    constraints: tuple[ConstraintSpec, ...]
    evidence: tuple[EvidenceItem, ...] = ()
    declared_scope: tuple[str, ...] = ()


class SubCheckResult(StrictModel):
    constraint_id: str
    category: str
    verdict: Verdict
    measured_value_m: float | None = None
    counterexample: str | None = None
    missing_or_weak_evidence: tuple[str, ...] = ()
    scope_limitation: str | None = None


class VerificationResult(StrictModel):
    claim_id: str
    verdict: Verdict
    sub_checks: tuple[SubCheckResult, ...]
    verified_constraints: tuple[str, ...]
    failed_constraints: tuple[str, ...]
    unverified_constraints: tuple[str, ...]
    counterexamples: tuple[str, ...]
    missing_or_weak_evidence: tuple[str, ...]
    model_limitations: tuple[str, ...]


class AIClaimAudit(StrictModel):
    claim_id: str
    oracle_verdict: Verdict
    ai_verdict: Literal["PASS", "FAIL", "UNAVAILABLE", "NOT_IN_REPLAY"]
    source: Literal["replay", "live", "error"]
    agrees_with_oracle: bool | None
    contradiction_type: Literal["none", "false_safe", "false_unsafe", "unverifiable"]


def _validate_evidence(
    claim: SpatialClaim,
) -> tuple[dict[str, EvidenceItem], list[str], list[str]]:
    """Index evidence and detect contradictions, non-finite values, or bad dimensions."""
    by_key: dict[str, EvidenceItem] = {}
    errors: list[str] = []
    limitations: list[str] = []

    for dim_k, dim_v in claim.subject_dimensions_m.items():
        if not math.isfinite(dim_v) or dim_v <= 0.0:
            errors.append(f"invalid_subject_dimension:{dim_k}")

    for item in claim.evidence:
        if isinstance(item.value, float) and not math.isfinite(item.value):
            errors.append(f"non_finite_evidence:{item.key}")
        if item.key in by_key:
            prev = by_key[item.key]
            if prev.value != item.value or prev.units != item.units:
                errors.append(f"contradictory_evidence:{item.key}")
        else:
            by_key[item.key] = item

    if claim.orientation_mode != "fixed":
        limitations.append(
            f"Unsupported orientation_mode={claim.orientation_mode}; only 'fixed' is verified."
        )

    return by_key, errors, limitations


def aggregate_verification_result(
    claim: SpatialClaim,
    sub_checks: tuple[SubCheckResult, ...],
) -> VerificationResult:
    """
    Aggregate sub-checks into PASS / FAIL / UNKNOWN under strict invariants:
    1. FAIL if any required constraint has a decisive counterexample.
    2. UNKNOWN if any required constraint is omitted, unresolved, out of scope, or lacks evidence.
    3. PASS iff every required constraint exists, passes, and has adequate finite evidence.
    """
    by_key, evidence_errors, scope_limitations = _validate_evidence(claim)
    checks_by_id = {c.constraint_id: c for c in sub_checks}

    verified: list[str] = []
    failed: list[str] = []
    unverified: list[str] = []
    counterexamples: list[str] = []
    missing_weak: list[str] = list(evidence_errors)
    limitations: list[str] = list(scope_limitations)
    normalized_checks: list[SubCheckResult] = []

    for req in claim.constraints:
        chk = checks_by_id.get(req.constraint_id)
        if chk is None:
            unverified.append(req.constraint_id)
            missing_weak.append(f"omitted_subcheck:{req.constraint_id}")
            normalized_checks.append(
                SubCheckResult(
                    constraint_id=req.constraint_id,
                    category=req.category,
                    verdict="UNKNOWN",
                    missing_or_weak_evidence=(f"omitted_subcheck:{req.constraint_id}",),
                )
            )
            continue

        # Check evidence sufficiency for required keys
        req_missing: list[str] = []
        for ek in req.required_evidence:
            ev = by_key.get(ek)
            if ev is None or ev.value is None or ev.quality not in _SUFFICIENT_QUALITIES:
                req_missing.append(ek)
        if req_missing or evidence_errors or scope_limitations:
            # Conservative safeguard: if checker tried to claim PASS without valid scope/evidence,
            # downgrade to UNKNOWN; preserve decisive FAIL counterexamples within scope.
            if chk.verdict == "FAIL" and not evidence_errors and not scope_limitations:
                failed.append(req.constraint_id)
                if chk.counterexample:
                    counterexamples.append(chk.counterexample)
                normalized_checks.append(chk)
            else:
                unverified.append(req.constraint_id)
                missing_weak.extend(req_missing)
                normalized_checks.append(
                    SubCheckResult(
                        constraint_id=req.constraint_id,
                        category=req.category,
                        verdict="UNKNOWN",
                        missing_or_weak_evidence=tuple(req_missing)
                        or chk.missing_or_weak_evidence,
                        scope_limitation=chk.scope_limitation
                        or (scope_limitations[0] if scope_limitations else None),
                    )
                )
            continue

        if chk.verdict == "FAIL":
            failed.append(req.constraint_id)
            if chk.counterexample:
                counterexamples.append(chk.counterexample)
        elif chk.verdict == "UNKNOWN":
            unverified.append(req.constraint_id)
            missing_weak.extend(chk.missing_or_weak_evidence)
            if chk.scope_limitation:
                limitations.append(chk.scope_limitation)
        else:
            verified.append(req.constraint_id)
        normalized_checks.append(chk)

    if failed:
        overall: Verdict = "FAIL"
    elif unverified or not claim.constraints:
        overall = "UNKNOWN"
    else:
        overall = "PASS"

    return VerificationResult(
        claim_id=claim.claim_id,
        verdict=overall,
        sub_checks=tuple(normalized_checks),
        verified_constraints=tuple(verified),
        failed_constraints=tuple(failed),
        unverified_constraints=tuple(unverified),
        counterexamples=tuple(counterexamples),
        missing_or_weak_evidence=tuple(dict.fromkeys(missing_weak)),
        model_limitations=tuple(dict.fromkeys(limitations)),
    )


def audit_ai_claim(
    result: VerificationResult,
    *,
    ai_verdict: Literal["PASS", "FAIL", "UNAVAILABLE", "NOT_IN_REPLAY"],
    source: Literal["replay", "live", "error"],
) -> AIClaimAudit:
    """Compare an external AI verdict against an independent VerificationResult."""
    if result.verdict == "UNKNOWN" or ai_verdict in ("UNAVAILABLE", "NOT_IN_REPLAY"):
        return AIClaimAudit(
            claim_id=result.claim_id,
            oracle_verdict=result.verdict,
            ai_verdict=ai_verdict,
            source=source,
            agrees_with_oracle=None,
            contradiction_type="unverifiable",
        )
    agrees = (ai_verdict == "PASS") == (result.verdict == "PASS")
    if agrees:
        ctype: Literal["none", "false_safe", "false_unsafe", "unverifiable"] = "none"
    elif ai_verdict == "PASS" and result.verdict == "FAIL":
        ctype = "false_safe"
    else:
        ctype = "false_unsafe"
    return AIClaimAudit(
        claim_id=result.claim_id,
        oracle_verdict=result.verdict,
        ai_verdict=ai_verdict,
        source=source,
        agrees_with_oracle=agrees,
        contradiction_type=ctype,
    )


def verify_2d_claim(
    spec: BlueprintSpec,
    *,
    orientation_mode: Literal["fixed", "yaw_free", "full_6dof"] = "fixed",
) -> VerificationResult:
    """Wrap existing 2D `verify_blueprint` without modifying its internals."""
    claim = SpatialClaim(
        claim_id=f"2d:{spec.case_id}",
        claim_type="traversal",
        subject_id="cart",
        subject_dimensions_m={"width": spec.cart_width_m},
        orientation_mode=orientation_mode,
        constraints=(
            ConstraintSpec(
                constraint_id="floor_route",
                category="clearance.floor",
                required_evidence=("cart.width_m", "floor.geometry"),
            ),
        ),
        evidence=(
            EvidenceItem(
                key="cart.width_m", value=spec.cart_width_m, quality="exact", source="2d_spec"
            ),
            EvidenceItem(
                key="floor.geometry",
                value=(spec.width_m, spec.height_m),
                quality="exact",
                source="2d_spec",
            ),
        ),
        declared_scope=("planar_2d", "fixed_orientation", "circular_swept_footprint"),
    )
    oracle = verify_blueprint(spec)
    chk = SubCheckResult(
        constraint_id="floor_route",
        category="clearance.floor",
        verdict="PASS" if oracle.passed else "FAIL",
        measured_value_m=oracle.min_obstacle_clearance_m,
        counterexample=None if oracle.passed else oracle.reason,
    )
    return aggregate_verification_result(claim, (chk,))


def verify_3d_claim(
    scene: Scene3D,
    *,
    overhead_quality: EvidenceQuality = "exact",
    orientation_mode: Literal["fixed", "yaw_free", "full_6dof"] = "fixed",
) -> VerificationResult:
    """Wrap existing 3D `verify_scene_3d` without modifying its internals."""
    beam_z = next((b.z_min for b in scene.boxes if b.is_overhead), None)
    claim = SpatialClaim(
        claim_id=f"3d:{scene.case_id}",
        claim_type="traversal",
        subject_id="robot",
        subject_dimensions_m={"width": scene.robot_width, "height": scene.robot_height},
        orientation_mode=orientation_mode,
        constraints=(
            ConstraintSpec(
                constraint_id="floor_route",
                category="clearance.floor",
                required_evidence=("robot.width_m", "floor.geometry"),
            ),
            ConstraintSpec(
                constraint_id="overhead_clearance",
                category="clearance.overhead",
                required_evidence=("robot.height_m", "beam.z_min_m"),
            ),
        ),
        evidence=(
            EvidenceItem(
                key="robot.width_m", value=scene.robot_width, quality="exact", source="3d_scene"
            ),
            EvidenceItem(
                key="robot.height_m", value=scene.robot_height, quality="exact", source="3d_scene"
            ),
            EvidenceItem(
                key="floor.geometry",
                value=(scene.room_w, scene.room_d),
                quality="exact",
                source="3d_scene",
            ),
            EvidenceItem(
                key="beam.z_min_m",
                value=beam_z,
                quality="missing" if beam_z is None else overhead_quality,
                source="3d_scene",
            ),
        ),
        declared_scope=(
            "planar_2d_path",
            "fixed_orientation",
            "circular_swept_footprint",
            "axis_aligned_boxes",
        ),
    )
    oracle = verify_scene_3d(scene)
    floor_chk = SubCheckResult(
        constraint_id="floor_route",
        category="clearance.floor",
        verdict="PASS" if oracle.floor_2d_passed else "FAIL",
        counterexample=None if oracle.floor_2d_passed else oracle.reason,
    )
    overhead_chk = SubCheckResult(
        constraint_id="overhead_clearance",
        category="clearance.overhead",
        verdict="PASS" if oracle.volumetric_3d_passed else "FAIL",
        measured_value_m=(
            -oracle.vertical_penetration_m
            if oracle.vertical_penetration_m > 0
            else oracle.min_vertical_clearance_m
        ),
        counterexample=(
            None
            if oracle.volumetric_3d_passed
            else f"{oracle.vertical_penetration_m:.2f}m vertical collision"
        ),
    )
    return aggregate_verification_result(claim, (floor_chk, overhead_chk))
