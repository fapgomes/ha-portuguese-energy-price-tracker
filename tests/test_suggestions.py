"""Tests for the values suggested in the config and options forms."""
from __future__ import annotations

import pytest

from pept.suggestions import grid_import_sensor, has_reduced_vat, invoice_suggestions

DASHBOARD = "sensor.dashboard_grid"
PLENITUDE = {"energy_sensor": "sensor.grid", "cycle_start_day": 21, "price_adjustment": 0.018}


def grid(sensor):
    return {"type": "grid", "stat_energy_from": sensor}


@pytest.mark.parametrize("power, expected", [
    ("3.45", True), ("6.9", True), ("10.35", False), (None, False),
])
def test_has_reduced_vat(power, expected):
    assert has_reduced_vat(power) is expected


@pytest.mark.parametrize("sources, expected", [
    ([{"type": "solar", "stat_energy_from": "sensor.pv"}, grid("sensor.grid")], "sensor.grid"),
    # Before the unified grid source of recent Home Assistant versions
    ([{"type": "grid", "flow_from": [{"stat_energy_from": "sensor.grid"}], "flow_to": []}], "sensor.grid"),
    ([grid("sensor.grid"), grid(None)], "sensor.grid"),
    # One meter per period: none of them has the whole consumption
    ([grid("sensor.peak"), grid("sensor.off_peak")], None),
    # An external statistic is not an entity
    ([grid("opower:grid")], None),
    ([], None),
])
def test_grid_import_sensor(sources, expected):
    assert grid_import_sensor({"energy_sources": sources}) == expected


def test_grid_import_sensor_without_a_dashboard():
    assert grid_import_sensor(None) is None


def test_first_entry_gets_the_dashboard_sensor():
    result = invoice_suggestions({}, [], "6.9", DASHBOARD)
    assert (result["energy_sensor"], result.get("cycle_start_day")) == (DASHBOARD, None)


def test_other_entries_come_before_the_dashboard():
    """The adjustment comes from one provider's invoice, so it is not copied."""
    result = invoice_suggestions({}, [{}, PLENITUDE], "6.9", DASHBOARD)
    assert result == {"energy_sensor": "sensor.grid", "cycle_start_day": 21}


def test_nothing_is_suggested_without_a_power_that_has_reduced_vat():
    for power in (None, "10.35"):
        assert invoice_suggestions({}, [PLENITUDE], power, DASHBOARD) == {}


def test_own_values_are_kept():
    current = {"energy_sensor": "sensor.mine", "cycle_start_day": 5, "price_adjustment": 0.01}
    assert invoice_suggestions(current, [PLENITUDE], "6.9", DASHBOARD) == current


def test_a_sensor_cleared_on_purpose_is_not_suggested_again():
    current = {"contracted_power": "6.9", "energy_sensor": None, "cycle_start_day": 5}
    assert invoice_suggestions(current, [PLENITUDE], "6.9", DASHBOARD) == current


def test_changing_to_a_power_with_reduced_vat_suggests_the_sensor():
    current = {"contracted_power": "10.35", "energy_sensor": None, "cycle_start_day": 1}
    result = invoice_suggestions(current, [], "6.9", DASHBOARD)
    assert result["energy_sensor"] == DASHBOARD
