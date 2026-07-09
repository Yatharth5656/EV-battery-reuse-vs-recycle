"""Module 12: Reuse vs Recycle Decision Framework (Immediate Recycling vs Second-Life+Recycling)"""
import sys
sys.path.insert(0, "src")
from importlib import import_module
import pandas as pd
import yaml

recycle_mod = import_module("11_recycling_model")

with open("config/technical_assumptions.yaml") as f:
    TECH = yaml.safe_load(f)
with open("config/economic_assumptions.yaml") as f:
    ECON = yaml.safe_load(f)

DISCOUNT_RATE = ECON["project_parameters"]["discount_rate"]["value"]
PROJECT_LIFE = ECON["project_parameters"]["project_life_years"]["value"]


def decision_for_config(chemistry, soh_initial, best_power_kW, best_energy_kWh,
                         best_annual_saving_INR, om_pct=0.02):
    soc_window = TECH["battery_general"]["soc_max"]["value"] - TECH["battery_general"]["soc_min"]["value"]
    rated_capacity_kWh = best_energy_kWh / (soh_initial * soc_window)

    # CAPEX (mirrors Module 10's capex_for_config)
    repurp_rate = ECON["repurposing_cost"]["pack_level_INR_per_kWh"]["value"]
    pcs_rate = TECH["pcs_and_bos"]["pcs_inverter_cost_per_kW"]["value"]
    bos_rate = TECH["pcs_and_bos"]["bos_installation_cost_per_kWh"]["value"]
    ems = TECH["pcs_and_bos"]["ems_cost_lumpsum"]["value"]
    diag_rate = TECH["pcs_and_bos"]["diagnostic_testing_cost_per_kWh"]["value"]
    capex = (repurp_rate * rated_capacity_kWh + pcs_rate * best_power_kW
             + bos_rate * best_energy_kWh + ems + diag_rate * rated_capacity_kWh)

    om_annual = om_pct * capex
    net_annual = best_annual_saving_INR - om_annual
    pv_annual_benefits = sum(net_annual / (1 + DISCOUNT_RATE) ** t for t in range(1, PROJECT_LIFE + 1))

    recycling_best_eol = recycle_mod.best_route(chemistry, rated_capacity_kWh)
    pv_recycling_at_eol = recycling_best_eol["total_net_recycling_value_INR"] / (1 + DISCOUNT_RATE) ** PROJECT_LIFE

    npv_second_life = -capex + pv_annual_benefits + pv_recycling_at_eol

    recycling_now = recycle_mod.best_route(chemistry, rated_capacity_kWh)
    npv_immediate = recycling_now["total_net_recycling_value_INR"]  # at t=0, undiscounted

    delta_npv = npv_second_life - npv_immediate
    decision = "SECOND-LIFE (reuse then recycle)" if delta_npv > 0 else "IMMEDIATE RECYCLING"

    return {
        "chemistry": chemistry, "soh_initial": soh_initial,
        "rated_capacity_kWh": round(rated_capacity_kWh, 1),
        "bess_power_kW": best_power_kW, "bess_energy_kWh": best_energy_kWh,
        "capex_INR": round(capex, 0),
        "annual_net_benefit_INR": round(net_annual, 0),
        "npv_second_life_INR": round(npv_second_life, 0),
        "npv_immediate_recycling_INR": round(npv_immediate, 0),
        "delta_NPV_INR": round(delta_npv, 0),
        "decision": decision,
    }


if __name__ == "__main__":
    # Best sizing config identified in Module 10 grid search (max NPV, still negative -- see below)
    BEST_POWER_kW = 20
    BEST_ENERGY_kWh = 50
    BEST_ANNUAL_SAVING_INR = 18124  # from Module 10 output for this config

    rows = []
    for chem in ["LFP", "NMC"]:
        for soh in [0.70, 0.75, 0.80]:
            rows.append(decision_for_config(chem, soh, BEST_POWER_kW, BEST_ENERGY_kWh,
                                             BEST_ANNUAL_SAVING_INR))

    table = pd.DataFrame(rows)
    table.to_csv("results/tables/table10_decision_comparison.csv", index=False)
    print(table.to_string(index=False))

    print("\n=== HEADLINE RESULT ===")
    print("For the analyzed industrial load profile (MSEDCL LT-II Industrial tariff, "
          "Maharashtra, FY2025-26) and the NPV-optimal BESS sizing found in Module 10 "
          "(20 kW / 50 kWh, combined peak-shaving + ToD arbitrage dispatch):")
    print(table[["chemistry", "soh_initial", "decision", "delta_NPV_INR"]].to_string(index=False))
