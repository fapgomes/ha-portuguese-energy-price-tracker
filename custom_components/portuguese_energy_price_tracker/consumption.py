"""Grid consumption of the billing cycle, and the VAT rate it leads to."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

from .vat import allowance_kwh, cycle_bounds, effective_vat

_LOGGER = logging.getLogger(__name__)


def sum_cycle_kwh(rows: list[dict[str, Any]], cycle_start_ts: float) -> float | None:
    """Sum the hourly changes since cycle_start_ts; None when there are no statistics at all."""
    if not rows:
        return None
    return sum(max(r.get("change") or 0, 0) for r in rows if r["start"] >= cycle_start_ts)


async def async_cycle_kwh(hass, entity_id: str, cycle_start: date) -> float | None:
    """Energy counted by entity_id since cycle_start, from the recorder's long-term statistics."""
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.statistics import statistics_during_period

    start = dt_util.as_local(datetime(cycle_start.year, cycle_start.month, cycle_start.day))
    stats = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        # One day earlier, so that a cycle that has just started still returns rows
        start - timedelta(days=1),
        None,
        {entity_id},
        "hour",
        {"energy": "kWh"},
        {"change"},
    )
    return sum_cycle_kwh(stats.get(entity_id, []), start.timestamp())


class CycleVat:
    """VAT rate of the current price, from the energy used in the billing cycle."""

    def __init__(self, normal: float, entity_id: str, start_day: int) -> None:
        """Initialize with the normal rate, the import energy sensor and the cycle's first day."""
        self._normal = normal
        self._entity_id = entity_id
        self._start_day = start_day
        self._warned = False

    async def async_rates(self, hass, today: date) -> tuple[float, tuple[date, float]]:
        """Return the rate (%) in force, and the next cycle's first day and rate.

        Both are the normal rate when the consumption is unknown.
        """
        start, end = cycle_bounds(today, self._start_day)
        reason = "it has no long-term statistics"
        try:
            used = await async_cycle_kwh(hass, self._entity_id, start)
        except Exception as err:  # noqa: BLE001 - prices must be published regardless
            used, reason = None, str(err)

        if used is None:
            if not self._warned:
                _LOGGER.warning(
                    "Cannot read the consumption of %s (%s); using the normal VAT rate",
                    self._entity_id, reason,
                )
            self._warned = True
        else:
            self._warned = False
        allowance = allowance_kwh(start, end)
        next_used = None if used is None else 0
        return (
            effective_vat(self._normal, used, allowance),
            (end, effective_vat(self._normal, next_used, allowance)),
        )
