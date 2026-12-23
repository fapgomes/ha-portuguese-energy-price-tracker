"""Tests for the consumption of the billing cycle and the VAT rate it leads to."""
from __future__ import annotations

import asyncio
import logging
from datetime import date

import pytest

from pept import consumption
from pept.consumption import CycleVat, sum_cycle_kwh

TODAY = date(2026, 12, 23)


def test_sum_cycle_kwh():
    rows = [
        {"start": 50, "change": 9.0}, {"start": 100, "change": 1.5},
        {"start": 200, "change": None}, {"start": 300, "change": 2.0},
    ]
    assert sum_cycle_kwh(rows, 100) == 3.5


def test_new_cycle_without_rows_counts_as_zero():
    assert sum_cycle_kwh([{"start": 50, "change": 9.0}], 100) == 0


def test_no_statistics_at_all_is_unknown():
    assert sum_cycle_kwh([], 100) is None


def test_negative_changes_are_ignored():
    """A meter reset must not give allowance back."""
    assert sum_cycle_kwh([{"start": 100, "change": -500.0}, {"start": 200, "change": 2.0}], 100) == 2.0


@pytest.fixture
def rate(monkeypatch):
    """Return the rate of a CycleVat (23 %, day 21) for each successive reading."""
    cycle_vat = CycleVat(23, "sensor.grid", 21)

    def _rate(reading):
        async def read(hass, entity_id, cycle_start):
            assert (entity_id, cycle_start) == ("sensor.grid", date(2026, 12, 21))
            if isinstance(reading, Exception):
                raise reading
            return reading

        monkeypatch.setattr(consumption, "async_cycle_kwh", read)
        return asyncio.run(cycle_vat.async_rates(None, TODAY))[0]

    return _rate


def test_rate_follows_the_allowance(rate):
    assert rate(27.4) == 6
    assert rate(206.0) == 6
    assert rate(207.0) == 23  # 31-day cycle: 206.67 kWh


def test_unknown_consumption_uses_the_normal_rate_and_warns_once(rate, caplog):
    caplog.set_level(logging.WARNING)
    assert rate(None) == 23
    assert rate(None) == 23
    assert caplog.text.count("sensor.grid") == 1


def test_failed_query_uses_the_normal_rate(rate, caplog):
    assert rate(27.4) == 6
    assert rate(RuntimeError("database is locked")) == 23
    assert "database is locked" in caplog.text


def test_warns_again_after_recovering(rate, caplog):
    caplog.set_level(logging.WARNING)
    rate(None), rate(10.0), rate(None)
    assert caplog.text.count("sensor.grid") == 2


@pytest.mark.parametrize("used, expected", [(250.0, (23, 6)), (10.0, (6, 6)), (None, (23, 23))])
def test_next_cycle_starts_with_a_new_allowance(monkeypatch, used, expected):
    """Unless the consumption is unknown, when the normal rate applies throughout."""
    async def read(hass, entity_id, cycle_start):
        return used

    monkeypatch.setattr(consumption, "async_cycle_kwh", read)
    vat, next_cycle = asyncio.run(
        CycleVat(23, "sensor.grid", 21).async_rates(None, date(2026, 12, 20))
    )
    assert next_cycle[0] == date(2026, 12, 21)
    assert (vat, next_cycle[1]) == expected
