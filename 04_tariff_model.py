"""Module 04: Tariff Model & Baseline Bill Engine (MSEDCL LT-II Industrial, FY2025-26)"""
import os
import pandas as pd
import numpy as np
import yaml
from pathlib import Path


def _find_yaml(filename):
    """Find a config YAML whether the repo is flat (deployed) or nested (local dev)."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, filename),
        os.path.join(here, "..", "config", filename),
        os.path.join("config", filename),
        filename,
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f"Could not locate {filename}")


with open(_find_yaml("tariff_assumptions.yaml")) as f:
    TARIFF = yaml.safe_load(f)

BASE_ENERGY_RATE = TARIFF["energy_charge"]["rate_used_as_base_for_this_project"]
DEMAND_RATE = TARIFF["demand_charge"]["rate_INR_per_kVA_per_month"]["value"]
PF = TARIFF["demand_charge"]["power_factor_assumed"]["value"]
PEAK_SURCHARGE = TARIFF["time_of_day_structure"]["peak_hours"]["surcharge_pct"] / 100.0
FIXED_CHARGE = TARIFF["other_charges"]["fixed_charge_per_connection_per_month_INR"]["value"]


def build_tariff_series(index: pd.DatetimeIndex) -> pd.Series:
    """
    Build an hourly INR/kWh tariff series per MSEDCL LT-II Industrial ToD structure:
      - Peak (17:00-24:00): +25%
      - Solar hours (09:00-17:00): -15% (Apr-Sep) / -25% (Oct-Mar)
      - All other hours: base rate, no adjustment (disclosed simplification)
    """
    hours = index.hour
    months = index.month

    tariff = pd.Series(BASE_ENERGY_RATE, index=index)

    is_peak = (hours >= 17) & (hours < 24)
    is_solar = (hours >= 9) & (hours < 17)
    is_apr_sep = months.isin(range(4, 10))

    tariff[is_peak] = BASE_ENERGY_RATE * (1 + PEAK_SURCHARGE)
    solar_apr_sep = is_solar & is_apr_sep
