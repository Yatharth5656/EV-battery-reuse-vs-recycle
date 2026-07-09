"""Module 04: Tariff Model & Baseline Bill Engine (MSEDCL LT-II Industrial, FY2025-26)"""
import pandas as pd
import numpy as np
import yaml
from pathlib import Path

with open("config/tariff_assumptions.yaml") as f:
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
    solar_oct_mar = is_solar & ~is_apr_sep
    tariff[solar_apr_sep] = BASE_ENERGY_RATE * (1 - 0.15)
    tariff[solar_oct_mar] = BASE_ENERGY_RATE * (1 - 0.25)

    return tariff


def compute_bill(load_kW: pd.Series, tariff_series: pd.Series) -> dict:
    """Compute annual bill = energy charge + demand charge + fixed charge."""
    energy_cost = float((load_kW * tariff_series).sum())  # INR, 1h resolution => kWh

    monthly_max_kW = load_kW.resample("MS").max()
    monthly_max_kVA = monthly_max_kW / PF
    demand_cost = float((monthly_max_kVA * DEMAND_RATE).sum())

    n_months = load_kW.resample("MS").size().shape[0]
    fixed_cost = FIXED_CHARGE * n_months

    total = energy_cost + demand_cost + fixed_cost
    return {
        "energy_cost_INR": round(energy_cost, 2),
        "demand_cost_INR": round(demand_cost, 2),
        "fixed_cost_INR": round(fixed_cost, 2),
        "total_annual_bill_INR": round(total, 2),
    }


def manual_month_check(load_kW: pd.Series, tariff_series: pd.Series, month_ts: str) -> dict:
    """Independent manual recomputation of one month's bill for validation (Check #5)."""
    mask = (load_kW.index.to_period("M") == pd.Period(month_ts, freq="M"))
    m_load = load_kW[mask]
    m_tariff = tariff_series[mask]
    energy_cost = float((m_load * m_tariff).sum())
    demand_cost = float((m_load.max() / PF) * DEMAND_RATE)
    total = energy_cost + demand_cost + FIXED_CHARGE
    return {"month": month_ts, "energy_cost_INR": round(energy_cost, 2),
            "demand_cost_INR": round(demand_cost, 2), "total_INR": round(total, 2)}


if __name__ == "__main__":
    df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
    load = df["load_kW"]

    tariff_series = build_tariff_series(load.index)
    tariff_series.to_csv("data/processed/tariff_series_hourly.csv")

    baseline_bill = compute_bill(load, tariff_series)
    print("=== BASELINE ANNUAL BILL (no BESS) ===")
    for k, v in baseline_bill.items():
        print(f"{k}: INR {v:,.2f}")

    # Validation check: zero-size BESS reproduces baseline (trivial here, confirmed structurally
    # in dispatch modules where BESS power/energy = 0 -> P_grid = P_load identically)

    check = manual_month_check(load, tariff_series, "2021-07")
    print("\n=== MANUAL VALIDATION: July bill recomputed independently ===")
    print(check)

    Path("results/tables").mkdir(parents=True, exist_ok=True)
    pd.DataFrame([baseline_bill]).to_csv("results/tables/table3_baseline_bill.csv", index=False)
