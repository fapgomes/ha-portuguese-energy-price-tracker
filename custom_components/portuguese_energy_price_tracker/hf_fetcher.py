"""HuggingFace Data Fetcher for Energy Price Tracker.

Fetches OMIE market prices, provider constants, and provider catalog
from Tiago Felícia's HuggingFace space.

Data Source Credits:
    The data is maintained by Tiago Felícia at:
    https://huggingface.co/spaces/tiagofelicia/simulador-tarifarios-eletricidade

    Special thanks to Tiago Felícia for collecting and maintaining accurate
    energy price data for multiple Portuguese providers and making it
    freely available to the community.
"""
from __future__ import annotations

import asyncio
import csv
import json
import logging
import time
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any

import aiohttp
from homeassistant.util import dt as dt_util
from homeassistant.util.file import write_utf8_file

from .pricing import TariffFlags

_LOGGER = logging.getLogger(__name__)

HF_BASE = "https://huggingface.co/spaces/tiagofelicia/simulador-tarifarios-eletricidade/resolve/main/data/csv"
HF_MANIFEST = f"{HF_BASE}/manifest.json"
HF_OMIE_CSV = f"{HF_BASE}/OMIE_PERDAS_CICLOS.csv"
HF_CONSTANTS_CSV = f"{HF_BASE}/Constantes.csv"
HF_INDEXADOS_CSV = f"{HF_BASE}/Indexados.csv"

# manifest.json holds a hash per upstream file; it is checked at most this
# often (seconds), upstream data changes a few times a day
MANIFEST_CHECK_INTERVAL = 3600


def _is_true(value: str | None) -> bool:
    return (value or "").strip().lower() == "true"


