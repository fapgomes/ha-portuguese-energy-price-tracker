# Portuguese Energy Price Tracker for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)
[![GitHub Release](https://img.shields.io/github/release/fapgomes/ha-portuguese-energy-price-tracker.svg)](https://github.com/fapgomes/ha-portuguese-energy-price-tracker/releases)
[![License](https://img.shields.io/github/license/fapgomes/ha-portuguese-energy-price-tracker.svg)](https://github.com/fapgomes/ha-portuguese-energy-price-tracker/blob/main/LICENSE)

A Home Assistant custom integration that tracks real-time electricity prices for Portuguese energy providers. Calculates hourly prices from OMIE market data using provider-specific formulas.

> **Note:** This is a fork of [joaofernandes/portuguese_energy_price_tracker_ha_integration](https://github.com/joaofernandes/portuguese_energy_price_tracker_ha_integration) with an expanded data source and additional providers.

## Features

- **Real-time Energy Prices**: Calculates electricity prices from OMIE market data + provider formulas
- **19 Providers**: Supports all major Portuguese indexed energy providers
- **Current & Future Data**: Access current prices, today's min/max, tomorrow's prices (available after ~13h)
- **Multi-tariff Support**: Simples, Bi-horário, Tri-horário and high-voltage tariffs
- **VAT Flexibility**: Configurable VAT rate (default 23%) with automatic price calculations
- **Smart Caching**: 1-hour cache with local file fallback for offline reliability
- **Active Provider Routing**: Generic sensors that follow your selected provider
- **Manual Refresh Service**: Force data updates with optional historical date lookup

## Supported Providers

| Provider | Type | Tariffs |
|----------|------|---------|
| Alfa Energia \| ALFA POWER INDEX BTN | Quarto-horário | Simples, Bi, Tri |
| Coopérnico \| Único | Quarto-horário | Simples, Bi, Tri |
| EDP \| Eletricidade Indexada Horária | Quarto-horário | Simples, Bi, Tri |
| EDP \| Eletricidade Indexada Média | Média | Simples, Bi, Tri |
| Endesa \| Tarifa Indexada | Média | Simples, Bi |
| EZU \| Indexada | Quarto-horário | Simples, Bi, Tri |
| G9 \| Smart Dynamic SPOT 8! | Quarto-horário | Simples, Bi, Tri |
| Galp \| Plano Flexível / Dinâmico | Quarto-horário | Simples, Bi, Tri |
| Goldenergy \| Tarifário Indexado 100% | Média | Simples |
| **Ibelectra \| Solução Amigo** | Média | Simples, Bi, Tri HV |
| **Ibelectra \| Solução Família** | Média | Simples, Bi, Tri HV |
| Iberdrola \| Simples Indexado | Média | Simples |
| Iberdrola \| Simples Indexado Dinâmico | Quarto-horário | Simples |
| **Luzboa \| BTN SPOTDEF** | Média | Simples, Bi, Tri |
| **LUZiGÁS \| Super Lig Index** | Média | Simples, Bi, Tri |
| Meo Energia \| Tarifa Dinâmica | Quarto-horário | Simples, Bi, Tri HV |
| Plenitude \| Tendência | Quarto-horário | Simples |
| Repsol \| Leve PRO Sem Mais | Quarto-horário | Simples, Bi, Tri |
| Repsol \| Leve Sem Mais | Quarto-horário | Simples, Bi, Tri |

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click on "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add this repository URL: `https://github.com/fapgomes/ha-portuguese-energy-price-tracker`
6. Select category: "Integration"
7. Click "Add"
8. Find "Portuguese Energy Price Tracker" in HACS and click "Download"
9. **Restart Home Assistant** (required, not just reload)

### Manual Installation

1. Download the latest release from [GitHub releases](https://github.com/fapgomes/ha-portuguese-energy-price-tracker/releases)
2. Copy the `custom_components/portuguese_energy_price_tracker` folder to your `custom_components` directory
3. Restart Home Assistant

### Migrating from the original integration

If you already have [joaofernandes/portuguese_energy_price_tracker_ha_integration](https://github.com/joaofernandes/portuguese_energy_price_tracker_ha_integration) installed:

1. In HACS, remove the original integration (this only removes files, not your config/data)
2. Add this fork as a custom repository (see above)
3. Install and restart HA
4. Your existing config entries and sensor history are preserved
5. Provider names are automatically migrated (migration v7)

## Configuration

### Via UI

1. Go to **Settings** > **Devices & Services**
2. Click **+ Add Integration**
3. Search for "Portuguese Energy Price Tracker"
4. Follow the configuration flow:
   - **Provider**: Select your energy provider
   - **Tariff**: Choose your tariff plan
   - **Contracted Power**: Optional; up to 6.9 kVA, the next form suggests the settings for the reduced VAT
   - **Display Name**: Custom name for this configuration (optional)
   - **VAT Rate**: VAT percentage (default: 23)

### Matching Your Invoice

Two optional settings, available on setup and under **Configure**, bring the price closer to what you are billed:

- **Reduced VAT**: in mainland Portugal, contracts up to 6.9 kVA pay 6% VAT on the first 200 kWh of each 30 days, and the normal rate above that. Choose your **grid import energy sensor** (it needs long-term statistics, as in the Energy dashboard) and the **first day of the billing cycle**. If you fill in the **contracted power**, the sensor is suggested from your Energy dashboard; when another tariff is already set up, its sensor and day are suggested instead. The sensors with VAT use 6% until the cycle's allowance is used; the change then applies to the whole day's prices shown, including the hours already past. Without a sensor, the VAT rate is fixed.
- **Price adjustment**: an amount in €/kWh, without VAT, added to the energy price. To work it out, subtract the average `provider_price` of the invoice period from the energy price on the invoice.

If the consumption cannot be read, the normal VAT rate is used and a warning is logged. Cost already recorded by the Energy dashboard is not recalculated, and fixed charges (power, taxes, audiovisual contribution) are not included.

### Multiple Providers

You can add multiple instances for different providers or tariffs. Each instance creates its own set of sensors. Use the **Active Energy Provider** select entity to switch between providers in the generic routing sensors.

## Sensors

### Generic Routing Sensors (Active Provider)

These sensors automatically reflect the currently selected provider's data:

| Sensor | Entity ID |
|--------|-----------|
| Active Provider Current Price | `sensor.active_provider_current_price` |
| Active Provider Current Price with VAT | `sensor.active_provider_current_price_with_vat` |
| Active Provider Today Max/Min Price | `sensor.active_provider_today_max_price` etc. |
| Active Provider Tomorrow Max/Min Price | `sensor.active_provider_tomorrow_max_price` etc. |
| Active Provider All Prices | `sensor.active_provider_all_prices` |

**Provider Selection:** `select.active_energy_provider`

### Provider-Specific Sensors

For each configured instance:

- **Current Price** / **Current Price with VAT**
- **Today's Max/Min Price** (with and without VAT)
- **Tomorrow's Max/Min Price** (with and without VAT) — includes `data_available` attribute
- **Today Prices** / **Tomorrow Prices** / **All Prices** — full price arrays in attributes

### Tomorrow Sensors

Tomorrow's prices are typically published after ~13h. Before that, these sensors show "Unknown" with attribute `data_available: false`. This is expected behaviour.

### Price Composition

Each 15-minute price follows the upstream simulator:

- `price` = provider component + TAR energy for the period + TSE financing (unless the provider already includes it), without VAT
- `price_w_vat` = `price` with the configured VAT

Each entry in the price arrays (and the Current Price sensors, including the Active Provider ones) also exposes:

| Attribute | Description |
|-----------|-------------|
| `provider_price` | Provider component only (no TAR, TSE or VAT) |
| `tar_cost` | TAR energy for the interval's period (no VAT) |
| `period` | Tariff period of the interval: `S`, `V` (vazio), `F` (fora de vazio), `C` (cheias), `P` (ponta) |
| `market_price` | OMIE price of the interval (€/kWh) |
| `spot_price` | "Média" tariffs only: the full price if it followed the interval's OMIE |

"Média" tariffs are billed on the average OMIE of the month, so their `price` uses the month-to-date average and only changes with the period's TAR. Quarter-hourly tariffs follow the OMIE of each interval.

## Services

### `portuguese_energy_price_tracker.refresh_data`

Recalculate the prices of all configured tariffs. The sensors are updated with today and tomorrow, and the prices are returned as a service response.

| Parameter | Required | Description |
|-----------|----------|-------------|
| `date` | No | Return the prices of this date (YYYY-MM-DD). A date other than today does not change the sensors. Defaults to today and tomorrow. |

```yaml
# Refresh today's data
service: portuguese_energy_price_tracker.refresh_data

# Get the prices of a specific date
service: portuguese_energy_price_tracker.refresh_data
data:
  date: "2026-03-22"
response_variable: result
```

The response has one item per configured tariff:

```yaml
instances:
  - display_name: "..."
    provider: "..."
    tariff: SIMPLE
    prices: # 15-minute intervals, with the fields of the All Prices sensor
      - datetime: "2026-03-22T00:00:00+00:00"
        price: 0.12345
        price_w_vat: 0.15184
        # ...
```

`prices` is empty when there is no data for the date. If a tariff fails, its item has an `error`. `price_w_vat` uses the VAT rate that applies now, also for past dates.

## Data Source

This integration calculates prices from three data files maintained by Tiago Felícia:

| Data | Description |
|------|-------------|
| **OMIE Market Prices** | 15-minute interval OMIE prices + losses factors |
| **Provider Constants** | Margins, fees, and loss factors per provider |
| **Provider Formulas** | Calculation formulas per provider/tariff |

Source: [HuggingFace - Simulador Tarifários Eletricidade](https://huggingface.co/spaces/tiagofelicia/simulador-tarifarios-eletricidade)

The integration fetches OMIE data (updated daily), applies provider-specific formulas and constants, and calculates the final price per 15-minute interval. Refresh interval: every 5 minutes. Once an hour it checks the upstream `manifest.json` (a hash per file) and only downloads the files that changed, so tomorrow's prices (up to ~1h after publication) and the monthly averages update without restarting Home Assistant.

## Automation Examples

### Charge Battery When Price is Low

```yaml
automation:
  - alias: "Charge Battery - Low Price"
    trigger:
      - platform: numeric_state
        entity_id: sensor.active_provider_current_price_with_vat
        below: 0.15
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.battery_charger
```

### Notify When Tomorrow's Prices Are Available

```yaml
automation:
  - alias: "Tomorrow Prices Available"
    trigger:
      - platform: state
        entity_id: sensor.active_provider_tomorrow_max_price
        from: "unknown"
    action:
      - service: notify.mobile_app
        data:
          message: >
            Tomorrow's prices available!
            Max: {{ states('sensor.active_provider_tomorrow_max_price_with_vat') }} €/kWh
            Min: {{ states('sensor.active_provider_tomorrow_min_price_with_vat') }} €/kWh
```

## Troubleshooting

### Sensors Show "Unknown"

- **Tomorrow sensors before ~13h**: Expected — data not yet published
- **All sensors**: Check logs at Settings > System > Logs (search for "portuguese_energy_price_tracker")
- **After update**: Restart HA (not just reload) if you added new files

### Sensors Show "Unavailable"

- Try reloading the integration: Settings > Devices & Services > ⋮ > Reload
- If it persists, restart Home Assistant

## Credits

This integration is based on [joaofernandes/portuguese_energy_price_tracker_ha_integration](https://github.com/joaofernandes/portuguese_energy_price_tracker_ha_integration) and would not be possible without the work of **[Tiago Felícia](https://github.com/tiagofelicia)**, who maintains the comprehensive Portuguese energy price dataset.

**Data source:** [tiagofelicia/simulador-tarifarios-eletricidade](https://huggingface.co/spaces/tiagofelicia/simulador-tarifarios-eletricidade)

Without Tiago's dedication to maintaining this data, this integration would not exist.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history and changes.

## Support

- **Issues**: [GitHub Issues](https://github.com/fapgomes/ha-portuguese-energy-price-tracker/issues)
- **Buy me a coffee**: if this integration is useful to you, consider [supporting the project](https://buymeacoffee.com/fapgomes) ☕
