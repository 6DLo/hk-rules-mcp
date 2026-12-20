"""YA 2025/26 one-off tax reduction in `hk_tax_eval` (100%, maximum HK$3,000 per case).

Published IRD worked examples are covered by `vectors/statute_oracle/` and Python/Lean parity by
`tests/test_lean_parity.py`; this file covers the year routing, the cap boundary and the fact pin.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server import engine  # noqa: E402
from server.mcp_server import execute_tool  # noqa: E402


def _salaries(gross: int, **extra: object) -> dict:
    return execute_tool("hk_tax_eval", {"tax_type": "salaries", "gross_or_profits_cents": gross, **extra})


def test_engine_maximum_matches_pinned_fact() -> None:
    facts = json.loads((REPO_ROOT / "facts" / "ird_salaries_deductions_2026.json").read_text(encoding="utf-8"))
    pinned = facts["one_off_tax_reduction_by_year_of_assessment"]
    assert all(entry["reduction_pct"] == 100 for entry in pinned.values())
    for year in facts["allowances_by_year_of_assessment"]:
        expected = pinned[year]["maximum_per_case_cents"] if year in pinned else 0
        assert engine.TAX_REDUCTION_MAX_PER_CASE_CENTS_BY_YEAR[year] == expected
    assert set(engine.TAX_REDUCTION_MAX_PER_CASE_CENTS_BY_YEAR) == set(facts["allowances_by_year_of_assessment"])


@pytest.mark.parametrize(
    ("nci", "assessed", "payable"),
    [
        (0, 0, 0),
        (5_000_000, 100_000, 0),
        (8_333_333, 299_999, 0),
        (8_333_334, 300_000, 0),
        (8_333_350, 300_001, 1),
        (36_800_000, 4_456_000, 4_156_000),
    ],
)
def test_salaries_reduction_is_capped_per_case(nci: int, assessed: int, payable: int) -> None:
    res = _salaries(13_200_000 + nci, year_of_assessment="2025/26")
    assert res["tax_before_reduction_cents"] == assessed
    assert res["tax_reduction_cents"] == assessed - payable
    assert res["tax_payable_cents"] == payable


def test_no_reduction_for_2026_27_or_when_year_is_omitted() -> None:
    explicit = _salaries(50_000_000, allowances_cents=13_200_000, year_of_assessment="2026/27")
    omitted = _salaries(50_000_000, allowances_cents=13_200_000)
    assert explicit == omitted
    assert omitted["year_of_assessment"] == "2026/27"
    assert omitted["tax_reduction_cents"] == 0
    assert omitted["tax_payable_cents"] == omitted["tax_before_reduction_cents"] == 4_456_000


def test_explicit_allowance_still_gets_the_2025_26_reduction() -> None:
    res = _salaries(50_000_000, allowances_cents=13_200_000, year_of_assessment="2025/26")
    assert res["default_basic_allowance_applied"] is False
    assert res["tax_payable_cents"] == 4_156_000


def test_unsupported_year_is_rejected() -> None:
    with pytest.raises(ValueError):
        _salaries(50_000_000, allowances_cents=13_200_000, year_of_assessment="2024/25")
    with pytest.raises(ValueError, match="year_of_assessment"):
        engine.eval_tax("salaries", 50_000_000, year_of_assessment="2024/25")


def test_property_tax_itself_is_never_reduced() -> None:
    res = execute_tool(
        "hk_tax_eval",
        {"tax_type": "property", "year_of_assessment": "2025/26", "gross_rental_income_cents": 18_000_000},
    )
    assert res["standalone_salaries_tax_reduction_cents"] == 0
    assert res["separate_total_tax_cents"] == res["standalone_property_tax_cents"] == 2_160_000


def test_unused_salaries_reduction_never_offsets_property_tax() -> None:
    # HK$50,000 at 2% uses only HK$1,000 of the cap. NAV HK$144,000 is taxed at 15% in full.
    res = execute_tool(
        "hk_tax_eval",
        {
            "tax_type": "property",
            "year_of_assessment": "2025/26",
            "gross_rental_income_cents": 18_000_000,
            "salaries_net_income_before_allowances_cents": 18_200_000,
        },
    )
    assert res["standalone_salaries_tax_before_reduction_cents"] == res["standalone_salaries_tax_cents"] == 100_000
    assert res["standalone_salaries_tax_reduction_cents"] == 100_000
    assert res["standalone_salaries_tax_payable_cents"] == 0
    assert res["separate_total_tax_before_reduction_cents"] == 2_260_000
    assert res["standalone_property_tax_cents"] == 2_160_000
    assert res["separate_total_tax_payable_cents"] == res["separate_total_tax_cents"] == 2_160_000
    # PA aggregates the income first. HK$194,000 gives HK$9,000 + 14% of HK$44,000.
    assert res["pa_tax_before_reduction_cents"] == 1_516_000
    assert res["pa_tax_reduction_cents"] == 300_000
    assert res["pa_tax_payable_cents"] == res["personal_assessment_total_tax_cents"] == 1_216_000


def test_reduction_can_change_the_recommended_election() -> None:
    # Salaries HK$132,000 (no Salaries Tax after the allowance) and NAV HK$1,000,000. Property Tax is
    # HK$150,000; Personal Assessment is HK$152,000 before the reduction and HK$149,000 after it.
    case = {
        "tax_type": "property",
        "gross_rental_income_cents": 125_000_000,
        "salaries_net_income_before_allowances_cents": 13_200_000,
        "personal_allowances_cents": 13_200_000,
    }
    without = execute_tool("hk_tax_eval", {**case, "year_of_assessment": "2026/27"})
    assert without["recommended_election"] == "separate_assessments"
    assert without["personal_assessment_total_tax_cents"] == 15_200_000

    reduced = execute_tool("hk_tax_eval", {**case, "year_of_assessment": "2025/26"})
    assert reduced["separate_total_tax_cents"] == 15_000_000
    assert reduced["personal_assessment_total_tax_cents"] == 14_900_000
    assert reduced["recommended_election"] == "personal_assessment"
    assert reduced["election_savings_cents"] == 100_000


def test_profits_tax_reduction_and_two_tier_savings_after_it() -> None:
    def profits(amount: int, year: str) -> dict:
        return execute_tool(
            "hk_tax_eval",
            {"tax_type": "profits_corp", "gross_or_profits_cents": amount, "year_of_assessment": year},
        )

    # HK$3,000,000: HK$165,000 + 16.5% x HK$1,000,000 = HK$330,000
    large = profits(300_000_000, "2025/26")
    assert large["tax_before_reduction_cents"] == 33_000_000
    assert large["tax_payable_cents"] == 32_700_000
    assert large["two_tier_savings_cents"] == 16_500_000

    # HK$20,000: HK$1,650 two-tier vs HK$3,300 flat, so after the reduction HK$0 vs HK$300
    small = profits(2_000_000, "2025/26")
    assert small["tax_payable_cents"] == 0
    assert small["tax_reduction_cents"] == 165_000
    assert small["two_tier_savings_cents"] == 30_000

    assert profits(300_000_000, "2026/27")["tax_payable_cents"] == 33_000_000
