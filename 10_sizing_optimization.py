"""Module 10: BESS Sizing Optimization (grid search over kW x kWh combinations)"""
import sys
sys.path.insert(0, "src")
from importlib import import_module
import numpy as np
import pandas as pd
import yaml

tariff_mod = import_module("04_tariff_model")
combined_mod = import_module("08_combined_dispatch")

with open("config/technical_assumptions.yaml") as f:
    TECH = yaml.safe_load(f)
with open("config/economic_assumptions.yaml") as f:
    ECON = yaml.safe_load(f)

POWER_GRID_kW = [20, 30, 40, 50, 60, 75, 100]
ENERGY_GRID_kWh = [50, 100, 150, 200, 300, 400, 500]
THRESHOLD_kW = 140  # fixed for this grid search pass; see brief Module 6 for full threshold sweep

DISCOUNT_RATE = ECON["project_parameters"]["discount_rate"]["value"]
PROJECT_LIFE = ECON["project_parameters"]["project_life_years"]["value"]


def capex_for_config(power_kW, energy_kWh, rated_capacity_kWh, chemistry):
    repurp_rate = ECON["repurposing_cost"]["pack_level_INR_per_kWh"]["value"]
    pcs_rate = TECH["pcs_and_bos"]["pcs_inverter_cost_per_kW"]["value"]
    bos_rate = TECH["pcs_and_bos"]["bos_installation_cost_per_kWh"]["value"]
    ems = TECH["pcs_and_bos"]["ems_cost_lumpsum"]["value"]
    diag_rate = TECH["pcs_and_bos"]["diagnostic_testing_cost_per_kWh"]["value"]
    acquisition = ECON["battery_acquisition"]["retired_battery_acquisition_cost"]["value"]

    capex = (repurp_rate * rated_capacity_kWh + pcs_rate * power_kW + bos_rate * energy_kWh
             + ems + diag_rate * rated_capacity_kWh + acquisition * energy_kWh)
    return capex


def npv_and_metrics(annual_saving_INR, capex_INR, om_pct, project_life, discount_rate):
    om_annual = om_pct * capex_INR
    net_annual = annual_saving_INR - om_annual
    pv = sum(net_annual / (1 + discount_rate) ** t for t in range(1, project_life + 1))
    npv = -capex_INR + pv
    simple_payback = capex_INR / net_annual if net_annual > 0 else float("inf")
    bcr = pv / capex_INR if capex_INR > 0 else float("nan")
    return {"npv_INR": round(npv, 0), "annual_net_benefit_INR": round(net_annual, 0),
            "simple_payback_years": round(simple_payback, 2) if simple_payback != float("inf") else None,
            "bcr": round(bcr, 3)}


def run_grid_search(chemistry="LFP", soh_initial=0.75, rated_capacity_kWh=250):
    df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
    load = df["load_kW"].values
    tariff = tariff_mod.build_tariff_series(df.index).values
    baseline_bill = tariff_mod.compute_bill(df["load_kW"], pd.Series(tariff, index=df.index))["total_annual_bill_INR"]

    eta_rt = TECH["battery_general"][f"round_trip_efficiency_{chemistry}"]["value"]
    eta = np.sqrt(eta_rt)
    soc_min = TECH["battery_general"]["soc_min"]["value"]
    soc_max = TECH["battery_general"]["soc_max"]["value"]
    om_pct = ECON["om_costs"]["bess_om_pct_of_capex_per_year"]["value"]

    rows = []
    for p_kW in POWER_GRID_kW:
        for e_kWh in ENERGY_GRID_kWh:
            result = combined_mod.simulate_combined(
                load, tariff, threshold_kW=THRESHOLD_kW, power_max_kW=p_kW, E_usable_kWh=e_kWh,
                soc_min_frac=soc_min, soc_max_frac=soc_max, eta_charge=eta, eta_discharge=eta)
            post_bess_bill = tariff_mod.compute_bill(pd.Series(result["P_grid"], index=df.index),
                                                       pd.Series(tariff, index=df.index))["total_annual_bill_INR"]
            annual_saving = baseline_bill - post_bess_bill

            capex = capex_for_config(p_kW, e_kWh, rated_capacity_kWh, chemistry)
            metrics = npv_and_metrics(annual_saving, capex, om_pct, PROJECT_LIFE, DISCOUNT_RATE)

            rows.append({
                "power_kW": p_kW, "energy_kWh": e_kWh,
                "annual_bill_saving_INR": round(annual_saving, 0),
                "capex_INR": round(capex, 0),
                "annual_throughput_kWh": round(result["annual_throughput_kWh"], 0),
                **metrics,
            })

    table = pd.DataFrame(rows)
    return table, baseline_bill


if __name__ == "__main__":
    table, baseline_bill = run_grid_search(chemistry="LFP", soh_initial=0.75, rated_capacity_kWh=250)
    table.to_csv("results/tables/table7_bess_sizing_grid.csv", index=False)

    best = table.loc[table["npv_INR"].idxmax()]
    print(f"Baseline annual bill: INR {baseline_bill:,.0f}\n")
    print("Top 5 configurations by NPV:")
    print(table.sort_values("npv_INR", ascending=False).head(5).to_string(index=False))
    print(f"\n=== OPTIMAL CONFIGURATION (max NPV) ===")
    print(best.to_string())