def _write_cache(path: Path, content: str) -> None:
    """Save a downloaded file. Blocking: call it outside the event loop."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_utf8_file(str(path), content)


def _read_cache(path: Path) -> str | None:
    """Read a saved file, None if there is none. Blocking: call it outside the event loop."""
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def _parse_omie(content: str) -> dict[str, list[dict]]:
    """Parse the OMIE CSV into rows by date. Slow: call it outside the event loop."""
    rows_by_date: dict[str, list[dict]] = {}
    reader = csv.DictReader(StringIO(content))
    for row in reader:
        raw_date = (row.get("\ufeffData") or row.get("Data", "")).strip()
        if not raw_date:
            continue
        try:
            parsed = datetime.strptime(raw_date, "%m/%d/%Y")
            date_key = parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue

        rows_by_date.setdefault(date_key, []).append(row)
    return rows_by_date


class HFDataFetcher:
    """Fetches and caches data from HuggingFace."""

    def __init__(self, session: aiohttp.ClientSession, data_dir: Path):
        self.session = session
        self.data_dir = data_dir
        self._constants: dict[str, float] | None = None
        self._manifest: dict[str, Any] | None = None
        self._manifest_checked: float | None = None  # time.monotonic()
        self._omie_cache: dict[str, list[dict]] = {}  # date_key -> rows
        self._tariff_flags: dict[str, TariffFlags] | None = None  # provider -> flags
        self._omie_loaded = False

    async def _fetch_url(self, url: str, cache_name: str, max_retries: int = 3) -> str:
        """Fetch a URL with retry logic and local disk caching."""
        cache_path = self.data_dir / cache_name

        for attempt in range(max_retries):
            try:
                async with self.session.get(
                    url, timeout=aiohttp.ClientTimeout(total=60), allow_redirects=True
                ) as response:
                    if response.status != 200:
                        raise Exception(f"HTTP {response.status} fetching {url}")
                    content = await response.text()
                    await asyncio.to_thread(_write_cache, cache_path, content)
                    return content
            except Exception as err:
                if attempt == max_retries - 1:
                    cached = await asyncio.to_thread(_read_cache, cache_path)
                    if cached is not None:
                        _LOGGER.warning(f"Using cached {cache_name} after fetch failure: {err}")
                        return cached
                    raise
                wait_time = 2 ** attempt
                _LOGGER.warning(f"Retry {attempt+1}/{max_retries} for {cache_name}: {err}")
                await asyncio.sleep(wait_time)

    @staticmethod
    def _strip_bom(content: str) -> str:
        """Remove BOM from content if present."""
        return content.lstrip('\ufeff')

    async def fetch_constants(self) -> dict[str, float]:
        """Fetch and parse provider constants."""
        if self._constants:
            return self._constants

        content = await self._fetch_url(HF_CONSTANTS_CSV, "hf_constantes.csv")
        content = self._strip_bom(content)

        constants = {}
        reader = csv.DictReader(StringIO(content))
        for row in reader:
            name = (row.get("\ufeffconstante") or row.get("constante", "")).strip()
            value = (row.get("valor_unitário") or row.get("valor_unit\u00e1rio", "")).strip()
            if name and value:
                try:
                    constants[name] = float(value)
                except ValueError:
                    pass

        self._constants = constants
        _LOGGER.info(f"Loaded {len(constants)} constants from HuggingFace")
        return constants

    async def fetch_tariff_flags(self) -> dict[str, TariffFlags]:
        """Fetch per-provider flags (TSE/TAR included) from Indexados.csv.

        Returns: {provider_name: TariffFlags}
        """
        if self._tariff_flags:
            return self._tariff_flags

        content = await self._fetch_url(HF_INDEXADOS_CSV, "hf_indexados.csv")
        content = self._strip_bom(content)

        flags: dict[str, TariffFlags] = {}
        reader = csv.DictReader(StringIO(content))
        for row in reader:
            nome = (row.get("nome") or "").strip()
            if nome and nome not in flags:
                flags[nome] = TariffFlags(
                    tse_included=_is_true(row.get("financiamento_tse_incluido")),
                    tar_included=_is_true(row.get("tar_incluida_energia")),
                )

        self._tariff_flags = flags
        _LOGGER.info(f"Loaded tariff flags for {len(flags)} providers from HuggingFace")
        return flags

    async def load_omie_data(self) -> None:
        """Fetch and parse the full OMIE CSV into memory, indexed by date."""
        if self._omie_loaded:
            return

        content = await self._fetch_url(HF_OMIE_CSV, "hf_omie_perdas_ciclos.csv")
        content = self._strip_bom(content)

        # Replaced, never changed in place: prices are calculated in a worker thread
        self._omie_cache = await asyncio.to_thread(_parse_omie, content)
        self._omie_loaded = True
        _LOGGER.info(f"Loaded OMIE data: {len(self._omie_cache)} dates")

    def get_omie_for_date(self, target_date: datetime) -> list[dict]:
        """Get OMIE rows for a specific date (must call load_omie_data first)."""
        date_key = target_date.strftime("%Y-%m-%d")
        return self._omie_cache.get(date_key, [])

    def get_month_to_date_rows(self, target_date: datetime) -> list[dict]:
        """OMIE rows from the 1st of target_date's month up to and including target_date."""
        rows: list[dict] = []
        for day in range(1, target_date.day + 1):
            date_key = f"{target_date.year:04d}-{target_date.month:02d}-{day:02d}"
            rows.extend(self._omie_cache.get(date_key, []))
        return rows

    def get_year_rows(self, year: int) -> list[dict]:
        """All OMIE rows of a calendar year."""
        prefix = f"{year:04d}-"
        return [
            row
            for date_key, rows in self._omie_cache.items()
            if date_key.startswith(prefix)
            for row in rows
        ]

    async def _fetch_manifest(self) -> dict[str, Any] | None:
        """Fetch manifest.json once, without retries; None on failure."""
        try:
            async with self.session.get(
                HF_MANIFEST, timeout=aiohttp.ClientTimeout(total=30), allow_redirects=True
            ) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}")
                return json.loads(await response.text())
        except Exception as err:
            _LOGGER.debug(f"Could not check HuggingFace manifest: {err}")
            return None

    async def refresh_if_changed(self, force: bool = False) -> bool:
        """Drop the cached files whose hash in manifest.json changed.

        They are fetched again on next use. Returns True if anything was
        dropped. If the manifest cannot be fetched, the current data is kept.
        """
        now = time.monotonic()
        if (
            not force
            and self._manifest_checked is not None
            and now - self._manifest_checked < MANIFEST_CHECK_INTERVAL
        ):
            return False
        self._manifest_checked = now

        manifest = await self._fetch_manifest()
        if manifest is None:
            return False
        previous, self._manifest = self._manifest, manifest
        if previous is None:
            return False

        changed = [
            key
            for key in ("Constantes", "Indexados", "OMIE_PERDAS_CICLOS")
            if manifest.get(key) != previous.get(key)
        ]
        if "Constantes" in changed:
            self._constants = None
        if "Indexados" in changed:
            self._tariff_flags = None
        if "OMIE_PERDAS_CICLOS" in changed:
            self._omie_loaded = False
        if changed:
            _LOGGER.info(f"HuggingFace data changed ({', '.join(changed)}), reloading")
        return bool(changed)

    def invalidate_cache(self):
        """Clear all cached data to force re-fetch."""
        self._constants = None
        self._manifest = None
        self._manifest_checked = None
        self._tariff_flags = None
        self._omie_cache = {}
        self._omie_loaded = False
