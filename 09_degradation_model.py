"""Module 09: Simplified Semi-Empirical Degradation Model"""
import numpy as np
import yaml

with open("config/technical_assumptions.yaml") as f:
    TECH = yaml.safe_load(f)

DEG = TECH["degradation_model"]


def project_degradation(chemistry: str, soh_initial: float, eol_threshold: float,
                         annual_discharge_kWh: float, E_usable_nominal_kWh: float,
                         max_years: int = 15) -> dict:
    """
    Capacity Loss(t) = k_cal * sqrt(t_years) + k_cyc * EFC_cumulative(t)
    (relative to the ORIGINAL rated capacity, consistent with SOH convention)

    EFC per year = annual_discharge_kWh / E_usable_nominal_kWh   (brief's definition)

    Returns year-by-year trajectory and the year at which SOH_effective first
    drops to/below eol_threshold (project life driver for Module 14).
    """
    k_cal = DEG[f"calendar_fade_coefficient_{chemistry}"]["value"]
    k_cyc = DEG[f"cycle_fade_coefficient_{chemistry}"]["value"]
    efc_per_year = annual_discharge_kWh / E_usable_nominal_kWh

    years = np.arange(1, max_years + 1)
    cum_efc = efc_per_year * years
    capacity_loss = k_cal * np.sqrt(years) + k_cyc * cum_efc
    soh_effective = soh_initial * (1 - capacity_loss)
    soh_effective = np.clip(soh_effective, 0, soh_initial)

    eol_year = None
    for y, soh in zip(years, soh_effective):
        if soh <= eol_threshold:
            eol_year = int(y)
            break
    if eol_year is None:
        eol_year = max_years  # did not reach EOL within horizon; capped

    return {
        "years": years.tolist(),
        "efc_per_year": round(float(efc_per_year), 2),
        "soh_effective_trajectory": soh_effective.round(4).tolist(),
        "second_life_duration_years": eol_year,
    }


if __name__ == "__main__":
    # Demo: LFP, SOH_initial=0.75, EOL threshold 0.60, using combined-dispatch discharge throughput
    result = project_degradation(chemistry="LFP", soh_initial=0.75, eol_threshold=0.60,
                                  annual_discharge_kWh=28000, E_usable_nominal_kWh=150)
    print("Degradation projection (LFP, SOH0=0.75, EOL=0.60):")
    print(f"  EFC/year: {result['efc_per_year']}")
    print(f"  Second-life duration to EOL: {result['second_life_duration_years']} years")
    print(f"  SOH trajectory (yr1-yr8): {result['soh_effective_trajectory'][:8]}")
