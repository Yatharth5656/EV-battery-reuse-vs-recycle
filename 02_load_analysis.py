"""Module 02: Industrial Load Analysis"""
import pandas as pd
import numpy as np
from pathlib import Path

df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
load = df["load_kW"]

Path("results/tables").mkdir(parents=True, exist_ok=True)

# Monthly energy & peak
monthly_energy = load.resample("MS").sum().rename("energy_kWh")
monthly_peak = load.resample("MS").max().rename("peak_kW")
monthly = pd.concat([monthly_energy, monthly_peak], axis=1)
monthly.to_csv("results/tables/monthly_energy_peak.csv")

# Weekday vs weekend (synthetic calendar assumption -- disclosed)
df["weekday"] = df.index.dayofweek
df["is_weekend"] = df["weekday"] >= 5
weekday_avg = df.loc[~df["is_weekend"], "load_kW"].mean()
weekend_avg = df.loc[df["is_weekend"], "load_kW"].mean()

# Average 24-hour profile
df["hour"] = df.index.hour
hourly_profile = df.groupby("hour")["load_kW"].mean()
hourly_profile.to_csv("results/tables/avg_24h_profile.csv")

# Load duration curve
ldc = load.sort_values(ascending=False).reset_index(drop=True)
ldc.index = ldc.index + 1
ldc.to_csv("results/tables/load_duration_curve.csv")

print("Monthly energy (kWh):")
print(monthly_energy.round(1))
print("\nMonthly peak (kW):")
print(monthly_peak.round(1))
print(f"\nWeekday avg load: {weekday_avg:.2f} kW | Weekend avg load: {weekend_avg:.2f} kW")
print(f"(NOTE: weekday/weekend split relies on the synthetic 2021 calendar assumption, disclosed in Module 01)")
print("\n24h average profile (kW), by hour:")
print(hourly_profile.round(1))
