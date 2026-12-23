"""Tests for the VAT rate and the price options."""
from __future__ import annotations

from datetime import date

import pytest

from pept.vat import allowance_kwh, apply_price_options, cycle_bounds, effective_vat

PRICE = {
    "price": 0.2, "price_w_vat": None, "provider_price": 0.14,
    "spot_price": None, "market_price": 0.1, "tar_cost": 0.06,
}


def test_cycle_bounds():
    assert cycle_bounds(date(2026, 12, 23), 21) == (date(2026, 12, 21), date(2027, 1, 21))
    assert cycle_bounds(date(2026, 12, 20), 21) == (date(2026, 11, 21), date(2026, 12, 21))
    assert cycle_bounds(date(2027, 1, 5), 21) == (date(2026, 12, 21), date(2027, 1, 21))
    assert cycle_bounds(date(2026, 3, 1), 1) == (date(2026, 3, 1), date(2026, 4, 1))


def test_allowance_is_pro_rata():
    assert allowance_kwh(date(2026, 11, 21), date(2026, 12, 21)) == 200
    assert allowance_kwh(date(2026, 10, 21), date(2026, 11, 21)) == pytest.approx(206.667, abs=0.001)


def test_effective_vat():
    assert effective_vat(23, 163, 206.67) == 6
    assert effective_vat(23, 206.67, 206.67) == 23
    assert effective_vat(23, None, 206.67) == 23
    assert effective_vat(0, 10, 200) == 0  # never raises a lower configured rate


def test_apply_price_options():
    out = apply_price_options([PRICE], 0.018, 6)[0]
    assert out["provider_price"] == 0.158
    assert out["price"] == 0.218
    assert out["price_w_vat"] == 0.23108
    assert out["spot_price"] is None
    assert (out["market_price"], out["tar_cost"]) == (0.1, 0.06)


def test_spot_price_is_adjusted_when_present():
    assert apply_price_options([{**PRICE, "spot_price": 0.25}], -0.01, 23)[0]["spot_price"] == 0.24


def test_next_cycle_has_its_own_rate():
    """On the last day of a cycle, tomorrow's prices belong to the next one."""
    prices = [
        {**PRICE, "datetime": "2026-12-20T23:45:00+00:00"},
        {**PRICE, "datetime": "2026-12-21T00:00:00+00:00"},
    ]
    out = apply_price_options(prices, 0, 23, next_cycle=(date(2026, 12, 21), 6))
    assert [p["price_w_vat"] for p in out] == [0.246, 0.212]


def test_input_is_not_modified():
    """The dicts live in a cache shared by all config entries."""
    source = [dict(PRICE)]
    apply_price_options(source, 0.018, 6)
    assert source == [PRICE]


def test_vat_is_applied_before_rounding():
    """As in 2.4.1: 0.123456 * 1.23 = 0.15185, but 0.12346 * 1.23 = 0.15186."""
    out = apply_price_options([{**PRICE, "price": 0.123456}], 0, 23)[0]
    assert (out["price"], out["price_w_vat"]) == (0.12346, 0.15185)
