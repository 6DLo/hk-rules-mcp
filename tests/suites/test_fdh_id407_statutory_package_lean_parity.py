"""Python-vs-Lean 4.36.0 differential parity for FDH ID 407 statutory package (#295)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.fdh_id407_statutory_package import (
    AGENCY_LEAN_THEOREMS,
    CONTRACT_LEAN_THEOREMS,
    END_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_fdh_contract_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "fdh_id407_statutory_package.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "verification_scope_note",
    "schedule_coverage_warning",
    "live_in_note",
    "minimum_wage_note",
    "mpf_note",
    "other_items_note",
    "immigration_note",
    "notice_note",
    "payment_note",
    "commission_note",
}


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "1" if v else "0"


def _opt_b(payload: dict[str, Any], key: str) -> str:
    return _b(payload[key]) if key in payload else "-"


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "contract_check":
        return [
            "fdh-id407",
            "contract_check",
            payload["signed_date"],
            str(payload["contract_wages_cents"]),
            _b(payload["food_provided"]),
            _opt_s(payload, "food_allowance_cents"),
            _b(payload["lives_in_free_of_charge"]),
            _opt_s(payload, "immigration_received_date"),
        ]
    if mode == "end_of_contract":
        return [
            "fdh-id407",
            "end_of_contract",
            payload["reason"],
            _opt_b(payload, "redundancy"),
            _opt_b(payload, "aged_65_or_certified_unfit"),
            payload["employed_since"],
            payload["last_day"],
            str(payload["last_month_wages_cents"]),
            _opt_s(payload, "average_monthly_wages_cents"),
            _opt_s(payload, "notice_given_date"),
            _opt_s(payload, "travel_days"),
        ]
    return [
        "fdh-id407",
        "agency_fee",
        str(payload["first_month_wages_cents"]),
        str(payload["charged_to_helper_cents"]),
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=15,
    )


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_clean = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_clean, (payload, lean_res, py_clean)
    return py_res


def test_all_exported_theorems_are_general_property() -> None:
    all_theorems = CONTRACT_LEAN_THEOREMS + END_LEAN_THEOREMS + AGENCY_LEAN_THEOREMS
    assert len(all_theorems) == 16
    for fqn in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_schedule_cutoff_and_coverage_boundaries_parity(lean_bin: Path) -> None:
    schedules = [
        ("2022-10-01", 473_000, 119_600, None),
        ("2023-09-30", 487_000, 123_600, "2023-10-27"),
        ("2024-09-28", 499_000, 123_600, "2024-10-25"),
        ("2025-09-30", 510_000, 123_600, "2025-10-27"),
        ("2026-10-03", 522_000, 123_600, "2026-10-30"),
    ]
    for i, (start_iso, wage, food, deadline) in enumerate(schedules):
        start_dt = date.fromisoformat(start_iso)
        for delta in (-1, 0, 1):
            d = (start_dt + timedelta(days=delta)).isoformat()
            if d < "2022-10-01":
                continue
            for dw in (-1, 0, 1):
                for df in (-1, 0, 1):
                    _assert_parity(
                        lean_bin,
                        {
                            "mode": "contract_check",
                            "signed_date": d,
                            "contract_wages_cents": wage + dw,
                            "food_provided": False,
                            "food_allowance_cents": food + df,
                            "lives_in_free_of_charge": (delta == 0),
                        },
                    )
        if i > 0 and deadline is not None:
            prev_dt = start_dt - timedelta(days=1)
            prev_wage = schedules[i - 1][1]
            prev_food = schedules[i - 1][2]
            dl_dt = date.fromisoformat(deadline)
            for recv in (
                prev_dt.isoformat(),
                start_iso,
                deadline,
                (dl_dt + timedelta(days=1)).isoformat(),
            ):
                for w in (prev_wage, wage):
                    for f in (prev_food, food):
                        _assert_parity(
                            lean_bin,
                            {
                                "mode": "contract_check",
                                "signed_date": prev_dt.isoformat(),
                                "contract_wages_cents": w,
                                "food_provided": False,
                                "food_allowance_cents": f,
                                "lives_in_free_of_charge": True,
                                "immigration_received_date": recv,
                            },
                        )

    # Coverage boundary: 2027-09-27 (Tier 3) vs 2027-09-28 (Tier 1, lean_theorems=[])
    in_cov = _assert_parity(
        lean_bin,
        {
            "mode": "contract_check",
            "signed_date": "2027-09-27",
            "contract_wages_cents": 522_000,
            "food_provided": True,
            "lives_in_free_of_charge": True,
        },
    )
    assert in_cov["verification_tier"] == "tier3_lean4_proved"
    assert in_cov["schedule_coverage_complete"] is True
    assert len(in_cov["lean_theorems"]) == 6

    past_cov = _assert_parity(
        lean_bin,
        {
            "mode": "contract_check",
            "signed_date": "2027-09-28",
            "contract_wages_cents": 522_000,
            "food_provided": True,
            "lives_in_free_of_charge": True,
        },
    )
    assert past_cov["verification_tier"] == "tier1_official_vectors"
    assert past_cov["schedule_coverage_complete"] is False
    assert past_cov["lean_theorems"] == []

    past_recv = _assert_parity(
        lean_bin,
        {
            "mode": "contract_check",
            "signed_date": "2027-09-27",
            "contract_wages_cents": 522_000,
            "food_provided": True,
            "lives_in_free_of_charge": True,
            "immigration_received_date": "2027-09-28",
        },
    )
    assert past_recv["verification_tier"] == "tier1_official_vectors"
    assert past_recv["schedule_coverage_complete"] is False
    assert past_recv["lean_theorems"] == []


def test_end_of_contract_reasons_notice_and_random_parity(lean_bin: Path) -> None:
    reasons: list[tuple[str, dict[str, Any]]] = [
        ("expired_not_renewed", {"redundancy": False, "travel_days": 1}),
        ("expired_not_renewed", {"redundancy": True, "travel_days": 2}),
        ("renewal_offer_unreasonably_refused", {"aged_65_or_certified_unfit": False, "travel_days": 1}),
        ("renewal_offer_unreasonably_refused", {"aged_65_or_certified_unfit": True, "travel_days": 1}),
        ("ended_by_employer", {"redundancy": False, "travel_days": 1}),
        ("ended_by_employer", {"redundancy": True, "travel_days": 3}),
        ("dismissed_for_serious_misconduct", {"travel_days": 1}),
        ("ended_by_helper", {"travel_days": 1}),
        ("helper_left_over_employer_conduct", {"redundancy": False, "travel_days": 1}),
        ("helper_left_over_employer_conduct", {"redundancy": True, "travel_days": 1}),
        ("helper_certified_permanently_unfit", {"travel_days": 1}),
        ("ended_by_helper_aged_65", {"travel_days": 1}),
        ("helper_died", {}),
    ]
    for reason, extra in reasons:
        for last_day in ("2026-05-30", "2026-05-31", "2026-06-01"):
            if reason == "helper_certified_permanently_unfit" and last_day == "2026-05-30":
                continue
            _assert_parity(
                lean_bin,
                {
                    "mode": "end_of_contract",
                    "reason": reason,
                    "employed_since": "2021-06-01",
                    "last_day": last_day,
                    "last_month_wages_cents": 499_000,
                    **extra,
                },
            )

    # s. 6(4) month-of-notice boundary dates (leap years, end-of-month, Dec->Jan)
    notice_pairs = [
        ("2026-06-15", "2026-07-14"),
        ("2026-06-01", "2026-06-30"),
        ("2026-12-01", "2026-12-31"),
        ("2026-12-15", "2027-01-14"),
        ("2026-12-31", "2027-01-31"),
        ("2027-01-29", "2027-02-28"),
        ("2027-01-30", "2027-02-28"),
        ("2027-01-31", "2027-02-28"),
        ("2027-02-28", "2027-03-31"),
        ("2028-01-29", "2028-02-28"),
        ("2028-01-30", "2028-02-29"),
        ("2028-02-28", "2028-03-27"),
        ("2028-02-29", "2028-03-31"),
    ]
    for given, ends in notice_pairs:
        ends_dt = date.fromisoformat(ends)
        for last_day in ((ends_dt - timedelta(days=1)).isoformat(), ends, (ends_dt + timedelta(days=1)).isoformat()):
            _assert_parity(
                lean_bin,
                {
                    "mode": "end_of_contract",
                    "reason": "ended_by_employer",
                    "redundancy": False,
                    "employed_since": "2020-01-01",
                    "last_day": last_day,
                    "last_month_wages_cents": 522_000,
                    "average_monthly_wages_cents": 511_111,
                    "notice_given_date": given,
                    "travel_days": 1,
                },
            )

    # Ending on any day but the last of the month steps both down, because neither knows how long the notice was.
    notice = {
        "mode": "end_of_contract",
        "reason": "ended_by_employer",
        "redundancy": False,
        "employed_since": "2025-06-01",
        "last_month_wages_cents": 522_000,
        "average_monthly_wages_cents": 511_111,
        "notice_given_date": "2026-06-01",
        "travel_days": 1,
    }
    for last_day, tier in (("2026-06-01", 1), ("2026-06-29", 1), ("2026-06-30", 3), ("2026-07-01", 1), ("2026-07-10", 1)):
        for who in ({}, {"reason": "ended_by_helper"}, {"reason": "ended_by_helper_aged_65"}):
            case = {**notice, "last_day": last_day, **who}
            if who:
                del case["redundancy"]
            res = _assert_parity(lean_bin, case)
            assert res["verification_tier"].startswith(f"tier{tier}_") and bool(res["lean_theorems"]) is (tier == 3)
            assert res.get("payment_if_notice_too_short_cents") == (511_111 if last_day < "2026-06-30" else None)

    # notice_ends_on is Python only, so it never reports Tier 3. Exactly a month gives the amounts of the model.
    for last_day in ("2026-06-01", "2026-06-14", "2026-06-30"):
        told = execute_tool(TOOL, {**notice, "last_day": last_day, "notice_ends_on": "2026-06-30"})
        assert (told["verification_tier"], told["lean_theorems"]) == ("tier2_boundary_swept", [])
        model = _assert_parity(lean_bin, {**notice, "last_day": last_day})
        for key in ("notice_ends", "pay_instead_of_notice_cents", "employer_pays_cents"):
            assert told[key] == model[key]

    # Randomized single-tranche SP/LSP sweep across May 2025, leap years, and HK$22,500 / HK$390,000 caps
    rng = random.Random(295)
    for _ in range(120):
        since = date(1995, 1, 1) + timedelta(days=rng.randrange(10_500))
        last_day = since + timedelta(days=rng.randrange(0, 8_000))
        wages = rng.choice(
            (0, 473_000, 522_000, 2_249_999, 2_250_000, 2_250_001, 10**9)
        )
        _assert_parity(
            lean_bin,
            {
                "mode": "end_of_contract",
                "reason": "expired_not_renewed",
                "redundancy": rng.random() < 0.5,
                "employed_since": since.isoformat(),
                "last_day": last_day.isoformat(),
                "last_month_wages_cents": wages,
                "travel_days": rng.randint(1, 30),
            },
        )


def test_agency_fee_boundary_parity(lean_bin: Path) -> None:
    cases = [
        (0, 0),
        (0, 1),
        (9, 0),
        (10, 1),
        (10, 2),
        (522_000, 52_199),
        (522_000, 52_200),
        (522_000, 52_201),
        (522_009, 52_200),
        (522_010, 52_201),
        (10**9, 10**8),
        (10**9, 10**8 + 1),
    ]
    for wages, charged in cases:
        _assert_parity(
            lean_bin,
            {
                "mode": "agency_fee",
                "first_month_wages_cents": wages,
                "charged_to_helper_cents": charged,
            },
        )


def test_invalid_inputs_rejected_by_both_python_and_lean(lean_bin: Path) -> None:
    # (payload_for_python, cli_args_for_lean)
    invalid_cases: list[tuple[dict[str, Any], list[str]]] = [
        (
            {
                "mode": "contract_check",
                "signed_date": "2022-09-30",
                "contract_wages_cents": 473_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2022-09-30", "473000", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": False,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "0", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
                "immigration_received_date": "2026-10-02",
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "1", "-", "1", "2026-10-02"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2100-01-01",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2100-01-01", "522000", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "1969-12-31",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "1969-12-31", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2026-07-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2026-07-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "-", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "renewal_offer_unreasonably_refused",
                "employed_since": "2021-06-01",
                "last_day": "2026-05-31",
                "last_month_wages_cents": 499_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "renewal_offer_unreasonably_refused", "-", "-", "2021-06-01", "2026-05-31", "499000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "helper_died",
                "employed_since": "2021-06-01",
                "last_day": "2026-05-31",
                "last_month_wages_cents": 499_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "helper_died", "-", "-", "2021-06-01", "2026-05-31", "499000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "expired_not_renewed",
                "redundancy": False,
                "employed_since": "2021-06-01",
                "last_day": "2026-05-31",
                "last_month_wages_cents": 499_000,
                "notice_given_date": "2026-05-01",
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "expired_not_renewed", "0", "-", "2021-06-01", "2026-05-31", "499000", "-", "2026-05-01", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "helper_certified_permanently_unfit",
                "employed_since": "2021-06-01",
                "last_day": "2026-05-30",
                "last_month_wages_cents": 499_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "helper_certified_permanently_unfit", "-", "-", "2021-06-01", "2026-05-30", "499000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 0,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "0"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 31,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "31"],
        ),
        (
            {
                "mode": "agency_fee",
                "first_month_wages_cents": 10**9 + 1,
                "charged_to_helper_cents": 0,
            },
            ["fdh-id407", "agency_fee", str(10**9 + 1), "0"],
        ),
        (
            {
                "mode": "agency_fee",
                "first_month_wages_cents": -1,
                "charged_to_helper_cents": 0,
            },
            ["fdh-id407", "agency_fee", "-1", "0"],
        ),
        (
            {
                "mode": "agency_fee",
                "first_month_wages_cents": 522_000,
                "charged_to_helper_cents": 10**9 + 1,
            },
            ["fdh-id407", "agency_fee", "522000", str(10**9 + 1)],
        ),
        # Whitespace-padded and malformed dates (required and optional)
        (
            {
                "mode": "contract_check",
                "signed_date": " 2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", " 2026-10-03", "522000", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-6-01",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-6-01", "522000", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-02-30",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-02-30", "522000", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
                "immigration_received_date": " 2026-10-03",
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "1", "-", "1", " 2026-10-03"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
                "immigration_received_date": "2026-6-01",
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "1", "-", "1", "2026-6-01"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "lives_in_free_of_charge": True,
                "immigration_received_date": "none",
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "1", "-", "1", "none"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": False,
                "food_allowance_cents": 10**9 + 1,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "0", str(10**9 + 1), "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": True,
                "food_allowance_cents": "none",
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", "1", "none", "1", "-"],
        ),
        # Whitespace-padded enums, ints, bools, and "none" sentinel
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": " 522000 ",
                "food_provided": True,
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-10-03", " 522000 ", "1", "-", "1", "-"],
        ),
        (
            {
                "mode": "contract_check",
                "signed_date": "2026-10-03",
                "contract_wages_cents": 522_000,
                "food_provided": " 1 ",
                "lives_in_free_of_charge": True,
            },
            ["fdh-id407", "contract_check", "2026-10-03", "522000", " 1 ", "-", "1", "-"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": " ended_by_employer ",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", " ended_by_employer ", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": "none",
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "none", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "average_monthly_wages_cents": 10**9 + 1,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", str(10**9 + 1), "-", "1"],
        ),
        # notice_given_date malformed, padded, and outside [employed_since, last_day]
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "notice_given_date": " 2026-06-01",
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", " 2026-06-01", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "notice_given_date": "2026-02-30",
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "2026-02-30", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "notice_given_date": "2025-05-31",
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "2025-05-31", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "notice_given_date": "2026-07-01",
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "2026-07-01", "1"],
        ),
        # Unexpected redundancy / aged_65_or_certified_unfit flags
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_helper",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_helper", "0", "-", "2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "aged_65_or_certified_unfit": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "0", "2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": " 2025-06-01",
                "last_day": "2026-06-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", " 2025-06-01", "2026-06-30", "522000", "-", "-", "1"],
        ),
        (
            {
                "mode": "end_of_contract",
                "reason": "ended_by_employer",
                "redundancy": False,
                "employed_since": "2025-06-01",
                "last_day": "2026-02-30",
                "last_month_wages_cents": 522_000,
                "travel_days": 1,
            },
            ["fdh-id407", "end_of_contract", "ended_by_employer", "0", "-", "2025-06-01", "2026-02-30", "522000", "-", "-", "1"],
        ),
    ]
    for payload, cli_args in invalid_cases:
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
        proc = _run_lean(lean_bin, cli_args)
        assert proc.returncode == 1, f"Lean CLI unexpectedly accepted {cli_args}: rc={proc.returncode} {proc.stdout}"
        assert json.loads(proc.stdout)["ok"] is False, f"Lean CLI error JSON missing ok=false for {cli_args}: {proc.stdout}"
