"""Generate core report-ready figures."""
import sys
sys.path.insert(0, "src")
from importlib import import_module
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

tariff_mod = import_module("04_tariff_model")
combined_mod = import_module("08_combined_dispatch")

plt.rcParams.update({"figure.dpi": 120, "font.size": 10})

df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
load = df["load_kW"]

# Fig 2: Annual load profile
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.plot(load.index, load.values, linewidth=0.4, color="#1D9E75")
ax.set_title("Figure 2: Annual industrial hourly load profile (synthetic calendar index)")
ax.set_xlabel("Date"); ax.set_ylabel("Load (kW)")
plt.tight_layout(); plt.savefig("results/figures/fig02_annual_load_profile.png"); plt.close()

# Fig 3: Load duration curve
ldc = load.sort_values(ascending=False).values
fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(np.arange(1, len(ldc)+1), ldc, color="#378ADD")
ax.set_title("Figure 3: Load-duration curve")
ax.set_xlabel("Hours per year load is at or above this level"); ax.set_ylabel("Load (kW)")
plt.tight_layout(); plt.savefig("results/figures/fig03_load_duration_curve.png"); plt.close()

# Fig 4: Average 24h profile
hourly = load.groupby(load.index.hour).mean()
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(hourly.index, hourly.values, color="#7F77DD")
ax.set_title("Figure 4: Average 24-hour industrial load profile")
ax.set_xlabel("Hour of day"); ax.set_ylabel("Average load (kW)")
plt.tight_layout(); plt.savefig("results/figures/fig04_avg_24h_profile.png"); plt.close()

# Fig 5: Monthly peak demand
monthly_peak = load.resample("MS").max()
fig, ax = plt.subplots(figsize=(7, 4))
ax.bar([d.strftime("%b") for d in monthly_peak.index], monthly_peak.values, color="#D85A30")
ax.set_title("Figure 5: Monthly peak demand")
ax.set_xlabel("Month"); ax.set_ylabel("Peak demand (kW)")
plt.tight_layout(); plt.savefig("results/figures/fig05_monthly_peak.png"); plt.close()

# Fig 6: Peak-threshold energy requirement
peak_table = pd.read_csv("results/tables/peak_event_analysis.csv")
fig, ax1 = plt.subplots(figsize=(7, 4))
ax1.bar(peak_table["threshold_kW"].astype(str), peak_table["total_energy_above_threshold_kWh"],
        color="#F0997B", label="Energy above threshold (kWh)")
ax1.set_xlabel("Threshold (kW)"); ax1.set_ylabel("Total annual energy above threshold (kWh)")
ax1.set_title("Figure 6: Peak-threshold exceedance energy requirement")
plt.tight_layout(); plt.savefig("results/figures/fig06_threshold_energy.png"); plt.close()

# Fig 7-8-9-10: representative 24h BESS operation (a high-load week, first day)
tariff = tariff_mod.build_tariff_series(df.index)
result = combined_mod.simulate_combined(load.values, tariff.values, threshold_kW=140, power_max_kW=20,
                                         E_usable_kWh=50, soc_min_frac=0.10, soc_max_frac=0.90,
                                         eta_charge=np.sqrt(0.92), eta_discharge=np.sqrt(0.92))
day_start = np.argmax(load.values)  # center window on the annual peak day
day_start = max(0, day_start - 12)
sl = slice(day_start, day_start + 24)
hrs = np.arange(24)

fig, axes = plt.subplots(3, 1, figsize=(8, 8), sharex=True)
axes[0].plot(hrs, load.values[sl], label="Original load", color="gray")
axes[0].plot(hrs, result["P_grid"][sl], label="Grid import (post-BESS)", color="#1D9E75")
axes[0].axhline(140, linestyle="--", color="#D85A30", label="Threshold")
axes[0].set_ylabel("Power (kW)"); axes[0].legend(fontsize=8)
axes[0].set_title("Figure 7-8: Representative 24h BESS operation (annual peak day window)")

axes[1].bar(hrs, result["P_discharge"][sl], color="#D85A30", label="Discharge")
axes[1].bar(hrs, -result["P_charge"][sl], color="#378ADD", label="Charge")
axes[1].set_ylabel("BESS power (kW)"); axes[1].legend(fontsize=8)
axes[1].set_title("Figure 9: BESS charge/discharge power")

