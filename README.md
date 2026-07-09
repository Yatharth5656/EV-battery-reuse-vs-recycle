# Retired EV Battery Decision Framework

**Should a retired EV battery be recycled immediately, or given a second life as an industrial backup battery (BESS) first?**

This project builds a data-driven decision engine to answer that question for a real industrial electricity load, using an hourly energy-balance simulation, India's actual MSEDCL industrial electricity tariff, and a chemistry-aware (LFP vs. NMC) recycling economics model.

## The finding

For the analyzed industrial load (avg 61 kW, peak 167 kW) under Maharashtra's MSEDCL LT-II Industrial tariff, **immediate recycling wins decisively** across every battery chemistry, SOH level, and BESS sizing configuration tested. The binding constraint isn't the electricity tariff spread — it's the fixed capital cost of the inverter/BOS equipment relative to how much energy a small industrial peak can actually absorb. This held up even under sensitivity testing with unrealistically wide tariff spreads and a zero-cost battery repurposing assumption.

This is a genuine, computed result — not a predetermined conclusion — and the point of the project: circular-economy ideas need to be pressure-tested with real numbers, not assumed to always be the better choice.

## What's in here

```
config/           Sourced assumption files (tariff, technical, economic, recycling) — every
                   parameter tagged with its source and status (dataset/literature/regulatory/scenario)
data/              Raw and processed hourly load data
src/               Modular Python pipeline: data validation -> load analysis -> tariff model ->
                   battery model -> dispatch strategies (peak shaving / arbitrage / combined) ->
                   degradation -> sizing optimization -> recycling economics -> decision framework ->
                   sensitivity analysis
src/app.py         Interactive Streamlit app — upload your own load CSV (or enter summary stats),
                   set battery/tariff assumptions, get a live recommendation
results/           Generated figures and tables
```

## Run it

```bash
pip install -r requirements.txt
streamlit run src/app.py
```

Or run the pipeline module-by-module from `src/`, in numeric order — each module reads from
`config/*.yaml` and writes intermediate results to `results/`.

## Method summary

1. **Load analysis** — validate the hourly load profile, identify peak events, derive an initial BESS sizing envelope
2. **Tariff model** — real ToD/demand-charge bill engine (defaults to MSEDCL LT-II Industrial, Maharashtra)
3. **Battery + dispatch model** — SOC-constrained hourly simulation for peak shaving, tariff arbitrage, and combined value-stacking (with validated energy conservation, SOC limits, and no simultaneous charge/discharge)
4. **Sizing optimization** — grid search over BESS power/energy combinations, ranked by NPV
5. **Recycling economics** — chemistry-split net recycling value (LFP vs. NMC), grounded in India's Battery Waste Management Rules 2022/2025
6. **Decision framework** — ΔNPV = NPV(second-life → recycle) − NPV(immediate recycling), the core comparison
7. **Sensitivity analysis** — one-way tornado + break-even sweeps on repurposing cost, tariff spread, demand charge, discount rate, O&M

## Limitations (stated explicitly, not hidden)

- Degradation and recycling-value coefficients are literature-anchored scenario values, not manufacturer-validated cell data
- The environmental assessment (where included) is screening-level, not an ISO-compliant LCA
- Tariff model uses FY2025-26 MSEDCL rates as a static single year (no escalation)
- This is a techno-economic screening tool, not a bankable feasibility study
