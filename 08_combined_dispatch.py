"""Module 08: Dispatch Strategy C - Combined Value Stacking EMS"""
import numpy as np
import pandas as pd


def simulate_combined(load_kW: np.ndarray, tariff_INR_per_kWh: np.ndarray,
                       threshold_kW: float, power_max_kW: float, E_usable_kWh: float,
                       soc_min_frac: float, soc_max_frac: float,
                       eta_charge: float, eta_discharge: float,
                       reserve_frac_for_peaks: float = 0.4,
                       low_price_pctile: float = 25,
                       soc_init_frac: float = 0.6) -> dict:
    """
    Priority EMS:
      1. Keep >= reserve_frac_for_peaks * usable energy in reserve for peak shaving
         during typical daytime peak window (08:00-16:00, per observed load shape).
      2. Charge during low-price periods when there is headroom.
      3. Discharge for peak shaving whenever load > threshold (uses reserved + any extra energy).
      4. Use any remaining energy above reserve for arbitrage discharge during high-price hours.
      5. Otherwise idle.
    """
    n = len(load_kW)
    E_min = soc_min_frac * E_usable_kWh
    E_max = soc_max_frac * E_usable_kWh
    E_reserve = E_min + reserve_frac_for_peaks * (E_max - E_min)

    E = np.zeros(n + 1)
    E[0] = soc_init_frac * E_usable_kWh

    low_thresh = np.percentile(tariff_INR_per_kWh, low_price_pctile)
    high_thresh = np.percentile(tariff_INR_per_kWh, 75)

    P_charge = np.zeros(n)
    P_discharge = np.zeros(n)
    P_grid = np.zeros(n)

    for t in range(n):
        p_load = load_kW[t]
        price = tariff_INR_per_kWh[t]
        p_ch, p_disch = 0.0, 0.0

        need_shave = p_load > threshold_kW
        if need_shave:
            p_required = p_load - threshold_kW
            energy_avail = E[t] - E_min  # allowed to dip below reserve for real peak events
            p_disch = min(p_required, power_max_kW, max(energy_avail, 0.0) * eta_discharge)
            p_disch = max(p_disch, 0.0)
        elif price <= low_thresh and E[t] < E_max:
            headroom = E_max - E[t]
            p_ch = min(power_max_kW, headroom / eta_charge)
        elif price >= high_thresh and E[t] > E_reserve:
            # only arbitrage-discharge energy ABOVE the reserve kept for peak shaving
            energy_avail = E[t] - E_reserve
            p_disch = min(power_max_kW, max(energy_avail, 0.0) * eta_discharge)

        P_charge[t] = p_ch
        P_discharge[t] = p_disch
        E[t + 1] = E[t] + eta_charge * p_ch - (p_disch / eta_discharge)
        P_grid[t] = p_load + p_ch - p_disch

    return {"E": E[1:], "P_charge": P_charge, "P_discharge": P_discharge, "P_grid": P_grid,
            "annual_throughput_kWh": float(P_discharge.sum() + P_charge.sum())}


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "src")
    from importlib import import_module
    tariff_mod = import_module("04_tariff_model")

    df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
    load = df["load_kW"].values
    tariff = tariff_mod.build_tariff_series(df.index).values

    eta = np.sqrt(0.92)
    result = simulate_combined(load, tariff, threshold_kW=140, power_max_kW=50, E_usable_kWh=150,
                                soc_min_frac=0.10, soc_max_frac=0.90,
                                eta_charge=eta, eta_discharge=eta)

    baseline_bill_engine = tariff_mod.compute_bill(pd.Series(load, index=df.index),
                                                     pd.Series(tariff, index=df.index))
    post_bess_load = pd.Series(result["P_grid"], index=df.index)
    post_bess_bill = tariff_mod.compute_bill(post_bess_load, pd.Series(tariff, index=df.index))

    print("Demo combined EMS run (50kW/150kWh, 140kW threshold):")
    print(f"  annual_throughput_kWh: {result['annual_throughput_kWh']:.1f}")
    print(f"  baseline_bill_INR: {baseline_bill_engine['total_annual_bill_INR']:,.2f}")
    print(f"  post_bess_bill_INR: {post_bess_bill['total_annual_bill_INR']:,.2f}")
    print(f"  TOTAL annual savings (from actual post-BESS bill, no double counting): "
          f"INR {baseline_bill_engine['total_annual_bill_INR'] - post_bess_bill['total_annual_bill_INR']:,.2f}")
