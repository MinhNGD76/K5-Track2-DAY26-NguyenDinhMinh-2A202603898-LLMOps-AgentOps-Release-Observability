"""Test biên của riêng tôi cho CP2–CP4 (digest, gate, release)."""

import pytest

from lab.bundle import compute_digest
from lab.gate import decide
from test_public import BUNDLE, _run


def test_digest_ignores_key_order_even_nested():
    shuffled = {"tools": BUNDLE["tools"], "prompt": BUNDLE["prompt"], "name": "khác",
                "params": {"max_tokens": 256, "temperature": 0.2}, "model": BUNDLE["model"]}
    assert compute_digest(shuffled) == compute_digest(BUNDLE)


@pytest.mark.parametrize("field,value", [("model", "logix-pro"), ("prompt", "khác"), ("tools", [])])
def test_digest_changes_for_each_pinned_field(field, value):
    assert compute_digest({**BUNDLE, field: value}) != compute_digest(BUNDLE)


def test_gate_small_drop_above_absolute_floor_still_fails(policy, metrics):
    g = decide(metrics(score=0.80), metrics(score=0.77), policy)  # tụt 3 điểm > 2 điểm cho phép
    assert g["decision"] == "FAIL" and [c["name"] for c in g["checks"] if not c["ok"]] == ["score_drop"]


def test_gate_boundary_values_pass(policy, metrics):
    g = decide(metrics(), metrics(n=15, judge_coverage=0.9, score=0.78, p95_latency_ms=1300.0, cost_per_item_usd=0.0002), policy)
    assert g["decision"] == "PASS"


@pytest.mark.parametrize("side", ["baseline", "candidate"])
def test_gate_inconclusive_beats_fail(policy, metrics, side):
    bad = metrics(judge_coverage=0.5, tool_error_rate=0.5)
    a, b = (bad, metrics()) if side == "baseline" else (metrics(), bad)
    assert decide(a, b, policy)["decision"] == "INCONCLUSIVE"


def test_gate_missing_metric_and_zero_baseline(policy, metrics):
    assert decide(metrics(), metrics(score=None), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(p95_latency_ms=0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(cost_per_item_usd=0), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_gate_reports_all_failed_checks(policy, metrics):
    g = decide(metrics(), metrics(json_valid_rate=0.5, tool_error_rate=0.5, cost_per_item_usd=0.001), policy)
    assert len(g["checks"]) == 5 and len(g["reasons"]) == 3


def test_release_inconclusive_pauses(tmp_path, policy):
    reg, rec = _run(tmp_path, policy, "INCONCLUSIVE")
    assert rec["action"] == "paused" and reg.labels["production"] == 1


def test_release_valid_override_promotes_and_is_logged(tmp_path, policy):
    ov = {"name": "emergency-promotion-v1", "reason": "sales ép", "ticket": "INC-1"}
    reg, rec = _run(tmp_path, policy, "FAIL", override=ov)
    assert rec["action"] == "override-promoted" and rec["override"] == ov and rec["production_version_after"] == 2


@pytest.mark.parametrize("ov", [{"name": "tự-chế", "reason": "x", "ticket": "INC-1"},
                                {"name": "emergency-promotion-v1", "reason": "  ", "ticket": "INC-1"},
                                {"name": "emergency-promotion-v1", "reason": "x", "ticket": None}])
def test_release_invalid_override_has_no_side_effects(tmp_path, policy, ov):
    with pytest.raises(ValueError):
        _run(tmp_path, policy, "INCONCLUSIVE", override=ov)
    assert not (tmp_path / "audit.jsonl").exists()


def test_psi_identical_is_zero_and_missing_category_is_finite():
    from lab.drift import psi

    e = {"a": 0.5, "b": 0.5}
    assert psi(e, e) == 0
    assert psi(e, {"a": 1.0}) > 0.2  # category thiếu coi như 0 rồi áp eps, không chia cho 0
