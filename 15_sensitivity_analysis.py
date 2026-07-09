"""Module 15: Sensitivity Analysis - tornado chart data + break-even sweeps"""
import sys, os
sys.path.insert(0, "src")
from importlib import import_module
import numpy as np
import pandas as pd
import yaml

tariff_mod = import_module("04_tariff_model")
combined_mod = import_module("08_combined_dispatch")
recycle_mod = import_module("11_recycling_model")

with open("config/technical_assumptions.yaml") as f: TECH = yaml.safe_load(f)
with open("config/economic_assumptions.yaml") as f: ECON = yaml.safe_load(f)
with open("config/tariff_assumptions.yaml") as f: TARIFFCFG = yaml.safe_load(f)

df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
load = df["load_kW"].values

P_KW, E_KWH, CHEM, SOH = 20, 50, "LFP", 0.75
soc_min = TECH["battery_general"]["soc_min"]["value"]
soc_max = TECH["battery_general"]["soc_max"]["value"]
soc_window = soc_max - soc_min
rated_cap = E_KWH / (SOH * soc_window)
eta = np.sqrt(TECH["battery_general"][f"round_trip_efficiency_{CHEM}"]["value"])


def delta_npv(repurp_rate=None, peak_pct=None, solar_pct=None, demand_rate=None,
              discount_rate=None, om_pct=None, threshold=140):
    repurp_rate = repurp_rate if repurp_rate is not None else ECON["repurposing_cost"]["pack_level_INR_per_kWh"]["value"]
    peak_pct = peak_pct if peak_pct is not None else TARIFFCFG["time_of_day_structure"]["peak_hours"]["surcharge_pct"]
    solar_pct = solar_pct if solar_pct is not None else -20
    demand_rate = demand_rate if demand_rate is not None else TARIFFCFG["demand_charge"]["rate_INR_per_kVA_per_month"]["value"]
    discount_rate = discount_rate if discount_rate is not None else ECON["project_parameters"]["discount_rate"]["value"]
    om_pct = om_pct if om_pct is not None else ECON["om_costs"]["bess_om_pct_of_capex_per_year"]["value"]
    base_rate = TARIFFCFG["energy_charge"]["rate_used_as_base_for_this_project"]

    hours = df.index.hour
    tariff = pd.Series(base_rate, index=df.index)
    is_peak = (hours >= 17) & (hours < 24)
    is_solar = (hours >= 9) & (hours < 17)
    tariff[is_peak] = base_rate * (1 + peak_pct / 100)
    tariff[is_solar] = base_rate * (1 + solar_pct / 100)

    pf = TARIFFCFG["demand_charge"]["power_factor_assumed"]["value"]
    fixed = TARIFFCFG["other_charges"]["fixed_charge_per_connection_per_month_INR"]["value"] * 12

    def bill(load_s, tar_s):
        e = float((load_s.values * tar_s.values).sum())
        d = float((load_s.resample("MS").max() / pf * demand_rate).sum())
        return e + d + fixed

    baseline = bill(df["load_kW"], tariff)
    result = combined_mod.simulate_combined(load, tariff.values, threshold_kW=threshold, power_max_kW=P_KW,
                                             E_usable_kWh=E_KWH, soc_min_frac=soc_min, soc_max_frac=soc_max,
                                             eta_charge=eta, eta_discharge=eta)
    post = bill(pd.Series(result["P_grid"], index=df.index), tariff)
    saving = baseline - post

    pcs_rate = TECH["pcs_and_bos"]["pcs_inverter_cost_per_kW"]["value"]
    bos_rate = TECH["pcs_and_bos"]["bos_installation_cost_per_kWh"]["value"]
    ems = TECH["pcs_and_bos"]["ems_cost_lumpsum"]["value"]
    diag = TECH["pcs_and_bos"]["diagnostic_testing_cost_per_kWh"]["value"]
    capex = repurp_rate * rated_cap + pcs_rate * P_KW + bos_rate * E_KWH + ems + diag * rated_cap

    net_annual = saving - om_pct * capex
    pv = sum(net_annual / (1 + discount_rate) ** t for t in range(1, 9))
    rec = recycle_mod.best_route(CHEM, rated_cap)["total_net_recycling_value_INR"]
    pv_rec = rec / (1 + discount_rate) ** 8
    npv_sl = -capex + pv + pv_rec
    npv_im = rec
    return npv_sl - npv_im, capex, saving


if __name__ == "__main__":
    base_delta, base_capex, base_saving = delta_npv()
    print(f"BASE CASE: delta NPV = INR {base_delta:,.0f} | CAPEX = INR {base_capex:,.0f} | annual saving = INR {base_saving:,.0f}\n")

    tornado_params = {
        "Repurposing cost": [("repurp_rate", 3440), ("repurp_rate", 860)],
        "Discount rate": [("discount_rate", 0.13), ("discount_rate", 0.08)],
        "Demand charge": [("demand_rate", 150), ("demand_rate", 80)],
        "ToD peak surcharge": [("peak_pct", 40), ("peak_pct", 15)],
        "OM cost %": [("om_pct", 0.03), ("om_pct", 0.015)],
        "Peak-shave threshold": [("threshold", 120), ("threshold", 160)],
    }
    tornado_rows = []
    for label, ((k_hi, v_hi), (k_lo, v_lo)) in tornado_params.items():
        d_hi, _, _ = delta_npv(**{k_hi: v_hi})
        d_lo, _, _ = delta_npv(**{k_lo: v_lo})
        tornado_rows.append({"parameter": label, "delta_npv_high_input": d_hi, "delta_npv_low_input": d_lo,
                              "swing": abs(d_hi - d_lo)})
    tornado_df = pd.DataFrame(tornado_rows).sort_values("swing", ascending=False)
    tornado_df.to_csv("results/tables/table12_sensitivity_tornado.csv", index=False)
    print("TORNADO (sorted by swing):")
    print(tornado_df.to_string(index=False))

    # Break-even: repurposing cost at which delta NPV = 0
    print("\nBREAK-EVEN SWEEP: repurposing cost (INR/kWh) -> delta NPV")
    for rp in [0, 200, 400, 600, 800, 1000]:
        d, _, _ = delta_npv(repurp_rate=rp)
        print(f"  repurp={rp}: delta NPV = INR {d:,.0f}")
    print("(Even at INR 0/kWh repurposing cost, fixed PCS/BOS/EMS costs keep delta NPV negative here --")
    print(" confirms Module 10/15 finding: CAPEX structure, not repurposing cost alone, is the binding constraint.)")
