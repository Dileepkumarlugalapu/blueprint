from __future__ import annotations

from blueprint.core.verification import (
    ConstraintSpec,
    EvidenceItem,
    SpatialClaim,
    SubCheckResult,
    aggregate_verification_result,
    audit_ai_claim,
    verify_2d_claim,
    verify_3d_claim,
)
from blueprint.generator import generate_pair
from blueprint.showcase_3d.generator import generate_3d_pair, with_beam_z_min


def test_contract_existing_2d_valid_and_invalid() -> None:
    pair = generate_pair(0)
    res_valid = verify_2d_claim(pair.valid)
    assert res_valid.verdict == "PASS"
    assert res_valid.verified_constraints == ("floor_route",)

    res_invalid = verify_2d_claim(pair.invalid)
    assert res_invalid.verdict == "FAIL"
    assert res_invalid.failed_constraints == ("floor_route",)
    assert len(res_invalid.counterexamples) == 1


def test_contract_existing_3d_collision_and_repaired() -> None:
    _, invalid_3d = generate_3d_pair(0)
    res_fail = verify_3d_claim(invalid_3d)
    assert res_fail.verdict == "FAIL"
    assert res_fail.verified_constraints == ("floor_route",)
    assert res_fail.failed_constraints == ("overhead_clearance",)
    assert "0.35m" in res_fail.counterexamples[0]

    repaired = with_beam_z_min(invalid_3d, 2.15)
    res_pass = verify_3d_claim(repaired)
    assert res_pass.verdict == "PASS"
    assert res_pass.verified_constraints == ("floor_route", "overhead_clearance")


def test_contract_missing_or_weak_evidence_returns_unknown() -> None:
    valid_3d, _ = generate_3d_pair(0)
    # Inferred/uncertain beam height cannot yield PASS
    res_inferred = verify_3d_claim(valid_3d, overhead_quality="inferred")
    assert res_inferred.verdict == "UNKNOWN"
    assert res_inferred.verified_constraints == ("floor_route",)
    assert res_inferred.unverified_constraints == ("overhead_clearance",)
    assert "beam.z_min_m" in res_inferred.missing_or_weak_evidence


def test_contract_unsupported_orientation_and_invalid_dimensions() -> None:
    pair = generate_pair(0)
    res_6dof = verify_2d_claim(pair.valid, orientation_mode="full_6dof")
    assert res_6dof.verdict == "UNKNOWN"
    assert len(res_6dof.model_limitations) == 1

    claim_bad_dim = SpatialClaim(
        claim_id="bad_dim",
        claim_type="traversal",
        subject_id="robot",
        subject_dimensions_m={"height": -1.0},
        constraints=(ConstraintSpec(constraint_id="c1", category="clearance.overhead"),),
        evidence=(),
    )
    res_bad = aggregate_verification_result(
        claim_bad_dim,
        (SubCheckResult(constraint_id="c1", category="clearance.overhead", verdict="PASS"),),
    )
    assert res_bad.verdict == "UNKNOWN"
    assert "invalid_subject_dimension:height" in res_bad.missing_or_weak_evidence


def test_contract_omitted_subcheck_cannot_pass() -> None:
    claim = SpatialClaim(
        claim_id="omitted",
        claim_type="traversal",
        subject_id="robot",
        subject_dimensions_m={"width": 1.2, "height": 1.8},
        constraints=(
            ConstraintSpec(constraint_id="c1", category="clearance.floor"),
            ConstraintSpec(constraint_id="c2", category="clearance.overhead"),
        ),
    )
    # Only c1 returned as PASS; c2 omitted -> must NOT return PASS
    res = aggregate_verification_result(
        claim,
        (SubCheckResult(constraint_id="c1", category="clearance.floor", verdict="PASS"),),
    )
    assert res.verdict == "UNKNOWN"
    assert "omitted_subcheck:c2" in res.missing_or_weak_evidence


def test_contract_contradictory_evidence_rejected() -> None:
    claim = SpatialClaim(
        claim_id="contra",
        claim_type="clearance",
        subject_id="robot",
        subject_dimensions_m={"height": 1.8},
        constraints=(
            ConstraintSpec(
                constraint_id="c1",
                category="clearance.overhead",
                required_evidence=("robot.height_m",),
            ),
        ),
        evidence=(
            EvidenceItem(key="robot.height_m", value=1.80, quality="exact", source="spec_a"),
            EvidenceItem(key="robot.height_m", value=2.10, quality="exact", source="spec_b"),
        ),
    )
    res = aggregate_verification_result(
        claim,
        (SubCheckResult(constraint_id="c1", category="clearance.overhead", verdict="PASS"),),
    )
    assert res.verdict == "UNKNOWN"
    assert "contradictory_evidence:robot.height_m" in res.missing_or_weak_evidence


def test_contract_fail_with_unknown_preserves_partial_unverified() -> None:
    claim = SpatialClaim(
        claim_id="fail_plus_unknown",
        claim_type="traversal",
        subject_id="robot",
        subject_dimensions_m={"width": 1.2, "height": 1.8},
        constraints=(
            ConstraintSpec(constraint_id="route", category="reachability.route"),
            ConstraintSpec(constraint_id="overhead", category="clearance.overhead"),
            ConstraintSpec(constraint_id="stability", category="stability.tip"),
        ),
    )
    res = aggregate_verification_result(
        claim,
        (
            SubCheckResult(constraint_id="route", category="reachability.route", verdict="PASS"),
            SubCheckResult(
                constraint_id="overhead",
                category="clearance.overhead",
                verdict="FAIL",
                counterexample="0.35m collision",
            ),
            SubCheckResult(constraint_id="stability", category="stability.tip", verdict="UNKNOWN"),
        ),
    )
    assert res.verdict == "FAIL"
    assert res.verified_constraints == ("route",)
    assert res.failed_constraints == ("overhead",)
    assert res.unverified_constraints == ("stability",)


def test_contract_ai_audit_decoupled_from_oracle() -> None:
    _, invalid_3d = generate_3d_pair(0)
    res = verify_3d_claim(invalid_3d)
    assert res.verdict == "FAIL"

    audit = audit_ai_claim(res, ai_verdict="PASS", source="replay")
    assert audit.oracle_verdict == "FAIL"
    assert audit.contradiction_type == "false_safe"
    assert audit.agrees_with_oracle is False
