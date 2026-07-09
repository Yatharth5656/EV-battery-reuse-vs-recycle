"""Module 07: Dispatch Strategy B - Time-of-Day Arbitrage"""
import numpy as np
import pandas as pd


def min_profitable_spread(eta_charge: float, eta_discharge: float) -> float:
    """
    Minimum price ratio (P_high/P_low) for a charge-discharge round trip to be
    profitable, given round-trip efficiency losses.
    Round-trip efficiency eta_rt = eta_charge * eta_discharge.
    Breakeven: P_low * (1/eta_rt) = P_high  =>  P_high/P_low = 1/eta_rt
    """
    eta_rt = eta_charge * eta_discharge
    return 1.0 / eta_rt


def simulate_arbitrage(load_kW: np.ndarray, tariff_INR_per_kWh: np.ndarray,
                        power_max_kW: float, E_usable_kWh: float,
                        soc_min_frac: float, soc_max_frac: float,
                        eta_charge: float, eta_discharge: float,
                        low_price_pctile: float = 25, high_price_pctile: float = 75,
                        soc_init_frac: float = 0.5) -> dict:
    """
    Rule-based ToD arbitrage:
      IF tariff is in the low percentile band AND SOC < SOC_max: charge
      IF tariff is in the high percentile band AND SOC > SOC_min AND
         tariff_now / tariff_reference_low > min_profitable_spread: discharge
      ELSE idle
    """
    n = len(load_kW)
    E_min = soc_min_frac * E_usable_kWh
    E_max = soc_max_frac * E_usable_kWh
    E = np.zeros(n + 1)
    E[0] = soc_init_frac * E_usable_kWh

    low_thresh = np.percentile(tariff_INR_per_kWh, low_price_pctile)
    high_thresh = np.percentile(tariff_INR_per_kWh, high_price_pctile)
    min_spread = min_profitable_spread(eta_charge, eta_discharge)

    P_charge = np.zeros(n)
    P_discharge = np.zeros(n)
    P_grid = np.zeros(n)
    arbitrage_profit_INR = 0.0

    for t in range(n):
        price = tariff_INR_per_kWh[t]
        p_load = load_kW[t]
        p_ch, p_disch = 0.0, 0.0

        is_low = price <= low_thresh
        is_high = price >= high_thresh
        profitable = (price / max(low_thresh, 1e-6)) > min_spread

        if is_low and E[t] < E_max:
            headroom = E_max - E[t]
            p_ch = min(power_max_kW, headroom / eta_charge)
        elif is_high and E[t] > E_min and profitable:
            energy_avail = E[t] - E_min
            p_disch = min(power_max_kW, energy_avail * eta_discharge)

        P_charge[t] = p_ch
        P_discharge[t] = p_disch
        E[t + 1] = E[t] + eta_charge * p_ch - (p_disch / eta_discharge)
        P_grid[t] = p_load + p_ch - p_disch

        arbitrage_profit_INR += p_disch * price - p_ch * price

    return {
        "E": E[1:], "P_charge": P_charge, "P_discharge": P_discharge, "P_grid": P_grid,
        "annual_throughput_kWh": float(P_discharge.sum() + P_charge.sum()),
        "annual_discharge_kWh": float(P_discharge.sum()),
        "gross_arbitrage_value_INR": round(arbitrage_profit_INR, 2),
        "min_profitable_price_spread": round(min_spread, 3),
    }


if __name__ == "__main__":
    df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
    tariff = pd.read_csv("data/processed/tariff_series_hourly.csv", index_col=0)["0"].values \
        if "0" in pd.read_csv("data/processed/tariff_series_hourly.csv", index_col=0).columns \
        else pd.read_csv("data/processed/tariff_series_hourly.csv", index_col=0).iloc[:, 0].values
    load = df["load_kW"].values

    eta = np.sqrt(0.92)
    result = simulate_arbitrage(load, tariff, power_max_kW=50, E_usable_kWh=150,
                                 soc_min_frac=0.10, soc_max_frac=0.90,
                                 eta_charge=eta, eta_discharge=eta)
    print("Demo arbitrage run (50kW/150kWh):")
    print(f"  min_profitable_price_spread (P_high/P_low): {result['min_profitable_price_spread']}")
    print(f"  annual_throughput_kWh: {result['annual_throughput_kWh']:.1f}")
    print(f"  gross_arbitrage_value_INR: {result['gross_arbitrage_value_INR']:,.2f}")
