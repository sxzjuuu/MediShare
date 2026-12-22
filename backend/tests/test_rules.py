from datetime import timedelta

import pytest

from app import audit, ocr, rules
from app.allocation import Demand, Supply, optimize
from app.research import CLOCK, CONFIG, allocation_bench, audit_bench, eligibility_bench


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("2028-02-29", ("2028-02-29", "DAY")),
        ("02/2028", ("2028-02-29", "MONTH")),
        ("FEB 2027", ("2027-02-28", "MONTH")),
        ("02/27", ("2027-02-28", "MONTH")),
        ("03/04/2028", (None, "AMBIGUOUS")),
        ("28/04/2028", ("2028-04-28", "DAY")),
        ("2027-02-29", (None, "INVALID")),
    ],
)
def test_date_parsing(printed, expected):
    assert ocr.normalize_date(printed) == expected


def test_candidates_retain_confidence_and_conflicts():
    fields = ocr.candidates(
        [("MEDICINE: Alpha Demo", 91), ("BATCH: A210", 62), ("EXP 01/2028 EXP 02/2028", 87)]
    )
    assert fields["name"]["confidence"] == 91
    assert fields["batch"]["state"] == "LOW_CONFIDENCE"
    assert fields["expiry"]["state"] == "CONFLICT"
    assert fields["expiry"]["value"] is None
    assert fields["manufacturer"]["state"] == "MISSING"


@pytest.mark.parametrize(
    ("days", "status"),
    [
        (-1, "EXPIRED"),
        (0, "CRITICAL"),
        (7, "CRITICAL"),
        (8, "EXPIRING_SOON"),
        (30, "EXPIRING_SOON"),
        (31, "MONITOR"),
        (90, "MONITOR"),
        (91, "HEALTHY"),
    ],
)
def test_expiry_boundaries(days, status):
    assert rules.band(CLOCK + timedelta(days=days), True, CLOCK, CONFIG) == (status, days)
    assert rules.band(CLOCK + timedelta(days=days), False, CLOCK, CONFIG) == ("UNKNOWN", None)


def test_rule_precedence_and_explanations():
    stock = rules.fixture(CLOCK)
    assert rules.evaluate(stock, "VERIFIED", CONFIG, CLOCK)["status"] == rules.PASS
    stock.recall = "UNKNOWN"
    assert rules.evaluate(stock, "VERIFIED", CONFIG, CLOCK)["missing"] == ["recall"]
    stock.package = "DAMAGED"
    assert rules.evaluate(stock, "VERIFIED", CONFIG, CLOCK)["status"] == rules.FAIL


def test_baselines_and_max_flow_reroute():
    stocks = [Supply(1, 5, 50, "a"), Supply(2, 5, 30, "b")]
    demands = [Demand(1, 5, 3, 4), Demand(2, 5, 1, 6)]
    pairs = {(1, 1), (2, 1), (2, 2)}
    assert optimize("FIFO", stocks, demands, pairs) == [(1, 1, 5), (2, 2, 5)]
    assert optimize("EEFO", stocks, demands, pairs) == [(2, 1, 5)]
    assert set(optimize("MEDISHARE", stocks, demands, pairs)) == {(1, 1, 5), (2, 2, 5)}
    assert optimize("MEDISHARE", stocks, demands, set()) == []


def test_audit_hash_covers_actor_payload_and_sequence():
    original = {"id": 1, "previous": audit.GENESIS, "actor_id": 9, "payload": {"b": 1, "a": 2}}
    original["digest"] = audit.digest(original)
    assert audit.verify([original])["valid"]
    assert (
        audit.digest({"payload": {"a": 2, "b": 1}, **{k: v for k, v in original.items() if k != "payload"}})
        == original["digest"]
    )
    for change in ({"actor_id": 4}, {"payload": {}}, {"id": 2}):
        assert not audit.verify([{**original, **change}])["valid"]


def test_research_outputs_measured_scenarios():
    n, results, raw, _ = allocation_bench()
    assert n == 20 and len(raw) == 60
    assert all(item["eligibility_violations"] == 0 for item in results.values())
    assert results["MEDISHARE"]["allocated"] >= results["FIFO"]["allocated"]
    assert eligibility_bench()[1]["false_pass"] == 0
    assert audit_bench()[1]["tamper_detection_pct"] == 100
