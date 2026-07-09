"""Module 06: Dispatch Strategy A - Peak Shaving (+ shared SOC engine)"""
import numpy as np
import pandas as pd


def simulate_peak_shaving(load_kW: np.ndarray, threshold_kW: float,
                           power_max_kW: float, E_usable_kWh: float,
                           soc_min_frac: float, soc_max_frac: float,
                           eta_charge: float, eta_discharge: float,
                           soc_init_frac: float = 0.9,
                           allow_charge: bool = True,
                           charge_hours_mask: np.ndarray = None) -> dict:
    """
    Hourly energy-balance simulation for threshold-based peak shaving.
    Optionally allows off-peak recharge (charge_hours_mask = boolean array,
    True where charging is permitted, e.g. low-load overnight hours).

    Returns dict of time series + summary metrics. Enforces:
      - SOC_min <= SOC_t <= SOC_max
      - 0 <= P_charge,t <= P_charge,max ; 0 <= P_discharge,t <= P_discharge,max
      - no simultaneous charge/discharge
    """
    n = len(load_kW)
    E_min = soc_min_frac * E_usable_kWh
    E_max = soc_max_frac * E_usable_kWh
    E = np.zeros(n + 1)
    E[0] = soc_init_frac * E_usable_kWh
    E[0] = min(max(E[0], E_min), E_max)

    P_charge = np.zeros(n)
    P_discharge = np.zeros(n)
    P_grid = np.zeros(n)
    unmet_shave_kWh = 0.0

    for t in range(n):
        p_load = load_kW[t]
        want_discharge = p_load > threshold_kW

        if want_discharge:
            p_required = p_load - threshold_kW
            energy_avail = E[t] - E_min
            # E_removed = P_discharge / eta_discharge (per brief eq.) => P_discharge <= energy_avail * eta_discharge
            p_energy_limited = energy_avail * eta_discharge
            p_disch = min(p_required, power_max_kW, p_energy_limited)
            p_disch = max(p_disch, 0.0)
            P_discharge[t] = p_disch
            E[t + 1] = E[t] - (p_disch / eta_discharge)
            unmet_shave_kWh += max(p_required - p_disch, 0.0)
            P_grid[t] = p_load - p_disch
        else:
            p_ch = 0.0
            if allow_charge:
                can_charge_now = True if charge_hours_mask is None else bool(charge_hours_mask[t])
                if can_charge_now:
                    headroom = E_max - E[t]
                    p_ch = min(power_max_kW, headroom / eta_charge)
                    p_ch = max(p_ch, 0.0)
            P_charge[t] = p_ch
            E[t + 1] = E[t] + eta_charge * p_ch
            P_grid[t] = p_load + p_ch

    return {
        "E": E[1:], "P_charge": P_charge, "P_discharge": P_discharge, "P_grid": P_grid,
        "unmet_shave_kWh": unmet_shave_kWh,
        "annual_throughput_kWh": float(P_discharge.sum() + P_charge.sum()),
        "annual_discharge_kWh": float(P_discharge.sum()),
    }


def summarize_peak_shaving(load_kW: np.ndarray, P_grid: np.ndarray) -> dict:
    orig_peak = float(np.max(load_kW))
    new_peak = float(np.max(P_grid))
    return {
        "original_peak_kW": round(orig_peak, 2),
        "post_bess_peak_kW": round(new_peak, 2),
        "abs_peak_reduction_kW": round(orig_peak - new_peak, 2),
        "pct_peak_reduction": round((orig_peak - new_peak) / orig_peak * 100, 2),
    }


if __name__ == "__main__":
    df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
    load = df["load_kW"].values
    hours = df.index.hour.values
    charge_mask = (hours >= 0) & (hours < 7)  # recharge overnight, cheap/off-peak

    # Demo run: 50 kW / 150 kWh system, threshold 140 kW, LFP-typical efficiency
    result = simulate_peak_shaving(load, threshold_kW=140, power_max_kW=50, E_usable_kWh=150,
                                    soc_min_frac=0.10, soc_max_frac=0.90,
                                    eta_charge=np.sqrt(0.92), eta_discharge=np.sqrt(0.92),
                                    charge_hours_mask=charge_mask)
    summary = summarize_peak_shaving(load, result["P_grid"])
    print("Demo peak-shaving run (50kW/150kWh, 140kW threshold):")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"  annual_throughput_kWh: {result['annual_throughput_kWh']:.1f}")
    print(f"  unmet_shave_kWh: {result['unmet_shave_kWh']:.1f}")