axes[2].plot(hrs, result["E"][sl], color="#7F77DD")
axes[2].set_ylabel("Stored energy (kWh)"); axes[2].set_xlabel("Hour of window")
axes[2].set_title("Figure 10: SOC (stored energy) profile")
plt.tight_layout(); plt.savefig("results/figures/fig07_10_bess_operation.png"); plt.close()

# Fig 11: Monthly peak before/after
post_load = pd.Series(result["P_grid"], index=df.index)
monthly_peak_post = post_load.resample("MS").max()
fig, ax = plt.subplots(figsize=(8, 4))
x = np.arange(12); w = 0.35
ax.bar(x - w/2, monthly_peak.values, w, label="Baseline", color="gray")
ax.bar(x + w/2, monthly_peak_post.values, w, label="Post-BESS (20kW/50kWh)", color="#1D9E75")
ax.set_xticks(x); ax.set_xticklabels([d.strftime("%b") for d in monthly_peak.index])
ax.set_ylabel("Peak demand (kW)"); ax.legend()
ax.set_title("Figure 11: Monthly peak demand before vs after BESS")
plt.tight_layout(); plt.savefig("results/figures/fig11_monthly_peak_comparison.png"); plt.close()

# Fig 14: NPV heatmap from sizing grid
grid = pd.read_csv("results/tables/table7_bess_sizing_grid.csv")
pivot = grid.pivot(index="energy_kWh", columns="power_kW", values="npv_INR")
fig, ax = plt.subplots(figsize=(7, 5))
im = ax.imshow(pivot.values / 1e5, cmap="RdYlGn", aspect="auto", origin="lower")
ax.set_xticks(range(len(pivot.columns))); ax.set_xticklabels(pivot.columns)
ax.set_yticks(range(len(pivot.index))); ax.set_yticklabels(pivot.index)
ax.set_xlabel("Power (kW)"); ax.set_ylabel("Energy (kWh)")
ax.set_title("Figure 14: NPV heatmap across BESS sizing combinations (INR lakh)")
plt.colorbar(im, label="NPV (INR lakh)")
plt.tight_layout(); plt.savefig("results/figures/fig14_npv_heatmap.png"); plt.close()

# Fig 17: Immediate recycling vs second-life NPV
decision = pd.read_csv("results/tables/table10_decision_comparison.csv")
fig, ax = plt.subplots(figsize=(8, 4))
x = np.arange(len(decision))
w = 0.35
ax.bar(x - w/2, decision["npv_immediate_recycling_INR"] / 1e5, w, label="Immediate recycling", color="#1D9E75")
ax.bar(x + w/2, decision["npv_second_life_INR"] / 1e5, w, label="Second-life then recycle", color="#D85A30")
ax.set_xticks(x)
ax.set_xticklabels([f"{r.chemistry}\nSOH {int(r.soh_initial*100)}%" for r in decision.itertuples()], fontsize=8)
ax.set_ylabel("NPV (INR lakh)")
ax.set_title("Figure 17: Immediate recycling vs second-life NPV, by chemistry and SOH")
ax.axhline(0, color="black", linewidth=0.6)
ax.legend()
plt.tight_layout(); plt.savefig("results/figures/fig17_npv_comparison.png"); plt.close()

# Fig 19: Sensitivity tornado
tornado = pd.read_csv("results/tables/table12_sensitivity_tornado.csv").sort_values("swing")
fig, ax = plt.subplots(figsize=(8, 4))
y = np.arange(len(tornado))
base = -820263
ax.barh(y, (tornado["delta_npv_high_input"] - base) / 1e3, color="#D85A30", label="High input")
ax.barh(y, (tornado["delta_npv_low_input"] - base) / 1e3, color="#378ADD", label="Low input")
ax.set_yticks(y); ax.set_yticklabels(tornado["parameter"])
ax.set_xlabel("Change in delta NPV vs base case (INR thousand)")
ax.set_title("Figure 19: Sensitivity tornado chart (delta NPV)")
ax.axvline(0, color="black", linewidth=0.6)
ax.legend()
plt.tight_layout(); plt.savefig("results/figures/fig19_tornado.png"); plt.close()

print("All figures generated in results/figures/")
import os
for f in sorted(os.listdir("results/figures")):
    print(" -", f)
