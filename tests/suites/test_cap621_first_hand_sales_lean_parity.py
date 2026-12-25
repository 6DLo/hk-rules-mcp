"""Python-vs-Lean 4.36.0 differential parity for Cap. 621 first-hand sales (#320)."""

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
from hk_rules_mcp.mcp_server import execute_tool, load_holiday_coverage_years, load_holidays
from hk_rules_mcp.rules.cap621_first_hand_sales import (
    AGREEMENT_LEAN_THEOREMS,
    DOCUMENTS_LEAN_THEOREMS,
    MAX_CENTS,
    MAX_WEATHER_DATES,
    REGISTER_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_first_hand_sales_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap621_first_hand_sales.json"
SALE_TYPES = (
    "ordinary",
    "tender_or_auction",
    "sitting_tenant",
    "whole_building",
    "group_company_or_family",
    "housing_authority",
)
REGISTER_EVENTS = (
    "preliminary_agreement_signed",
    "agreement_signed",
    "agreement_signed_without_preliminary",
    "agreement_terminated",
    "price_revised",
)
PYTHON_ONLY_KEYS = {
    "exception",
    "scope_note",
    "fact_provenance",
    "lean_theorem_kinds",
    "stale_weight_warning",
    "status_note",
    "signing_order_note",
    "deposit_note",
    "buyer_not_signing_note",
    "after_signing_note",
    "owner_not_signing_note",
    "working_day_note",
    "information_form_note",
    "limits_note",
    "counting_note",
    "on_the_day_note",
    "earliest_date_note",
    "brochure_age_note",
    "revised_price_note",
    "hours_note",
    "copy_note",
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
    return "true" if v else "false"


def _holidays_csv() -> str:
    hols = sorted(load_holidays().keys())
    return ",".join(hols) if hols else "-"


def _cov_years_csv() -> str:
    yrs = sorted(load_holiday_coverage_years())
    return ",".join(str(y) for y in yrs) if yrs else "-"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    st = payload["sale_type"]
    if mode == "agreement":
        weather_supplied = "severe_weather_dates" in payload
        weather_list = payload.get("severe_weather_dates", [])
        weather_csv = ",".join(weather_list) if weather_list else "-"
        return [
            "cap621-first-hand",
            "agreement",
            st,
            payload["preliminary_agreement_date"],
            str(payload["price_cents"]),
            str(payload["stated_deposit_cents"]) if "stated_deposit_cents" in payload else "-",
            payload.get("buyer_signed_date", "-"),
            payload.get("owner_signed_date", "-"),
            payload.get("assessment_date", "-"),
            _b(weather_supplied),
            weather_csv,
            _holidays_csv(),
            _cov_years_csv(),
        ]
    if mode == "documents":
        tenant = _b(payload["tenant_agreed_no_brochure"]) if "tenant_agreed_no_brochure" in payload else "-"
        return [
            "cap621-first-hand",
            "documents",
            st,
            payload["sale_date"],
            tenant,
            payload.get("brochure_first_full_day", "-"),
            payload.get("brochure_checked_date", "-"),
            payload.get("earlier_brochure_checked_date", "-"),
            payload.get("updated_brochure_first_full_day", "-"),
            payload.get("price_list_first_full_day", "-"),
            payload.get("sales_arrangements_first_full_day", "-"),
        ]
    if mode == "register":
        weather_supplied = "severe_weather_dates" in payload
        weather_list = payload.get("severe_weather_dates", [])
        weather_csv = ",".join(weather_list) if weather_list else "-"
        return [
            "cap621-first-hand",
            "register",
            st,
            payload["event"],
            payload["event_date"],
            payload.get("event_time", "-"),
            _b(weather_supplied),
            weather_csv,
            _holidays_csv(),
            _cov_years_csv(),
        ]
    raise AssertionError(f"Unexpected mode: {mode}")


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
    )


def _strip_python_only(res: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in res.items() if k not in PYTHON_ONLY_KEYS}
    if "entries" in out:
        out["entries"] = [{k: v for k, v in e.items() if k != "what"} for e in out["entries"]]
    return out


def _assert_parity(binary: Path, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(binary, _payload_to_cli_args(payload))
    assert proc.returncode == 0, (payload, proc.stdout, proc.stderr)
    lean_res = json.loads(proc.stdout)
    assert lean_res["ok"] is True, (payload, lean_res)
    assert _strip_python_only(py_res) == lean_res, (payload, _strip_python_only(py_res), lean_res)
    if py_res["verification_tier"] == "tier3_lean4_proved":
        assert py_res["lean_theorems"] and py_res.get("lean_theorem_kinds")
        assert lean_res["lean_theorems"] == py_res["lean_theorems"]
    else:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert not py_res.get("lean_theorem_kinds")
        assert lean_res["lean_theorems"] == []
    return py_res, lean_res


def _assert_lean_rejects(binary: Path, args: list[str], label: str) -> None:
    proc = _run_lean(binary, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def _shift(iso: str, days: int) -> str:
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


def test_cap621_theorem_kinds_all_general_property() -> None:
    for name in (*AGREEMENT_LEAN_THEOREMS, *DOCUMENTS_LEAN_THEOREMS, *REGISTER_LEAN_THEOREMS):
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, name


def test_cap621_worked_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 16
    for v in vectors:
        py_res, _ = _assert_parity(lean_bin, v["input"])
        for k, expected in v["expect"].items():
            assert py_res[k] == expected, (v["id"], k, py_res[k], expected)


def test_cap621_agreement_boundaries_and_exemptions(lean_bin: Path) -> None:
    base = {
        "mode": "agreement",
        "sale_type": "ordinary",
        "preliminary_agreement_date": "2026-09-24",
        "price_cents": 800_000_000,
    }
    # Deposit cliffs (5% - 1, 5%, 5% + 1) and price extremes
    for price in (100, 1900, 2000, 800_000_000, MAX_CENTS):
        dep = (price * 5) // 100
        for delta in (-1, 0, 1):
            stated = dep + delta
            if 0 <= stated <= MAX_CENTS:
                _assert_parity(lean_bin, {**base, "price_cents": price, "stated_deposit_cents": stated})

    # Signing / assessment cliffs (buyer 5th WD = 2026-10-02, owner 8th WD = 2026-10-07)
    cases = [
        {},
        {"assessment_date": "2026-09-24"},
        {"assessment_date": "2026-10-02"},
        {"assessment_date": "2026-10-03"},
        {"buyer_signed_date": "2026-10-02"},
        {"buyer_signed_date": "2026-10-03"},
        {"buyer_signed_date": "2026-10-02", "assessment_date": "2026-10-07"},
        {"buyer_signed_date": "2026-10-02", "assessment_date": "2026-10-08"},
        {"buyer_signed_date": "2026-10-02", "owner_signed_date": "2026-10-07"},
        {"buyer_signed_date": "2026-10-02", "owner_signed_date": "2026-10-08"},
        {"buyer_signed_date": "2026-09-29", "owner_signed_date": "2026-09-28"},
        {"buyer_signed_date": "2026-10-05", "owner_signed_date": "2026-09-28"},
        {"severe_weather_dates": []},
        {"severe_weather_dates": ["2026-09-25", "2026-09-25", "2026-10-01", "2026-09-26"]},
        {"preliminary_agreement_date": "2026-02-13"},
        {"preliminary_agreement_date": "2026-04-02"},
        {"preliminary_agreement_date": "2026-12-24"},
    ]
    for extra in cases:
        _assert_parity(lean_bin, {**base, **extra})

    # All sale types (exempt sales must stay Tier 3 with no holiday guard)
    for st in SALE_TYPES:
        py_res, _ = _assert_parity(lean_bin, {**base, "sale_type": st})
        if st in ("whole_building", "group_company_or_family", "housing_authority"):
            assert py_res["applies"] is False
            assert py_res["verification_tier"] == "tier3_lean4_proved"
            assert "holiday_coverage_complete" not in py_res


def test_cap621_documents_boundaries_and_replacements(lean_bin: Path) -> None:
    sale = "2026-04-15"
    ready = {
        "brochure_first_full_day": "2026-04-08",
        "brochure_checked_date": "2026-03-01",
        "price_list_first_full_day": "2026-04-12",
        "sales_arrangements_first_full_day": "2026-04-12",
    }
    # Notice-period cliffs (-1, 0, +1)
    for field in ("brochure_first_full_day", "price_list_first_full_day", "sales_arrangements_first_full_day"):
        for delta in (-1, 0, 1):
            _assert_parity(lean_bin, {
                "mode": "documents",
                "sale_type": "ordinary",
                "sale_date": sale,
                **ready,
                field: _shift(ready[field], delta),
            })

    # PN01/13 & leap-year brochure age boundaries
    for s_day, oldest in (
        ("2026-04-15", "2026-01-15"),
        ("2026-05-01", "2026-01-31"),
        ("2026-07-01", "2026-03-31"),
        ("2026-12-01", "2026-08-31"),
        ("2026-02-28", "2025-11-28"),
        ("2028-02-29", "2027-11-29"),
        ("2026-03-01", "2025-11-29"),
        ("2028-03-01", "2027-11-30"),
    ):
        for delta in (-1, 0, 1):
            _assert_parity(lean_bin, {
                "mode": "documents",
                "sale_type": "ordinary",
                "sale_date": s_day,
                "brochure_checked_date": _shift(oldest, delta),
            })

    # Replaced & undescribed brochure combinations
    rep_cases = [
        {"brochure_checked_date": "2026-04-09"},
        {"brochure_checked_date": "2026-04-04"},
        {"brochure_checked_date": "2026-04-03"},
        {"brochure_checked_date": "2026-04-02"},
        {"brochure_checked_date": "2026-04-09", "earlier_brochure_checked_date": "2026-01-01", "updated_brochure_first_full_day": "2026-04-09"},
        {"brochure_checked_date": "2026-04-08", "earlier_brochure_checked_date": "2026-01-08", "updated_brochure_first_full_day": "2026-04-09"},
        {"brochure_checked_date": "2026-04-08", "earlier_brochure_checked_date": "2026-01-07", "updated_brochure_first_full_day": "2026-04-09"},
        {"brochure_checked_date": "2026-04-10", "earlier_brochure_checked_date": "2026-01-09", "updated_brochure_first_full_day": "2026-04-10"},
        {"brochure_checked_date": "2026-04-10", "earlier_brochure_checked_date": "2026-01-08", "updated_brochure_first_full_day": "2026-04-10"},
        {"brochure_checked_date": "2026-04-09", "earlier_brochure_checked_date": "2026-04-04", "updated_brochure_first_full_day": "2026-04-09"},
    ]
    for extra in rep_cases:
        _assert_parity(lean_bin, {
            "mode": "documents",
            "sale_type": "ordinary",
            "sale_date": "2026-04-10",
            "brochure_first_full_day": "2026-01-02",
            "price_list_first_full_day": "2026-04-07",
            "sales_arrangements_first_full_day": "2026-04-07",
            **extra,
        })

    # All sale types including sitting_tenant waiver true/false
    for st in SALE_TYPES:
        if st == "sitting_tenant":
            _assert_parity(lean_bin, {"mode": "documents", "sale_type": st, "sale_date": sale, "tenant_agreed_no_brochure": True})
            _assert_parity(lean_bin, {"mode": "documents", "sale_type": st, "sale_date": sale, "tenant_agreed_no_brochure": False,
                                      "brochure_first_full_day": "2026-04-08", "brochure_checked_date": "2026-03-01"})
        else:
            _assert_parity(lean_bin, {"mode": "documents", "sale_type": st, "sale_date": sale})


def test_cap621_register_boundaries_and_exemptions(lean_bin: Path) -> None:
    for st in SALE_TYPES:
        for ev in REGISTER_EVENTS:
            payload: dict[str, Any] = {
                "mode": "register",
                "sale_type": st,
                "event": ev,
                "event_date": "2026-09-24",
            }
            if ev == "preliminary_agreement_signed":
                for t in (None, "00:00", "21:30", "23:59"):
                    p = dict(payload)
                    if t is not None:
                        p["event_time"] = t
                    _assert_parity(lean_bin, p)
            else:
                _assert_parity(lean_bin, payload)

    # Empty weather list + weather overlapping holiday + Christmas
    for extra in (
        {"severe_weather_dates": []},
        {"severe_weather_dates": ["2026-09-25", "2026-10-01"]},
        {"event_date": "2026-12-24"},
        {"event_date": "2026-02-13"},
    ):
        _assert_parity(lean_bin, {
            "mode": "register",
            "sale_type": "ordinary",
            "event": "preliminary_agreement_signed",
            "event_date": "2026-09-24",
            **extra,
        })


def test_cap621_holiday_coverage_stepdown_parity(lean_bin: Path) -> None:
    for day, expected_tier in (
        ("2024-12-31", "tier1_official_vectors"),
        ("2025-01-02", "tier3_lean4_proved"),
        ("2027-12-01", "tier3_lean4_proved"),
        ("2027-12-29", "tier1_official_vectors"),
        ("2099-12-31", "tier1_official_vectors"),
    ):
        for payload in (
            {"mode": "agreement", "sale_type": "ordinary", "preliminary_agreement_date": day, "price_cents": 800_000_000},
            {"mode": "register", "sale_type": "ordinary", "event": "preliminary_agreement_signed", "event_date": day},
        ):
            py_res, lean_res = _assert_parity(lean_bin, payload)
            assert py_res["verification_tier"] == expected_tier
            assert lean_res["verification_tier"] == expected_tier
            if expected_tier == "tier1_official_vectors":
                assert py_res["holiday_coverage_complete"] is False
                assert "stale_weight_warning" in py_res
                assert py_res["lean_theorems"] == []
                assert not py_res.get("lean_theorem_kinds")
                assert lean_res["lean_theorems"] == []
            else:
                assert py_res["holiday_coverage_complete"] is True
                assert "stale_weight_warning" not in py_res
                assert py_res["lean_theorems"] and py_res.get("lean_theorem_kinds")
    # Documents mode never emits holiday coverage guard even far in the future.
    py_doc, lean_doc = _assert_parity(lean_bin, {"mode": "documents", "sale_type": "ordinary", "sale_date": "2035-01-01"})
    assert py_doc["verification_tier"] == lean_doc["verification_tier"] == "tier3_lean4_proved"
    assert "holiday_coverage_complete" not in py_doc and "holiday_coverage_complete" not in lean_doc


def test_cap621_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(621)
    start_anchor = date(2025, 1, 1)

    for _ in range(90):
        st = rng.choice(SALE_TYPES)
        prelim = start_anchor + timedelta(days=rng.randint(0, 1000))
        dollars = rng.randint(1, 50_000_000)
        payload: dict[str, Any] = {
            "mode": "agreement",
            "sale_type": st,
            "preliminary_agreement_date": prelim.isoformat(),
            "price_cents": dollars * 100,
        }
        if rng.random() < 0.6:
            dep = dollars * 5
            payload["stated_deposit_cents"] = max(0, min(MAX_CENTS, dep + rng.choice((-100, -1, 0, 1, dep))))
        if rng.random() < 0.6:
            b = prelim + timedelta(days=rng.randint(0, 15))
            payload["buyer_signed_date"] = b.isoformat()
            if rng.random() < 0.5:
                o = prelim + timedelta(days=rng.randint(0, 18))
                payload["owner_signed_date"] = o.isoformat()
        if rng.random() < 0.6:
            max_signed = max(
                date.fromisoformat(payload.get("buyer_signed_date", prelim.isoformat())),
                date.fromisoformat(payload.get("owner_signed_date", prelim.isoformat())),
            )
            a = max_signed + timedelta(days=rng.randint(0, 20))
            payload["assessment_date"] = a.isoformat()
        if rng.random() < 0.5:
            cnt = rng.randint(0, 6)
            payload["severe_weather_dates"] = [(prelim + timedelta(days=rng.randint(0, 20))).isoformat() for _ in range(cnt)]
        _assert_parity(lean_bin, payload)

    for _ in range(90):
        st = rng.choice(SALE_TYPES)
        sale = date(2025, 6, 1) + timedelta(days=rng.randint(0, 900))
        payload = {"mode": "documents", "sale_type": st, "sale_date": sale.isoformat()}
        excluded = {
            "ordinary": set(),
            "tender_or_auction": {"price_list"},
            "sitting_tenant": {"price_list", "sales_arrangements"},
            "whole_building": {"sales_brochure", "price_list", "sales_arrangements", "agreement"},
            "group_company_or_family": {"sales_brochure", "price_list", "sales_arrangements", "agreement"},
            "housing_authority": {"sales_brochure", "price_list", "sales_arrangements", "agreement", "register"},
        }[st]
        if st == "sitting_tenant":
            waive = rng.choice((False, True))
            payload["tenant_agreed_no_brochure"] = waive
            if waive:
                excluded = excluded | {"sales_brochure"}
        if "sales_brochure" not in excluded:
            if rng.random() < 0.7:
                payload["brochure_first_full_day"] = (sale - timedelta(days=rng.randint(1, 130))).isoformat()
            if rng.random() < 0.8:
                checked = sale - timedelta(days=rng.randint(0, 110))
                payload["brochure_checked_date"] = checked.isoformat()
                if rng.random() < 0.45 and checked < sale:
                    earlier = checked - timedelta(days=rng.randint(1, 100))
                    updated = checked + timedelta(days=rng.randint(0, (sale - checked).days))
                    if "brochure_first_full_day" in payload and date.fromisoformat(payload["brochure_first_full_day"]) >= updated:
                        payload["brochure_first_full_day"] = (updated - timedelta(days=1)).isoformat()
                    payload["earlier_brochure_checked_date"] = earlier.isoformat()
                    payload["updated_brochure_first_full_day"] = updated.isoformat()
        if "price_list" not in excluded and rng.random() < 0.75:
            payload["price_list_first_full_day"] = (sale - timedelta(days=rng.randint(0, 12))).isoformat()
        if "sales_arrangements" not in excluded and rng.random() < 0.75:
            payload["sales_arrangements_first_full_day"] = (sale - timedelta(days=rng.randint(0, 12))).isoformat()
        _assert_parity(lean_bin, payload)

    for _ in range(70):
        st = rng.choice(SALE_TYPES)
        ev = rng.choice(REGISTER_EVENTS)
        ev_date = start_anchor + timedelta(days=rng.randint(0, 1100))
        payload = {
            "mode": "register",
            "sale_type": st,
            "event": ev,
            "event_date": ev_date.isoformat(),
        }
        if ev == "preliminary_agreement_signed" and rng.random() < 0.6:
            payload["event_time"] = f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}"
        if rng.random() < 0.5:
            cnt = rng.randint(0, 5)
            payload["severe_weather_dates"] = [(ev_date + timedelta(days=rng.randint(0, 15))).isoformat() for _ in range(cnt)]
        _assert_parity(lean_bin, payload)


def test_cap621_strict_negative_parity(lean_bin: Path) -> None:
    hols = _holidays_csv()
    cov = _cov_years_csv()

    def ag(**over: str) -> list[str]:
        fields = {
            "st": "ordinary",
            "prelim": "2026-09-24",
            "price": "800000000",
            "stated": "-",
            "buyer": "-",
            "owner": "-",
            "assess": "-",
            "ws": "false",
            "wcsv": "-",
            "hols": hols,
            "cov": cov,
        }
        fields.update(over)
        return ["cap621-first-hand", "agreement", *fields.values()]

    def doc(**over: str) -> list[str]:
        fields = {
            "st": "ordinary",
            "sale": "2026-04-15",
            "tenant": "-",
            "bf": "-",
            "bc": "-",
            "ec": "-",
            "uf": "-",
            "pf": "-",
            "sf": "-",
        }
        fields.update(over)
        return ["cap621-first-hand", "documents", *fields.values()]

    def reg(**over: str) -> list[str]:
        fields = {
            "st": "ordinary",
            "ev": "preliminary_agreement_signed",
            "date": "2026-09-24",
            "time": "-",
            "ws": "false",
            "wcsv": "-",
            "hols": hols,
            "cov": cov,
        }
        fields.update(over)
        return ["cap621-first-hand", "register", *fields.values()]

    # Whitespace-padded & malformed required/optional dates
    for bad_date in (" 2026-06-01", "2026-06-01 ", "2026-6-1", "2026-02-30", "2013-04-28", "2100-01-01", "none", " -", "- "):
        _assert_lean_rejects(lean_bin, ag(prelim=bad_date), f"ag prelim={bad_date!r}")
        _assert_lean_rejects(lean_bin, doc(sale=bad_date), f"doc sale={bad_date!r}")
        _assert_lean_rejects(lean_bin, reg(date=bad_date), f"reg date={bad_date!r}")

    for bad_opt_date in (" 2026-10-01", "2026-10-01 ", "2026-10-1", "2026-02-30", "2100-01-01", "none", " -", "- "):
        _assert_lean_rejects(lean_bin, ag(buyer=bad_opt_date), f"ag buyer={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, ag(buyer="2026-10-02", owner=bad_opt_date), f"ag owner={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, ag(assess=bad_opt_date), f"ag assess={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(bf=bad_opt_date), f"doc bf={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(bc=bad_opt_date), f"doc bc={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(bc="2026-04-10", uf="2026-04-10", ec=bad_opt_date), f"doc ec={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(bc="2026-04-10", ec="2026-03-01", uf=bad_opt_date), f"doc uf={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(pf=bad_opt_date), f"doc pf={bad_opt_date!r}")
        _assert_lean_rejects(lean_bin, doc(sf=bad_opt_date), f"doc sf={bad_opt_date!r}")

    # Padded ints, leading zeros, bools, enums, sentinels, and out-of-range bounds
    for bad_price in (" 800000000", "800000000 ", "0800000000", "0", "99", "150", str(MAX_CENTS + 100), "-100", "none"):
        _assert_lean_rejects(lean_bin, ag(price=bad_price), f"ag price={bad_price!r}")
    for bad_stated in (" 40000000", "40000000 ", "00", "040000000", "-1", str(MAX_CENTS + 1), "none", " -", "- "):
        _assert_lean_rejects(lean_bin, ag(stated=bad_stated), f"ag stated={bad_stated!r}")
    for bad_bool in (" true", "true ", "false ", "1", "0", "none", " -", "- "):
        _assert_lean_rejects(lean_bin, ag(ws=bad_bool), f"ag ws={bad_bool!r}")
        _assert_lean_rejects(lean_bin, doc(st="sitting_tenant", tenant=bad_bool), f"doc tenant={bad_bool!r}")
    for bad_enum in (" ordinary", "ordinary ", "other", ""):
        _assert_lean_rejects(lean_bin, ag(st=bad_enum), f"ag st={bad_enum!r}")
        _assert_lean_rejects(lean_bin, doc(st=bad_enum), f"doc st={bad_enum!r}")
        _assert_lean_rejects(lean_bin, reg(st=bad_enum), f"reg st={bad_enum!r}")
    for bad_ev in (" agreement_signed", "agreement_signed ", "other"):
        _assert_lean_rejects(lean_bin, reg(ev=bad_ev), f"reg ev={bad_ev!r}")

    # Event time strict validation
    for bad_time in ("24:00", "9:30", "09:60", "09:30\n", " 09:30", "09:30 ", "0930", "", "none", " -", "- "):
        _assert_lean_rejects(lean_bin, reg(time=bad_time), f"reg time={bad_time!r}")
    _assert_lean_rejects(lean_bin, reg(ev="agreement_signed", time="10:00"), "event_time on non-prelim")

    # List maxItems + 1 & weather_supplied mismatch
    too_many = ",".join(["2026-10-01"] * (MAX_WEATHER_DATES + 1))
    _assert_lean_rejects(lean_bin, ag(ws="true", wcsv=too_many), "ag weather 61")
    _assert_lean_rejects(lean_bin, reg(ws="true", wcsv=too_many), "reg weather 61")
    _assert_lean_rejects(lean_bin, ag(ws="false", wcsv="2026-10-01"), "ag weather_supplied false with csv")
    _assert_lean_rejects(lean_bin, reg(ws="false", wcsv="2026-10-01"), "reg weather_supplied false with csv")

    # Cross-field domain errors (must fail in BOTH Python and Lean)
    domain_pairs = [
        ({"mode": "agreement", "sale_type": "ordinary", "preliminary_agreement_date": "2026-09-24", "price_cents": 800_000_000, "owner_signed_date": "2026-10-02"}, ag(owner="2026-10-02")),
        ({"mode": "agreement", "sale_type": "ordinary", "preliminary_agreement_date": "2026-09-24", "price_cents": 800_000_000, "buyer_signed_date": "2026-09-23"}, ag(buyer="2026-09-23")),
        ({"mode": "agreement", "sale_type": "ordinary", "preliminary_agreement_date": "2026-09-24", "price_cents": 800_000_000, "buyer_signed_date": "2026-10-02", "assessment_date": "2026-10-01"}, ag(buyer="2026-10-02", assess="2026-10-01")),
        ({"mode": "documents", "sale_type": "sitting_tenant", "sale_date": "2026-04-15"}, doc(st="sitting_tenant")),
        ({"mode": "documents", "sale_type": "ordinary", "sale_date": "2026-04-15", "tenant_agreed_no_brochure": False}, doc(tenant="false")),
        ({"mode": "documents", "sale_type": "ordinary", "sale_date": "2026-04-15", "brochure_checked_date": "2026-04-16"}, doc(bc="2026-04-16")),
        ({"mode": "documents", "sale_type": "ordinary", "sale_date": "2026-04-15", "brochure_checked_date": "2026-04-10", "earlier_brochure_checked_date": "2026-04-10", "updated_brochure_first_full_day": "2026-04-10"}, doc(bc="2026-04-10", ec="2026-04-10", uf="2026-04-10")),
        ({"mode": "documents", "sale_type": "ordinary", "sale_date": "2026-04-15", "brochure_checked_date": "2026-04-10", "earlier_brochure_checked_date": "2026-02-01", "updated_brochure_first_full_day": "2026-04-10", "brochure_first_full_day": "2026-04-10"}, doc(bc="2026-04-10", ec="2026-02-01", uf="2026-04-10", bf="2026-04-10")),
        ({"mode": "documents", "sale_type": "whole_building", "sale_date": "2026-04-15", "brochure_checked_date": "2026-03-01"}, doc(st="whole_building", bc="2026-03-01")),
        ({"mode": "documents", "sale_type": "tender_or_auction", "sale_date": "2026-04-15", "price_list_first_full_day": "2026-04-10"}, doc(st="tender_or_auction", pf="2026-04-10")),
    ]
    for idx, (py_payload, cli_args) in enumerate(domain_pairs):
        with pytest.raises(ValueError):
            execute_tool(TOOL, py_payload)
        _assert_lean_rejects(lean_bin, cli_args, f"domain pair {idx}")

    # Wrong arity
    _assert_lean_rejects(lean_bin, ["cap621-first-hand"], "missing mode")
    _assert_lean_rejects(lean_bin, ["cap621-first-hand", "unknown"], "unknown mode")
    _assert_lean_rejects(lean_bin, ["cap621-first-hand", "agreement", "ordinary"], "agreement short arity")
    _assert_lean_rejects(lean_bin, ["cap621-first-hand", "documents", "ordinary"], "documents short arity")
    _assert_lean_rejects(lean_bin, ["cap621-first-hand", "register", "ordinary"], "register short arity")
