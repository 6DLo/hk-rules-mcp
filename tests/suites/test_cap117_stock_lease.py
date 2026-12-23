"""Issue #144: Cap. 117 Head 2 (stock) and Head 1(2) (lease) duty against the published GovHK rates.

Expected amounts are computed here from the rate table, not from the engine:
https://www.gov.hk/en/residents/taxes/stamp/stamp_duty_rates.htm
"""

from __future__ import annotations

from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool

# Lease band code -> duty rate in basis points.
LEASE_RATE_BPS = {0: 25, 1: 25, 2: 50, 3: 100}


def _ceil_div(num: int, den: int) -> int:
    return -(-num // den)


def _stamp(kind: str, cents: int, extra: int) -> dict[str, Any]:
    return execute_tool(
        "hk_stamp_duty_eval",
        {
            "instrument_type": kind,
            "consideration_cents": cents,
            "execution_date": "2026-03-01",
            "secondary_cents_or_band": extra,
        },
    )


@pytest.mark.parametrize("band", sorted(LEASE_RATE_BPS))
def test_lease_duty_equals_the_published_two_step_rounding(band: int) -> None:
    """Note 1 rounds the rent up to HK$100 first; the engine skips that step and must still agree."""
    for rent in [*range(0, 120_001, 777), 9_999, 10_000, 10_001, 20_001, 40_001, 1_000_100, 24_000_001]:
        rent_hk100 = _ceil_div(rent, 10_000)
        duty_dollars = _ceil_div(rent_hk100 * LEASE_RATE_BPS[band], 100)
        assert _stamp("lease", rent, band)["duty_cents"] == duty_dollars * 100, (rent, band)


def test_lease_term_band_step_ups() -> None:
    for rent, one_year_step, three_year_step in (
        (10_000, False, False),
        (10_001, False, True),
        (20_000, False, True),
        (20_001, True, True),
        (12_000_000, True, True),
    ):
        uncertain, one, three, over = (_stamp("lease", rent, band)["duty_cents"] for band in range(4))
        assert uncertain == one
        assert (one < three) is one_year_step, rent
        assert (three < over) is three_year_step, rent


def test_stock_duty_rounds_each_note_up_separately() -> None:
    for price, nav, note_dollars in (
        (0, 0, 0),
        (1, 0, 1),
        (99_999, 0, 1),
        (100_000, 0, 1),
        (100_001, 0, 2),
        (100_000, 100_001, 2),
        (100_000_000, 0, 1_000),
    ):
        res = _stamp("stock", price, nav)
        assert res["tax_base_cents"] == max(price, nav)
        assert res["buyer_note_cents"] == res["seller_note_cents"] == note_dollars * 100
        assert res["duty_cents"] == 2 * note_dollars * 100 + 500
