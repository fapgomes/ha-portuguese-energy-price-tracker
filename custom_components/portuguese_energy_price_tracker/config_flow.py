"""Config flow for Energy Price Tracker integration."""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
import homeassistant.helpers.config_validation as cv

from .const import (
    CONF_CONTRACTED_POWER,
    CONF_CYCLE_START_DAY,
    CONF_DISPLAY_NAME,
    CONF_ENABLE_DEBUG,
    CONF_ENERGY_SENSOR,
    CONF_INCLUDE_VAT,
    CONF_PRICE_ADJUSTMENT,
    CONF_PROVIDER,
    CONF_TARIFF,
    CONF_VAT,
    CONTRACTED_POWERS,
    DEFAULT_CYCLE_START_DAY,
    DEFAULT_ENABLE_DEBUG,
    DEFAULT_INCLUDE_VAT,
    DEFAULT_PRICE_ADJUSTMENT,
    DEFAULT_VAT,
    DOMAIN,
    PROVIDERS,
    TARIFF_NAMES,
)
from .suggestions import async_dashboard_sensor, has_reduced_vat, invoice_suggestions

_LOGGER = logging.getLogger(__name__)


def _power_schema(suggested: str | None) -> dict:
    """Contracted power field; it may be left empty."""
    return {
        vol.Optional(
            CONF_CONTRACTED_POWER,
            description={"suggested_value": suggested},
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[
                    selector.SelectOptionDict(value=power, label=f"{power} kVA")
                    for power in CONTRACTED_POWERS
                ],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
    }


def _invoice_schema(current: Mapping[str, Any], power: str | None) -> dict:
    """Fields that bring the price closer to the invoice, filled with the current values."""
    reduced_vat = {
        # Not a default: a default would come back when the user clears the field
        vol.Optional(
            CONF_ENERGY_SENSOR,
            description={"suggested_value": current.get(CONF_ENERGY_SENSOR)},
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="energy")
        ),
        vol.Optional(
            CONF_CYCLE_START_DAY,
            default=current.get(CONF_CYCLE_START_DAY, DEFAULT_CYCLE_START_DAY),
        ): vol.All(vol.Coerce(int), vol.Range(min=1, max=28)),
    }
    if power is not None and not has_reduced_vat(power):
        reduced_vat = {}
    return {
        **reduced_vat,
        vol.Optional(
            CONF_PRICE_ADJUSTMENT,
            default=current.get(CONF_PRICE_ADJUSTMENT, DEFAULT_PRICE_ADJUSTMENT),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=-0.1,
                max=0.1,
                step="any",
                unit_of_measurement="€/kWh",
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
    }


def _other_entries(hass, entry_id: str | None = None) -> list[Mapping[str, Any]]:
    """Data of the integration's other entries."""
    return [
        entry.data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.entry_id != entry_id
    ]


def _suggested_power(current: Mapping[str, Any], others: list[Mapping[str, Any]]) -> str | None:
    """Contracted power of the entry, or else the one of another entry."""
    return next(
        (data[CONF_CONTRACTED_POWER] for data in (current, *others) if data.get(CONF_CONTRACTED_POWER)),
        None,
    )


class EnergyPriceTrackerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Energy Price Tracker."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._provider: str | None = None
        self._tariff: str | None = None
        self._power: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step - select provider."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._provider = user_input[CONF_PROVIDER]
            return await self.async_step_tariff()

        # Build provider selection schema
        provider_list = list(PROVIDERS.keys())

        data_schema = vol.Schema(
            {
                vol.Required(CONF_PROVIDER): vol.In(provider_list),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "provider_count": str(len(provider_list)),
            },
        )

    async def async_step_tariff(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the tariff selection step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._tariff = user_input[CONF_TARIFF]
            self._power = user_input.get(CONF_CONTRACTED_POWER)
            return await self.async_step_options()

        # Get available tariffs for selected provider
        if self._provider and self._provider in PROVIDERS:
            tariff_list = PROVIDERS[self._provider]["tariffs"]
        else:
            return self.async_abort(reason="invalid_provider")

        # Build tariff selection schema with friendly names
        tariff_options = {
            tariff: TARIFF_NAMES.get(tariff, tariff) for tariff in tariff_list
        }

        data_schema = vol.Schema(
            {
                vol.Required(CONF_TARIFF): vol.In(tariff_options),
                **_power_schema(_suggested_power({}, _other_entries(self.hass))),
            }
        )

        return self.async_show_form(
            step_id="tariff",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "provider": self._provider,
                "tariff_count": str(len(tariff_list)),
            },
        )

    async def async_step_options(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle optional configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Build final config
            config_data = {
                CONF_PROVIDER: self._provider,
                CONF_TARIFF: self._tariff,
                CONF_DISPLAY_NAME: user_input.get(
                    CONF_DISPLAY_NAME, f"{self._provider} {TARIFF_NAMES.get(self._tariff, self._tariff)}"
                ),
                CONF_VAT: user_input.get(CONF_VAT, DEFAULT_VAT),
                CONF_INCLUDE_VAT: user_input.get(CONF_INCLUDE_VAT, DEFAULT_INCLUDE_VAT),
                CONF_ENABLE_DEBUG: user_input.get(CONF_ENABLE_DEBUG, DEFAULT_ENABLE_DEBUG),
                CONF_CONTRACTED_POWER: self._power,
                CONF_ENERGY_SENSOR: user_input.get(CONF_ENERGY_SENSOR),
                CONF_CYCLE_START_DAY: user_input.get(CONF_CYCLE_START_DAY, DEFAULT_CYCLE_START_DAY),
                CONF_PRICE_ADJUSTMENT: user_input.get(CONF_PRICE_ADJUSTMENT, DEFAULT_PRICE_ADJUSTMENT),
            }

            # Check for duplicate entries
            await self.async_set_unique_id(
                f"{config_data[CONF_PROVIDER]}_{config_data[CONF_TARIFF]}"
            )
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=config_data[CONF_DISPLAY_NAME],
                data=config_data,
            )

        # Build options schema
        default_name = f"{self._provider} {TARIFF_NAMES.get(self._tariff, self._tariff)}"
        suggestions = invoice_suggestions(
            {}, _other_entries(self.hass), self._power, await async_dashboard_sensor(self.hass)
        )

        data_schema = vol.Schema(
            {
                vol.Optional(CONF_DISPLAY_NAME, default=default_name): cv.string,
                vol.Optional(CONF_VAT, default=DEFAULT_VAT): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=100)
                ),
                vol.Optional(CONF_INCLUDE_VAT, default=DEFAULT_INCLUDE_VAT): cv.boolean,
                **_invoice_schema(suggestions, self._power),
                vol.Optional(CONF_ENABLE_DEBUG, default=DEFAULT_ENABLE_DEBUG): cv.boolean,
            }
        )

        return self.async_show_form(
            step_id="options",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={
                "provider": self._provider,
                "tariff": TARIFF_NAMES.get(self._tariff, self._tariff),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for the integration."""

    def __init__(self) -> None:
        """Initialize the options flow."""
        self._power: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask for the contracted power, which decides what the next form shows."""
        if user_input is not None:
            self._power = user_input.get(CONF_CONTRACTED_POWER)
            return await self.async_step_settings()

        others = _other_entries(self.hass, self.config_entry.entry_id)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_power_schema(_suggested_power(self.config_entry.data, others))),
            last_step=False,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            # The options are merged over the entry data, so cleared fields must be saved as None
            return self.async_create_entry(
                title="",
                data={
                    **user_input,
                    CONF_CONTRACTED_POWER: self._power,
                    CONF_ENERGY_SENSOR: user_input.get(CONF_ENERGY_SENSOR),
                },
            )

        suggestions = invoice_suggestions(
            self.config_entry.data,
            _other_entries(self.hass, self.config_entry.entry_id),
            self._power,
            await async_dashboard_sensor(self.hass),
        )

        # Get current values
        current_vat = self.config_entry.data.get(CONF_VAT, DEFAULT_VAT)
        current_include_vat = self.config_entry.data.get(
            CONF_INCLUDE_VAT, DEFAULT_INCLUDE_VAT
        )
        current_enable_debug = self.config_entry.data.get(
            CONF_ENABLE_DEBUG, DEFAULT_ENABLE_DEBUG
        )

        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_VAT,
                        default=current_vat,
                    ): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
                    vol.Optional(
                        CONF_INCLUDE_VAT,
                        default=current_include_vat,
                    ): cv.boolean,
                    **_invoice_schema(suggestions, self._power),
                    vol.Optional(
                        CONF_ENABLE_DEBUG,
                        description={"suggested_value": current_enable_debug},
                    ): cv.boolean,
                }
            ),
        )

