"""VAT rate and price options applied to a day's prices.

In mainland Portugal, contracts up to 6.9 kVA pay the reduced VAT rate on the
first 200 kWh of each 30 days, and the normal rate above that. Pure functions,
without Home Assistant dependencies.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

REDUCED_VAT = 6
REDUCED_VAT_MAX_KVA = 6.9
REDUCED_KWH_PER_30_DAYS = 200


def cycle_bounds(today: date, start_day: int) -> tuple[date, date]:
    """First day of the billing cycle holding today, and of the next one.

    start_day must exist in every month (1-28).
    """
    start = today.replace(day=start_day)
    if today < start:
        start = (today.replace(day=1) - timedelta(days=1)).replace(day=start_day)
    end = (start.replace(day=1) + timedelta(days=32)).replace(day=start_day)
    return start, end


def allowance_kwh(start: date, end: date) -> float:
    """Energy charged at the reduced rate in the cycle [start, end[."""
    return REDUCED_KWH_PER_30_DAYS * (end - start).days / 30


def effective_vat(normal: float, used_kwh: float | None, allowance: float) -> float:
    """VAT rate (%) of the next kWh. Unknown consumption pays the normal rate."""
    if used_kwh is None or used_kwh >= allowance:
        return normal
    return min(normal, REDUCED_VAT)


def apply_price_options(
    prices: list[dict[str, Any]],
    adjustment: float,
    vat: float,
    next_cycle: tuple[date, float] | None = None,
) -> list[dict[str, Any]]:
    """Copy prices, adding adjustment (€/kWh, without VAT) and the price with VAT.

    next_cycle is the first day of the next billing cycle and its VAT rate; the
    prices from that day on use it instead of vat.
    """
    result = []
    for p in prices:
        price = p["price"] + adjustment
        spot = p.get("spot_price")
        rate = vat
        if next_cycle and date.fromisoformat(p["datetime"][:10]) >= next_cycle[0]:
            rate = next_cycle[1]
        result.append({
            **p,
            "price": round(price, 5),
            "price_w_vat": round(price * (1 + rate / 100), 5),
            "provider_price": round(p["provider_price"] + adjustment, 5),
            "spot_price": round(spot + adjustment, 5) if spot is not None else None,
        })
    return result
