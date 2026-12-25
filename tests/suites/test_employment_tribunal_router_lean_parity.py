"""Python-vs-Lean 4.36.0 differential parity for Cap. 453 / Cap. 25 / Cap. 347 employment tribunal router (#299)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.employment_tribunal_router import (
    COURT_LEAN_THEOREMS,
    MAX_CENTS,
    MAX_CLAIMANTS,
    MONEY_LEAN_THEOREMS,
    PART_VIA_LEAN_THEOREMS,
    SEVERANCE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_employment_tribunal_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "employment_tribunal_router.json"

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "verification_scope_note",
    "fee_note",
    "late_claim_note",
    "severance_of_late_part",
    "note",
    "representation_note",
    "conciliation_note",
    "unpaid_award_note",
    "scope_note",
    "insolvency_note",
    "time_note",
    "excluded_from",
    "defamation_note",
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


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _opt_b(payload: dict[str, Any], key: str) -> str:
    if key not in payload:
        return "-"
    return "1" if payload[key] else "0"


def _opt_amounts(payload: dict[str, Any]) -> str:
    if "claimant_amounts_cents" not in payload:
        return "-"
    return ",".join(str(x) for x in payload["claimant_amounts_cents"])


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "employment-tribunal",
        payload["claim_type"],
        payload["filing_date"],
        _opt_amounts(payload),
        _opt_s(payload, "right_of_action_from"),
        _opt_s(payload, "right_of_action_to"),
        _opt_s(payload, "relevant_date"),
        _opt_s(payload, "written_notice_date"),
        _opt_s(payload, "commissioner_extended_to"),
        _opt_b(payload, "abandon_excess"),
        _opt_b(payload, "memorandum_filed"),
        _opt_b(payload, "submitted_to_proof"),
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


def _strip_py_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_py_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_py_only(v) for v in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"[{label}] Lean failed: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == _strip_py_only(py_res), (
        f"[{label}] mismatch\n  payload={payload}\n  lean={lean_res}\n  py={_strip_py_only(py_res)}"
    )
    is_tier3 = py_res["verification_tier"] == "tier3_lean4_proved"
    assert ("verification_scope_note" in py_res) is (not is_tier3), (label, py_res)
    assert ("lean_theorem_kinds" in py_res) is is_tier3, (label, py_res)
    assert (len(py_res["lean_theorems"]) > 0) is is_tier3, (label, py_res)
    if not is_tier3:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert lean_res["lean_theorems"] == []
    return py_res, lean_res


def test_theorem_lists_registered_in_kinds() -> None:
    all_thms = set(MONEY_LEAN_THEOREMS) | set(SEVERANCE_LEAN_THEOREMS) | set(PART_VIA_LEAN_THEOREMS) | set(COURT_LEAN_THEOREMS)
    assert len(all_thms) == 20
    missing = sorted(t for t in all_thms if t not in LEAN_THEOREM_KINDS)
    assert missing == []


def test_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 16
    for v in vectors:
        py_res, lean_res = _assert_parity(lean_bin, v["input"], v["id"])
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"


def test_boundary_and_cutoff_sweeps(lean_bin: Path) -> None:
    # Historical Cap. 453 Schedule cutoffs
    for first, last, limit in (
        ("1997-06-24", None, 500_000),
        ("1997-06-25", None, 800_000),
        ("1997-06-24", "1997-06-25", 800_000),
        ("2021-09-16", None, 800_000),
        ("2021-09-17", None, 1_500_000),
        ("2021-09-16", "2021-09-17", 1_500_000),
    ):
        for amt in (limit - 1, limit, limit + 1):
            base: dict[str, Any] = {
                "claim_type": "contract_or_ordinance",
                "filing_date": "2021-10-01",
                "claimant_amounts_cents": [amt],
                "right_of_action_from": first,
                "memorandum_filed": True,
            }
            if last is not None:
                base["right_of_action_to"] = last
            _assert_parity(lean_bin, base, f"cutoff-{first}-{last}-{amt}")

    # Claimant count & Cap. 453A vs Cap. 25B fee bands (HK$5000.01 jumps to HK$50 in MECAB vs HK$40 in LT)
    for total in (1, 200_000, 200_001, 500_000, 500_001, 1_000_000, 1_000_001, MAX_CENTS):
        _assert_parity(
            lean_bin,
            {
                "claim_type": "contract_or_ordinance",
                "filing_date": "2026-12-01",
                "claimant_amounts_cents": [1] * 10 + [max(1, total - 10)],
                "right_of_action_from": "2026-10-01",
            },
            f"lt-fee-{total}",
        )
        _assert_parity(
            lean_bin,
            {
                "claim_type": "contract_or_ordinance",
                "filing_date": "2026-12-01",
                "claimant_amounts_cents": [total],
                "right_of_action_from": "2026-10-01",
            },
            f"mecab-fee-{total}",
        )

    # Tort thresholds & employees' compensation
    for amt in (1, 7_500_000, 7_500_001, 300_000_000, 300_000_001, MAX_CENTS):
        py_res, _ = _assert_parity(
            lean_bin,
            {"claim_type": "tort", "filing_date": "2026-12-01", "claimant_amounts_cents": [amt]},
            f"tort-{amt}",
        )
        assert ("defamation_note" in py_res) is (amt <= 7_500_000)
    _assert_parity(lean_bin, {"claim_type": "employees_compensation", "filing_date": "2021-09-17"}, "ec-cutoff")

    # Leap-year month clamps & Part VIA / severance 3m / 9m / extension boundaries
    for rel, three, longest, nine in (
        ("2024-02-29", "2024-05-28", "2024-11-28", "2024-11-28"),
        ("2023-11-30", "2024-02-29", "2024-08-31", "2024-08-29"),
        ("2026-01-15", "2026-04-14", "2026-10-14", "2026-10-14"),
    ):
        for offset in (-1, 0, 1, 7, 8):
            filing = (date.fromisoformat(nine) + timedelta(days=offset)).isoformat()
            _assert_parity(
                lean_bin,
                {"claim_type": "part_via", "filing_date": filing, "relevant_date": rel},
                f"via-{rel}-{offset}",
            )
            _assert_parity(
                lean_bin,
                {
                    "claim_type": "severance_payment",
                    "filing_date": filing,
                    "relevant_date": rel,
                    "right_of_action_from": rel,
                    "claimant_amounts_cents": [1_500_000],
                    "written_notice_date": three,
                    "commissioner_extended_to": longest,
                },
                f"sev-{rel}-{offset}",
            )


def test_every_tier1_stepdown_and_insolvency_override(lean_bin: Path) -> None:
    stepdowns: dict[str, dict[str, Any]] = {
        "partly_over_12_months": {
            "claim_type": "contract_or_ordinance",
            "filing_date": "2026-12-01",
            "claimant_amounts_cents": [1_000_000],
            "right_of_action_from": "2025-10-01",
            "right_of_action_to": "2026-02-01",
        },
        "mixed_amounts": {
            "claim_type": "contract_or_ordinance",
            "filing_date": "2026-12-01",
            "claimant_amounts_cents": [1_500_001, 700_000],
            "right_of_action_from": "2026-06-01",
        },
        "late_before_board": {
            "claim_type": "contract_or_ordinance",
            "filing_date": "2026-12-01",
            "claimant_amounts_cents": [800_000],
            "right_of_action_from": "2020-01-01",
            "memorandum_filed": True,
        },
        "near_miss_board_12m": {
            "claim_type": "contract_or_ordinance",
            "filing_date": "2026-06-11",
            "claimant_amounts_cents": [1_000_000],
            "right_of_action_from": "2025-06-10",
        },
        "near_miss_lt_6y": {
            "claim_type": "contract_or_ordinance",
            "filing_date": "2027-01-16",
            "claimant_amounts_cents": [9_000_000],
            "right_of_action_from": "2021-01-15",
        },
        "near_miss_part_via_9m": {
            "claim_type": "part_via",
            "filing_date": "2026-10-15",
            "relevant_date": "2026-01-15",
        },
        "near_miss_written_notice": {
            "claim_type": "part_via",
            "filing_date": "2026-10-20",
            "relevant_date": "2026-01-15",
            "written_notice_date": "2026-04-15",
        },
        "early_written_notice": {
            "claim_type": "part_via",
            "filing_date": "2026-10-15",
            "relevant_date": "2026-01-15",
            "written_notice_date": "2026-01-14",
        },
    }
    for name, payload in stepdowns.items():
        py_res, lean_res = _assert_parity(lean_bin, payload, name)
        assert py_res["verification_tier"] == "tier1_official_vectors", name
        assert lean_res["verification_tier"] == "tier1_official_vectors", name
        assert py_res["lean_theorems"] == [], name
        assert lean_res["lean_theorems"] == [], name
        assert "verification_scope_note" in py_res, name

    # Insolvency proof clears notes and restores Tier 3
    for name, payload in (
        ("proof_money_near_miss", {**stepdowns["near_miss_board_12m"], "submitted_to_proof": True}),
        ("proof_part_via_near_miss", {**stepdowns["near_miss_part_via_9m"], "submitted_to_proof": True}),
        (
            "proof_severance",
            {
                "claim_type": "severance_payment",
                "filing_date": "2026-12-01",
                "relevant_date": "2026-03-31",
                "right_of_action_from": "2026-04-01",
                "claimant_amounts_cents": [1_500_000],
                "submitted_to_proof": True,
            },
        ),
    ):
        py_res, lean_res = _assert_parity(lean_bin, payload, name)
        assert py_res["forum"] == "insolvency_proof"
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"
        assert len(py_res["lean_theorems"]) > 0
        assert "verification_scope_note" not in py_res


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(299)
    for i in range(250):
        ct = rng.choice(("contract_or_ordinance", "severance_payment", "part_via", "tort", "employees_compensation"))
        filing = date(2021, 9, 17) + timedelta(days=rng.randint(0, 2200))
        payload: dict[str, Any] = {"claim_type": ct, "filing_date": filing.isoformat()}
        if ct == "employees_compensation":
            pass
        elif ct == "tort":
            payload["claimant_amounts_cents"] = [rng.choice((7_500_000, 7_500_001, 300_000_000, 300_000_001, rng.randint(1, 500_000_000)))]
        elif ct == "part_via":
            rel = filing - timedelta(days=rng.choice((rng.randint(0, 400), rng.randint(265, 290))))
            payload["relevant_date"] = rel.isoformat()
            if rng.random() < 0.5:
                payload["claimant_amounts_cents"] = [rng.randint(1, 2_000_000) for _ in range(rng.randint(1, 3))]
            if rng.random() < 0.5:
                wn = rel + timedelta(days=rng.randint(-10, 150))
                if wn <= filing:
                    payload["written_notice_date"] = wn.isoformat()
            if rng.random() < 0.5:
                payload["memorandum_filed"] = rng.choice((False, True))
            if rng.random() < 0.2:
                payload["submitted_to_proof"] = True
        else:
            first = filing - timedelta(days=rng.choice((rng.randint(0, 900), rng.randint(355, 375), rng.randint(2180, 2205))))
            last = first + timedelta(days=rng.randint(0, max(0, (filing - first).days)))
            if ct == "severance_payment":
                rel = first - timedelta(days=rng.randint(0, 60))
                payload["relevant_date"] = rel.isoformat()
                if rng.random() < 0.4:
                    wn = rel + timedelta(days=rng.randint(-5, 130))
                    if wn <= filing:
                        payload["written_notice_date"] = wn.isoformat()
            count = rng.choice((1, 2, 5, 10, 11))
            limit = 800_000 if last < date(2021, 9, 17) else 1_500_000
            amounts = [rng.choice((limit, limit + 1, rng.randint(1, 2_500_000))) for _ in range(count)]
            payload["claimant_amounts_cents"] = amounts
            payload["right_of_action_from"] = first.isoformat()
            if rng.random() < 0.5:
                payload["right_of_action_to"] = last.isoformat()
            if any(a > limit for a in amounts) and rng.random() < 0.4:
                payload["abandon_excess"] = True
            if rng.random() < 0.4:
                payload["memorandum_filed"] = True
            if rng.random() < 0.15:
                payload["submitted_to_proof"] = True
        py_res, _ = _assert_parity(lean_bin, payload, f"fuzz-{i}-{ct}")
        if "mecab" in py_res:
            assert ("late_claim_note" in py_res) is (py_res["mecab"]["outside_because"] == ["over_12_months"])
            assert ("severance_of_late_part" in py_res["mecab"]) is (
                py_res["mecab"]["time_status"] == "partly_in_time"
                and "partly_over_12_months" in py_res["mecab"]["outside_because"]
            )


def _assert_lean_rejects(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"[{label}] expected exit 1, got {proc.returncode}: stdout={proc.stdout!r}"
    data = json.loads(proc.stdout)
    assert data["ok"] is False, f"[{label}] expected ok=false, got {data!r}"


def test_strict_negative_parity(lean_bin: Path) -> None:
    # Wrong arity
    _assert_lean_rejects(lean_bin, ["employment-tribunal"], "arity-0")
    _assert_lean_rejects(lean_bin, ["employment-tribunal", "employees_compensation", "2026-12-01"], "arity-short")
    _assert_lean_rejects(
        lean_bin,
        ["employment-tribunal", "employees_compensation", "2026-12-01"] + ["-"] * 10,
        "arity-long",
    )

    # Whitespace, malformed dates, "none" sentinel, bad ints/bools/enums
    base = ["employment-tribunal", "contract_or_ordinance", "2026-12-01", "1000", "2026-10-01", "-", "-", "-", "-", "-", "-", "-"]
    bad_variants = [
        ("pad-enum", [base[0], " contract_or_ordinance", *base[2:]]),
        ("pad-enum-r", [base[0], "contract_or_ordinance ", *base[2:]]),
        ("bad-enum", [base[0], "unknown", *base[2:]]),
        ("pad-filing-l", [*base[:2], " 2026-12-01", *base[3:]]),
        ("pad-filing-r", [*base[:2], "2026-12-01 ", *base[3:]]),
        ("unpadded-filing", [*base[:2], "2026-6-01", *base[3:]]),
        ("bad-cal-filing", [*base[:2], "2026-02-30", *base[3:]]),
        ("pre-cutoff", [*base[:2], "2021-09-16", *base[3:]]),
        ("pad-amt-l", [*base[:3], " 1000", *base[4:]]),
        ("pad-amt-r", [*base[:3], "1000 ", *base[4:]]),
        ("zero-amt", [*base[:3], "0", *base[4:]]),
        ("neg-amt", [*base[:3], "-1", *base[4:]]),
        ("over-max-amt", [*base[:3], str(MAX_CENTS + 1), *base[4:]]),
        ("empty-amt", [*base[:3], "", *base[4:]]),
        ("too-many-amts", [*base[:3], ",".join(["1"] * (MAX_CLAIMANTS + 1)), *base[4:]]),
        ("pad-opt-date-l", [*base[:5], " 2026-11-01", *base[6:]]),
        ("pad-opt-date-r", [*base[:5], "2026-11-01 ", *base[6:]]),
        ("none-sentinel-date", [*base[:5], "none", *base[6:]]),
        ("none-sentinel-bool", [*base[:10], "none", base[11]]),
        ("none-sentinel-amts", [*base[:3], "none", *base[4:]]),
        ("pad-bool-l", [*base[:10], " true", base[11]]),
        ("pad-bool-r", [*base[:10], "false ", base[11]]),
        ("num-bool", [*base[:10], "2", base[11]]),
        ("date-after-filing", [*base[:4], "2026-12-02", *base[5:]]),
        ("roa-to-before-from", [*base[:4], "2026-10-01", "2026-09-30", *base[6:]]),
        ("abandon-no-excess", [*base[:9], "true", *base[10:]]),
    ]
    for label, args in bad_variants:
        _assert_lean_rejects(lean_bin, args, label)

    # Matching Python ValueError + Lean exit 1 / ok=false for domain errors
    py_bad_cases: list[tuple[str, dict[str, Any]]] = [
        (
            "py-pad-filing",
            {"claim_type": "employees_compensation", "filing_date": " 2026-12-01"},
        ),
        (
            "py-unpadded-filing",
            {"claim_type": "employees_compensation", "filing_date": "2026-6-01"},
        ),
        (
            "py-bad-cal",
            {"claim_type": "employees_compensation", "filing_date": "2026-02-30"},
        ),
        (
            "py-pre-cutoff",
            {"claim_type": "employees_compensation", "filing_date": "2021-09-16"},
        ),
        (
            "py-tort-two",
            {"claim_type": "tort", "filing_date": "2026-12-01", "claimant_amounts_cents": [100, 100]},
        ),
        (
            "py-abandon-no-excess",
            {
                "claim_type": "contract_or_ordinance",
                "filing_date": "2026-12-01",
                "claimant_amounts_cents": [1_500_000],
                "right_of_action_from": "2026-10-01",
                "abandon_excess": True,
            },
        ),
        (
            "py-sev-before-relevant",
            {
                "claim_type": "severance_payment",
                "filing_date": "2026-12-01",
                "claimant_amounts_cents": [1_000_000],
                "right_of_action_from": "2026-03-30",
                "relevant_date": "2026-03-31",
            },
        ),
        (
            "py-ext-not-after-3m",
            {
                "claim_type": "part_via",
                "filing_date": "2026-12-01",
                "relevant_date": "2026-01-15",
                "commissioner_extended_to": "2026-04-14",
            },
        ),
        (
            "py-via-ext-over-6m",
            {
                "claim_type": "part_via",
                "filing_date": "2026-12-01",
                "relevant_date": "2026-01-15",
                "commissioner_extended_to": "2026-10-15",
            },
        ),
        (
            "py-inapplicable-field",
            {
                "claim_type": "employees_compensation",
                "filing_date": "2026-12-01",
                "claimant_amounts_cents": [1000],
            },
        ),
    ]
    for label, payload in py_bad_cases:
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
        _assert_lean_rejects(lean_bin, _payload_to_cli_args(payload), label)
