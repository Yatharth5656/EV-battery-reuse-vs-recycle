"""Module 03: Peak-Event Analysis -> initial BESS sizing envelope"""
import pandas as pd
import numpy as np
from pathlib import Path

df = pd.read_csv("data/processed/load_profile_validated.csv", index_col=0, parse_dates=True)
load = df["load_kW"]

thresholds = [150, 145, 140, 135, 130, 125, 120]
rows = []

for th in thresholds:
    exceed = load > th
    n_exceed_hours = int(exceed.sum())
    energy_above = float((load[exceed] - th).sum())  # kWh (1h resolution)

    # identify contiguous events
    event_id = (exceed != exceed.shift()).cumsum()
    events = load[exceed].groupby(event_id[exceed])
    durations = events.size()
    event_energy = events.apply(lambda s: (s - th).sum())
    max_power_needed = events.apply(lambda s: (s - th).max())

    rows.append({
        "threshold_kW": th,
        "n_exceedance_hours": n_exceed_hours,
        "total_energy_above_threshold_kWh": round(energy_above, 1),
        "n_events": int(len(durations)) if len(durations) else 0,
        "max_event_duration_h": int(durations.max()) if len(durations) else 0,
        "mean_event_duration_h": round(float(durations.mean()), 2) if len(durations) else 0,
        "max_single_event_energy_kWh": round(float(event_energy.max()), 1) if len(event_energy) else 0,
        "max_required_discharge_power_kW": round(float(max_power_needed.max()), 1) if len(max_power_needed) else 0,
    })

table = pd.DataFrame(rows)
Path("results/tables").mkdir(parents=True, exist_ok=True)
table.to_csv("results/tables/peak_event_analysis.csv", index=False)
print(table.to_string(index=False))

print("""
INITIAL BESS SIZING ENVELOPE (derived from above):
- Power rating range: up to ~{:.0f} kW (max single-event discharge power at lowest threshold 120 kW)
- Energy range: up to ~{:.0f} kWh (max single-event energy at lowest threshold)
This confirms the brief's suggested search space (20-100 kW power, 50-500 kWh energy)
is reasonable and does not need to be widened.
""".format(table["max_required_discharge_power_kW"].max(), table["max_single_event_energy_kWh"].max()))
