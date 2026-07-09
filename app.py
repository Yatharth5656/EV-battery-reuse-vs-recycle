"""
Streamlit App: Retired EV Battery Decision Tool
------------------------------------------------
Interactive front-end for the reuse-vs-recycle techno-economic model.
Users can either upload an hourly load CSV or enter summary load statistics,
configure the retired battery and tariff assumptions, and get a live
Immediate-Recycling vs Second-Life-BESS recommendation with supporting charts.

Run locally with:  streamlit run src/app.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module

import streamlit as st
import pandas as pd
import numpy as np
import yaml
import plotly.graph_objects as go

tariff_mod = import_module("04_tariff_model")
combined_mod = import_module("08_combined_dispatch")
peak_mod = import_module("06_peak_shaving_dispatch")
recycle_mod = import_module("11_recycling_model")

st.set_page_config(page_title="EV Battery Reuse vs Recycle", layout="wide")

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "..", "config")
with open(os.path.join(CONFIG_DIR, "technical_assumptions.yaml")) as f:
    TECH = yaml.safe_load(f)
with open(os.path.join(CONFIG_DIR, "economic_assumptions.yaml")) as f:
    ECON = yaml.safe_load(f)
with open(os.path.join(CONFIG_DIR, "tariff_assumptions.yaml")) as f:
    TARIFFCFG = yaml.safe_load(f)

st.title("🔋 Retired EV Battery: Reuse vs. Recycle Decision Tool")
st.caption(
    "Second-life industrial BESS vs. immediate recycling — techno-economic decision "
    "framework using an hourly energy-balance simulation and India (MSEDCL LT-II "
    "Industrial) tariff structure by default."
)

# ---------------- SIDEBAR: INPUTS ----------------
st.sidebar.header("1. Load Profile")
input_mode = st.sidebar.radio("Input method", ["Upload hourly CSV (8760 rows)", "Enter summary stats"])

if input_mode == "Upload hourly CSV (8760 rows)":
    uploaded = st.sidebar.file_uploader("CSV with a single kW column", type=["csv"])
    if uploaded is not None:
        raw = pd.read_csv(uploaded)
        load_col = raw.columns[0]
        load_values = raw[load_col].values.astype(float)
        if len(load_values) != 8760:
            st.sidebar.warning(f"Expected 8760 rows, got {len(load_values)}. Truncating/padding for demo.")
            load_values = np.resize(load_values, 8760)
        idx = pd.date_range("2021-01-01", periods=8760, freq="h")
        load = pd.Series(load_values, index=idx, name="load_kW")
    else:
        st.sidebar.info("No file uploaded — using the bundled sample industrial profile.")
        df_sample = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "processed",
                                              "load_profile_validated.csv"), index_col=0, parse_dates=True)
        load = df_sample["load_kW"]
else:
    avg_kW = st.sidebar.number_input("Average load (kW)", value=61.4, min_value=1.0)
    peak_kW = st.sidebar.number_input("Peak load (kW)", value=167.4, min_value=avg_kW)
    load_factor = st.sidebar.slider("Load factor (avg/peak)", 0.15, 0.95, float(avg_kW / peak_kW))
    st.sidebar.caption("A synthetic hourly profile is generated from these stats using a daytime-peaked shape.")
    idx = pd.date_range("2021-01-01", periods=8760, freq="h")
    hours = idx.hour
    daytime = ((hours >= 8) & (hours < 18)).astype(float)
    base = avg_kW * 0.6
    variable = (peak_kW - base) * daytime
    noise = np.random.default_rng(42).normal(0, peak_kW * 0.03, 8760)
    synth = np.clip(base + variable + noise, 0, None)
    synth = synth * (avg_kW / synth.mean())  # rescale to match target average
    load = pd.Series(synth, index=idx, name="load_kW")

st.sidebar.header("2. Retired Battery")
chemistry = st.sidebar.selectbox("Chemistry", ["LFP", "NMC"])
soh = st.sidebar.slider("Initial SOH (%)", 60, 90, 75) / 100.0
power_kW = st.sidebar.slider("BESS power rating (kW)", 10, 200, 20, step=5)
energy_kWh = st.sidebar.slider("BESS usable energy (kWh)", 25, 800, 50, step=25)
threshold_kW = st.sidebar.slider("Peak-shaving threshold (kW)", 50, int(load.max()), min(140, int(load.max() * 0.85)))

st.sidebar.header("3. Tariff (default: MSEDCL LT-II Industrial)")
base_rate = st.sidebar.number_input("Base energy charge (INR/kWh)", value=9.15)
demand_rate = st.sidebar.number_input("Demand charge (INR/kVA/month)", value=100.0)
peak_pct = st.sidebar.slider("ToD peak surcharge (%)", 0, 100, 25)
solar_pct = st.sidebar.slider("Solar-hour rebate (%)", -60, 0, -20)

st.sidebar.header("4. Economics")
repurp_rate = st.sidebar.number_input("Repurposing cost (INR/kWh, rated)", value=1030.0)
discount_rate = st.sidebar.slider("Discount rate (%)", 5, 20, 10) / 100.0
project_life = st.sidebar.slider("Project life (years)", 3, 15, 8)

# ---------------- CALCULATION ----------------
eta_rt = TECH["battery_general"][f"round_trip_efficiency_{chemistry}"]["value"]
eta = np.sqrt(eta_rt)
soc_min = TECH["battery_general"]["soc_min"]["value"]
soc_max = TECH["battery_general"]["soc_max"]["value"]
soc_window = soc_max - soc_min
om_pct = ECON["om_costs"]["bess_om_pct_of_capex_per_year"]["value"]

hours = load.index.hour
months = load.index.month
tariff = pd.Series(base_rate, index=load.index)
is_peak = (hours >= 17) & (hours < 24)
is_solar = (hours >= 9) & (hours < 17)
tariff[is_peak] = base_rate * (1 + peak_pct / 100)
tariff[is_solar] = base_rate * (1 + solar_pct / 100)

pf = TARIFFCFG["demand_charge"]["power_factor_assumed"]["value"]
fixed_cost = TARIFFCFG["other_charges"]["fixed_charge_per_connection_per_month_INR"]["value"] * 12

def compute_bill(load_series, tariff_series):
    energy_cost = float((load_series.values * tariff_series.values).sum())
    monthly_max_kVA = load_series.resample("MS").max() / pf
    demand_cost = float((monthly_max_kVA * demand_rate).sum())
    return energy_cost + demand_cost + fixed_cost

baseline_bill = compute_bill(load, tariff)

result = combined_mod.simulate_combined(
    load.values, tariff.values, threshold_kW=threshold_kW, power_max_kW=power_kW, E_usable_kWh=energy_kWh,
    soc_min_frac=soc_min, soc_max_frac=soc_max, eta_charge=eta, eta_discharge=eta,
)
post_load = pd.Series(result["P_grid"], index=load.index)
post_bill = compute_bill(post_load, tariff)
annual_saving = baseline_bill - post_bill

rated_capacity_kWh = energy_kWh / (soh * soc_window)
pcs_rate = TECH["pcs_and_bos"]["pcs_inverter_cost_per_kW"]["value"]
bos_rate = TECH["pcs_and_bos"]["bos_installation_cost_per_kWh"]["value"]
ems = TECH["pcs_and_bos"]["ems_cost_lumpsum"]["value"]
diag_rate = TECH["pcs_and_bos"]["diagnostic_testing_cost_per_kWh"]["value"]
capex = repurp_rate * rated_capacity_kWh + pcs_rate * power_kW + bos_rate * energy_kWh + ems + diag_rate * rated_capacity_kWh

om_annual = om_pct * capex
net_annual = annual_saving - om_annual
pv_annual = sum(net_annual / (1 + discount_rate) ** t for t in range(1, project_life + 1))

recycling = recycle_mod.best_route(chemistry, rated_capacity_kWh)
pv_recycling_eol = recycling["total_net_recycling_value_INR"] / (1 + discount_rate) ** project_life
npv_second_life = -capex + pv_annual + pv_recycling_eol
npv_immediate = recycling["total_net_recycling_value_INR"]
delta_npv = npv_second_life - npv_immediate

# ---------------- OUTPUT ----------------
col1, col2, col3 = st.columns(3)
col1.metric("Baseline annual bill", f"₹{baseline_bill:,.0f}")
col2.metric("Annual saving with BESS", f"₹{annual_saving:,.0f}")
col3.metric("BESS CAPEX", f"₹{capex:,.0f}")

st.subheader("Decision")
decision = "SECOND-LIFE BESS → RECYCLING" if delta_npv > 0 else "IMMEDIATE RECYCLING"
color = "green" if delta_npv > 0 else "red"
st.markdown(f"### :{color}[{decision}]")
st.markdown(f"**ΔNPV (second-life − immediate) = ₹{delta_npv:,.0f}**")

c1, c2 = st.columns(2)
with c1:
    st.write("**Second-Life Pathway**")
    st.write(f"- CAPEX: ₹{capex:,.0f}")
    st.write(f"- Annual net benefit (savings − O&M): ₹{net_annual:,.0f}")
    st.write(f"- PV of {project_life}-yr operation: ₹{pv_annual:,.0f}")
    st.write(f"- Recycling value at EOL (PV): ₹{pv_recycling_eol:,.0f}")
    st.write(f"- **NPV_second_life = ₹{npv_second_life:,.0f}**")
with c2:
    st.write("**Immediate Recycling Pathway**")
    st.write(f"- Chemistry: {chemistry}")
    st.write(f"- Best recycling route: {recycling['route']}")
    st.write(f"- Net value: ₹{recycling['net_value_per_kWh_INR']}/kWh rated")
    st.write(f"- **NPV_immediate = ₹{npv_immediate:,.0f}**")

st.subheader("Load Profile: Baseline vs. Post-BESS Grid Import")
fig = go.Figure()
sample = slice(0, 24 * 14)  # first 2 weeks for readability
fig.add_trace(go.Scatter(y=load.values[sample], name="Baseline load", line=dict(color="gray")))
fig.add_trace(go.Scatter(y=post_load.values[sample], name="Post-BESS grid import", line=dict(color="green")))
fig.add_hline(y=threshold_kW, line_dash="dash", line_color="red", annotation_text="Threshold")
fig.update_layout(xaxis_title="Hour (first 2 weeks shown)", yaxis_title="Power (kW)", height=400)
st.plotly_chart(fig, use_container_width=True)

with st.expander("Assumption sources & limitations"):
    st.markdown("""
    - Tariff defaults to **MSEDCL LT-II Industrial** (Maharashtra), MERC Order 217/2024 + Review 75/2025.
    - Recycling values are chemistry-split, literature-anchored (see `config/recycling_assumptions.yaml`) —
      not certified quotes from a specific Indian recycler.
    - Repurposing cost default (~₹1,030/kWh) is converted from a pack-level process-cost study; adjust the
      slider to test sensitivity.
    - This is a screening-level model, not a bankable feasibility study.
    """)
