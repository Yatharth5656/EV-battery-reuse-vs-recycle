"""Module 05: Second-Life Battery Model (SOC state object)"""
import numpy as np
import yaml

with open("config/technical_assumptions.yaml") as f:
    TECH = yaml.safe_load(f)


class SecondLifeBattery:
    """
    Represents a retired EV battery repurposed for stationary second-life use.

    E_usable,0 = E_rated * SOH_initial * usable_SOC_window
    """

    def __init__(self, rated_energy_kWh: float, soh_initial: float, chemistry: str,
                 power_rating_kW: float):
        assert chemistry in ("LFP", "NMC")
        self.chemistry = chemistry
        self.rated_energy_kWh = rated_energy_kWh
        self.soh_initial = soh_initial

        gen = TECH["battery_general"]
        self.soc_min = gen["soc_min"]["value"]
        self.soc_max = gen["soc_max"]["value"]
        usable_window = self.soc_max - self.soc_min

        self.eta_rt = gen[f"round_trip_efficiency_{chemistry}"]["value"]
        self.eta_charge = np.sqrt(self.eta_rt)
        self.eta_discharge = np.sqrt(self.eta_rt)

        self.eol_threshold = gen[f"second_life_EOL_threshold_{chemistry}"]["value"]

        # usable second-life energy at t=0
        self.E_usable_nominal_kWh = rated_energy_kWh * soh_initial * usable_window

        self.power_charge_max_kW = power_rating_kW
        self.power_discharge_max_kW = power_rating_kW

        # current usable energy capacity (degrades over time via Module 09)
        self.E_usable_current_kWh = self.E_usable_nominal_kWh

    def soc_bounds_kWh(self):
        return self.soc_min * self.E_usable_current_kWh, self.soc_max * self.E_usable_current_kWh
