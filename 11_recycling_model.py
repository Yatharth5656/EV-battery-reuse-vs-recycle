"""Module 11: Recycling Pathway Economic Model"""
import os
import yaml


def _find_yaml(filename):
    """Find a config YAML whether the repo is flat (deployed) or nested (local dev)."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, filename),
        os.path.join(here, "..", "config", filename),
        os.path.join("config", filename),
        filename,
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f"Could not locate {filename}")


with open(_find_yaml("recycling_assumptions.yaml")) as f:
    RECYCLE = yaml.safe_load(f)


def net_recycling_value(chemistry: str, route: str, rated_capacity_kWh: float) -> dict:
    """
    Net Recycling Value = Recovered Material Revenue
                           - Collection - Transportation - Pretreatment - Process Cost
    All literature/scenario 'value' figures in config are already NET per kWh
    (i.e., revenue net of processing cost); collection/transport/pretreatment
    are added as separate explicit cost lines per kWh of original rated capacity,
    per the brief's equation structure.
    """
    gross_per_kWh = RECYCLE["net_recycling_value"][chemistry][f"{route}_INR_per_kWh"]["value"]
    collection = RECYCLE["cost_components"]["collection_cost_INR_per_kWh"]["value"]
    transport = RECYCLE["cost_components"]["transportation_cost_INR_per_kWh"]["value"]
    pretreat = RECYCLE["cost_components"]["pretreatment_cost_INR_per_kWh"]["value"]

    net_per_kWh = gross_per_kWh - collection - transport - pretreat
    total_value_INR = net_per_kWh * rated_capacity_kWh

    return {
        "chemistry": chemistry, "route": route,
        "gross_value_per_kWh_INR": gross_per_kWh,
        "collection_cost_per_kWh_INR": collection,
        "transport_cost_per_kWh_INR": transport,
        "pretreatment_cost_per_kWh_INR": pretreat,
        "net_value_per_kWh_INR": round(net_per_kWh, 1),
        "total_net_recycling_value_INR": round(total_value_INR, 1),
    }


def best_route(chemistry: str, rated_capacity_kWh: float) -> dict:
    """Return the highest-net-value recycling route for the given chemistry (mass-balance check applies)."""
    routes = ["hydrometallurgical", "direct_recycling", "pyrometallurgical"]
    results = [net_recycling_value(chemistry, r, rated_capacity_kWh) for r in routes]
    return max(results, key=lambda r: r["total_net_recycling_value_INR"])


if __name__ == "__main__":
    print("=== Recycling economics: 250 kWh rated pack ===")
    for chem in ["LFP", "NMC"]:
        print(f"\n{chem}:")
        for route in ["hydrometallurgical", "direct_recycling", "pyrometallurgical"]:
            r = net_recycling_value(chem, route, 250)
            print(f"  {route}: net INR/kWh={r['net_value_per_kWh_INR']}, "
                  f"total INR={r['total_net_recycling_value_INR']:,.0f}")
        b = best_route(chem, 250)
        print(f"  --> best route: {b['route']} (INR {b['total_net_recycling_value_INR']:,.0f})")
