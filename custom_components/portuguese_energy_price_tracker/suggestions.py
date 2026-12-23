"""Values suggested in the config and options forms."""
from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from .vat import REDUCED_VAT_MAX_KVA

_LOGGER = logging.getLogger(__name__)

# As in const.py, which cannot be imported without Home Assistant
_POWER = "contracted_power"
_SENSOR = "energy_sensor"
_START_DAY = "cycle_start_day"


def has_reduced_vat(power: str | None) -> bool:
    """Whether a contract with this power (kVA) has the reduced VAT rate."""
    return power is not None and float(power) <= REDUCED_VAT_MAX_KVA


def grid_import_sensor(prefs: Mapping[str, Any] | None) -> str | None:
    """Grid import sensor of the Energy dashboard; None unless there is exactly one."""
    found = set()
    for source in (prefs or {}).get("energy_sources", []):
        if source.get("type") != "grid":
            continue
        # Older Home Assistant versions keep a list of meters in flow_from
        for meter in (source, *source.get("flow_from", [])):
            if statistic := meter.get("stat_energy_from"):
                found.add(statistic)
    if len(found) != 1:
        return None
    sensor = found.pop()
    return sensor if sensor.startswith("sensor.") else None


async def async_dashboard_sensor(hass) -> str | None:
    """Grid import sensor of the Energy dashboard, if it is set up."""
    if "energy" not in hass.config.components:
        return None
    try:
        from homeassistant.components.energy.data import async_get_manager

        return grid_import_sensor((await async_get_manager(hass)).data)
    except Exception as err:  # noqa: BLE001 - only a suggestion, the form must open regardless
        _LOGGER.debug("Cannot read the Energy dashboard settings: %r", err)
        return None


def invoice_suggestions(
    current: Mapping[str, Any],
    others: Iterable[Mapping[str, Any]],
    power: str | None,
    dashboard_sensor: str | None,
) -> dict[str, Any]:
    """Values to fill the invoice fields with, from an entry's current ones.

    Without a sensor, and when the contract has just been said to have the reduced
    VAT rate, suggest the sensor and the cycle of another entry, or else the sensor
    of the Energy dashboard. A sensor cleared later is not suggested again.
    """
    values = dict(current)
    if (
        values.get(_SENSOR)
        or not has_reduced_vat(power)
        or has_reduced_vat(values.get(_POWER))
    ):
        return values
    for other in others:
        if other.get(_SENSOR):
            values[_SENSOR] = other[_SENSOR]
            if other.get(_START_DAY):
                values[_START_DAY] = other[_START_DAY]
            return values
    if dashboard_sensor:
        values[_SENSOR] = dashboard_sensor
    return values
