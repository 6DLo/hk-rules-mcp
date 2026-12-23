"""Issue #108: `hk_tax_eval` salaries defaults an omitted allowance to the year's basic allowance."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402


def _salaries(**extra: object) -> dict:
    return execute_tool("hk_tax_eval", {"tax_type": "salaries", "gross_or_profits_cents": 50_000_000, **extra})


def test_omitted_allowance_defaults_to_2026_27_basic_allowance() -> None:
    res = _salaries()
    assert res["allowances_cents"] == 14_500_000
    assert res["default_basic_allowance_applied"] is True
    assert res["default_basic_allowance_year_of_assessment"] == "2026/27"
    # HK$500,000 - HK$145,000 = HK$355,000 NCI -> 1,000 + 3,000 + 5,000 + 7,000 + 17% x 155,000 = HK$42,350
    assert res["tax_payable_cents"] == 4_235_000


def test_omitted_allowance_follows_year_of_assessment() -> None:
    res = _salaries(year_of_assessment="2025/26")
    assert res["allowances_cents"] == 13_200_000
    assert res["default_basic_allowance_year_of_assessment"] == "2025/26"
    # HK$368,000 NCI -> 16,000 + 17% x 168,000 = HK$44,560, less the HK$3,000 one-off reduction
    assert res["tax_before_reduction_cents"] == 4_456_000
    assert res["tax_payable_cents"] == 4_156_000


def test_explicit_zero_allowance_is_honoured() -> None:
    res = _salaries(allowances_cents=0)
    assert res["allowances_cents"] == 0
    assert res["default_basic_allowance_applied"] is False
    assert "default_basic_allowance_year_of_assessment" not in res
    assert res["tax_payable_cents"] == 6_700_000


def test_explicit_allowance_is_unchanged() -> None:
    res = _salaries(allowances_cents=13_200_000, year_of_assessment="2026/27")
    assert res["allowances_cents"] == 13_200_000
    assert res["default_basic_allowance_applied"] is False


def test_profits_tax_has_no_allowance_fields() -> None:
    res = execute_tool("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": 300_000_000})
    assert "default_basic_allowance_applied" not in res
