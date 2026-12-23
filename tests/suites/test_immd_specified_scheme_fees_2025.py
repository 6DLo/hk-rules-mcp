"""Cap. 115A Sch. 2, L.N. 9/2019, 33/2025, 141/2025 and ImmD Tables 1–3."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_immd_scheme_fees_eval"
FILE = "immd_specified_scheme_fees_2025.json"
SCHEMES = ("ttps", "gep", "asmtp", "qmas", "iang", "assg", "new_cies", "cies", "techtas", "vpas")
BASE = dict(scheme="ttps", application_type="ordinary_visa", submission_date="2025-02-27", outcome="approved")
FIXED = dict(BASE, fixed_period=180, fixed_unit="days")
DATES = dict(BASE, payment_date="2025-03-01", last_stay_date="2025-03-31")
EXTENSION = dict(DATES, application_type="extension", original_last_stay_date="2025-03-01")


def test_fact_pin_and_vectors() -> None:
    raw = (ROOT / "facts" / FILE).read_bytes()
    facts = json.loads(raw)
    pin = json.loads((ROOT / "facts/pins" / FILE).read_text())
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["upstream_url"] == facts["upstream_url"]
    assert facts["specified_schemes"] == list(SCHEMES)
    assert "covered_until" not in facts
    vectors = json.loads((ROOT / "vectors/suites" / FILE).read_text())["vectors"]
    assert len(vectors) >= 3
    for v in vectors:
        assert v["tool"] == TOOL
        r = execute_tool(TOOL, v["input"])
        assert r["fact_provenance"] == [pin]
        assert r["verification_tier"] in {"tier1_official_vectors", "tier3_lean4_proved"}
        assert bool(r["lean_theorems"]) is (r["verification_tier"] == "tier3_lean4_proved")
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


@pytest.mark.parametrize("scheme", SCHEMES)
def test_table1_application_cutoff_and_table2_family_totals(scheme: str) -> None:
    same_day = dict(BASE, scheme=scheme, submission_date="2025-02-26", payment_date="2025-02-26")
    for time in ("00:00", "10:59"):
        before = execute_tool(TOOL, dict(same_day, submission_time_hkt=time))
        assert before["specified_scheme_application"] is False
        assert before["total_fee_cents"] == 23_000
    for time in ("11:00", "11:01", "23:59"):
        for d in (0, 1, 2, 5):
            case = dict(same_day, submission_time_hkt=time, fixed_period=181, fixed_unit="days", dependants=d)
            r = execute_tool(TOOL, case)
            assert r["specified_scheme_application"] is True
            assert r["verification_tier"] == "tier3_lean4_proved"
            assert r["applicant_count"] == d + 1
            assert r["total_application_fee_cents"] == 60_000 * (1 + d)
            assert r["total_issuance_fee_cents"] == 130_000 * (1 + d)
            assert r["total_fee_cents"] == 190_000 * (1 + d)


@pytest.mark.parametrize("scheme", ("cies", "new_cies"))
@pytest.mark.parametrize("kind", ("cies_unconditional_stay", "cies_visit_visa"))
def test_table1_note2_cies_exclusions(scheme: str, kind: str) -> None:
    case = dict(BASE, scheme=scheme, application_type=kind, submission_date="2025-09-08", payment_date="2025-09-09")
    r = execute_tool(TOOL, case)
    assert not r["specified_scheme_application"]
    assert r["total_application_fee_cents"] == 0
    assert r["total_fee_cents"] == 33_000
    assert "stale_weight_warning" not in r


@pytest.mark.parametrize("outcome", ("refused", "withdrawn", "cancelled"))
def test_no_issuance_and_no_application_fee_refund(outcome: str) -> None:
    for scheme, application in (("qmas", 60_000), ("other", 0)):
        for d in range(5):
            r = execute_tool(TOOL, dict(BASE, outcome=outcome, scheme=scheme, dependants=d))
            assert r["application_fee_per_person_cents"] == application
            assert r["total_issuance_fee_cents"] == 0
            assert r["total_fee_cents"] == application * (d + 1)
            assert "relevant_period_days" not in r
            assert "stale_weight_warning" not in r


@pytest.mark.parametrize("kind", ("ordinary_visa", "single_entry_permit", "extension", "change_conditions", "change_and_extend"))
def test_other_fee_history_and_transition_warning(kind: str) -> None:
    for scheme, filed, paid, fee, uncertain in (
        ("other", "2019-03-25", "2019-03-25", 23_000, False),
        ("other", "2025-09-07", "2025-09-07", 23_000, False),
        ("other", "2025-09-07", "2025-09-08", 33_000, True),
        ("other", "2025-09-08", "2025-09-08", 33_000, False),
        ("other", "2025-09-09", "2025-09-09", 33_000, False),
        ("gep", "2025-02-25", "2025-09-07", 23_000, False),
        ("gep", "2025-02-25", "2025-09-08", 33_000, True),
    ):
        case = dict(BASE, scheme=scheme, application_type=kind, submission_date=filed, payment_date=paid, dependants=2)
        r = execute_tool(TOOL, case)
        assert r["application_fee_per_person_cents"] == 0
        assert r["issuance_fee_per_person_cents"] == fee
        assert r["total_fee_cents"] == fee * 3
        assert r["verification_tier"] == ("tier1_official_vectors" if uncertain else "tier3_lean4_proved")
        assert ("stale_weight_warning" in r) is uncertain
        if uncertain:
            assert "payment date" in r["stale_weight_warning"] and "2025-09-08" in r["stale_weight_warning"]


def test_flat_fee_revision_does_not_change_specified_fees() -> None:
    for day in ("2025-09-07", "2025-09-08", "2025-09-09"):
        r = execute_tool(TOOL, dict(BASE, payment_date=day, last_stay_date=day))
        assert r["total_fee_cents"] == 120_000
        assert r["verification_tier"] == "tier3_lean4_proved"
        assert "stale_weight_warning" not in r


@pytest.mark.parametrize("kind", ("ordinary_visa", "single_entry_permit"))
def test_fixed_days_weeks_and_calendar_months(kind: str) -> None:
    for unit, values in (("months", (1, 5, 6, 7, 24, 36)), ("weeks", (2, 25, 26)), ("days", range(1, 367))):
        previous = 0
        for n in values:
            r = execute_tool(TOOL, dict(BASE, application_type=kind, fixed_period=n, fixed_unit=unit))
            expected = 60_000 if n <= {"months": 5, "weeks": 25, "days": 180}[unit] else 130_000
            assert r["issuance_fee_per_person_cents"] == expected >= previous
            assert r["total_fee_cents"] == 60_000 + expected
            assert r["period_basis"] == "fixed"
            if unit == "months":
                assert r["relevant_period_months"] == n and "relevant_period_days" not in r
            else:
                assert r["relevant_period_days"] == (7 * n if unit == "weeks" else n)
            previous = expected


@pytest.mark.parametrize("kind", ("ordinary_visa", "single_entry_permit", "change_conditions", "change_and_extend"))
def test_table3_payment_based_periods_and_note6(kind: str) -> None:
    for start in (dt.date(2025, 3, 1), dt.date(2027, 12, 31)):
        for days in (0, 1, 30, 179, 180, 181, 365):
            last = start + dt.timedelta(days=days)
            case = dict(BASE, application_type=kind, payment_date=start.isoformat(), last_stay_date=last.isoformat())
            if kind == "change_and_extend":
                case["original_last_stay_date"] = (last - dt.timedelta(days=1)).isoformat()
            r = execute_tool(TOOL, case)
            assert r["period_basis"] == "payment"
            assert r["relevant_period_days"] == (days or 1)
            assert r["issuance_fee_per_person_cents"] == (60_000 if days <= 180 else 130_000)


def test_pure_extension_ignores_payment_date_including_last_day() -> None:
    for days in (1, 30, 179, 180, 181, 366):
        last = (dt.date(2025, 3, 1) + dt.timedelta(days=days)).isoformat()
        for paid in ("2025-02-28", "2025-03-01", last):
            r = execute_tool(TOOL, dict(EXTENSION, payment_date=paid, last_stay_date=last))
            assert r["period_basis"] == "original_expiry"
            assert r["relevant_period_days"] == days
            assert r["issuance_fee_per_person_cents"] == (60_000 if days <= 180 else 130_000)


@pytest.fixture
def client():
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    try:
        with TestClient(app) as http:
            yield http
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_statutes_discovery_and_receipt(client: TestClient) -> None:
    manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
    assert TOOL in manifest["tools"]
    for name, date in {
        "immd_other_visa_fee_230": "2019-03-25",
        "immd_specified_scheme_fees": "2025-02-26",
        "immd_other_visa_fee_330": "2025-09-08",
    }.items():
        assert manifest["active_statutory_cutoffs"][name] == date
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    for pack in ("statutes", "funds", "securities", "accounting"):
        result = client.post(f"/mcp?packs={pack}", json=rpc).json()["result"]
        schemas = {t["name"]: t["inputSchema"] for t in result["tools"]}
        assert (TOOL in schemas) is (pack == "statutes")
        if pack == "statutes":
            assert schemas[TOOL]["additionalProperties"] is False
            assert set(schemas[TOOL]["properties"]["scheme"]["enum"]) == {*SCHEMES, "other"}
    args = dict(DATES, dependants=2)
    call = dict(rpc, method="tools/call", params={"name": TOOL, "arguments": args})
    r = client.post("/mcp?packs=statutes", json=call).json()["result"]["structuredContent"]
    assert r["total_fee_cents"] == 360_000
    assert r["relevant_period_days"] == 30
    assert r["verification_tier"] == "tier3_lean4_proved"
    assert client.post(f"/v1/eval/{TOOL}", json=args).json() == r


def test_http_422_invalid_values_and_combinations(client: TestClient) -> None:
    def reject(case: dict) -> None:
        response = client.post(f"/v1/eval/{TOOL}", json=case)
        assert response.status_code == 422, (case, response.text)

    for field in BASE:
        reject({k: v for k, v in FIXED.items() if k != field})
    for field in {*FIXED, *EXTENSION, "dependants", "submission_time_hkt"}:
        reject({**FIXED, field: None})
    for field in ("fixed_period", "dependants"):
        for bad in (True, False, 1.0, 1.5, -1, 10**15 + 1, "1", [], {}):
            reject({**FIXED, field: bad})
    cutoff = dict(FIXED, submission_date="2025-02-26")
    reject(cutoff)
    for bad in ("", "24:00", "11:60", "1:00", "11:00:00", " 11:00", "11:00\n", "１１:００", 1100, False):
        reject(dict(cutoff, submission_time_hkt=bad))
    for field in ("submission_date", "payment_date", "last_stay_date", "original_last_stay_date"):
        for bad in ("2025-02-29", "2025-3-01", "2025-03-01 ", "2025-13-01", 20250301, True):
            reject({**EXTENSION, field: bad})
    for case in (
        dict(FIXED, unexpected=1),
        dict(FIXED, scheme="unknown"),
        dict(FIXED, outcome="pending"),
        dict(FIXED, submission_date="2019-03-24"),
        dict(FIXED, fixed_period=0),
        dict(FIXED, fixed_unit="hours"),
        dict(FIXED, last_stay_date="2025-05-01"),
        dict(FIXED, original_last_stay_date="2025-03-01"),
        dict(FIXED, application_type="change_conditions"),
        dict(FIXED, application_type="transit_visa"),
        dict(FIXED, application_type="multiple_entry_permit"),
        dict(BASE, fixed_period=1),
        dict(BASE, fixed_unit="days"),
        dict(BASE, last_stay_date="2025-03-01"),
        dict(BASE, payment_date="2025-03-01"),
        dict(BASE, scheme="other"),
        dict(BASE, scheme="other", payment_date="2025-02-24"),
        dict(BASE, application_type="cies_visit_visa", payment_date="2025-03-01"),
        dict(BASE, application_type="cies_unconditional_stay", outcome="refused"),
        dict(DATES, scheme="other"),
        dict(DATES, payment_date="2025-02-26"),
        dict(DATES, payment_date="2025-04-01"),
        dict(DATES, application_type="extension"),
        dict(DATES, original_last_stay_date="2025-03-01"),
        dict(EXTENSION, payment_date="2025-04-01"),
        dict(EXTENSION, application_type="change_conditions"),
        dict(EXTENSION, original_last_stay_date="2025-03-31"),
        dict(EXTENSION, original_last_stay_date="2025-04-01"),
        dict(EXTENSION, application_type="change_and_extend", original_last_stay_date="2025-03-31"),
        dict(EXTENSION, application_type="change_and_extend", original_last_stay_date="2025-04-01"),
        dict(BASE, outcome="refused", payment_date="2025-03-01"),
        dict(FIXED, outcome="withdrawn"),
        dict(BASE, outcome="cancelled", last_stay_date="2025-03-01"),
    ):
        reject(case)


def test_dependants_limit() -> None:
    # 101 applicants at HK$600 + HK$1,300 each.
    args = dict(BASE, submission_date="2025-03-01", fixed_period=6, fixed_unit="months")
    assert execute_tool(TOOL, dict(args, dependants=100))["total_fee_cents"] == 19_190_000
    with pytest.raises(ValueError, match="dependants"):
        execute_tool(TOOL, dict(args, dependants=101))
