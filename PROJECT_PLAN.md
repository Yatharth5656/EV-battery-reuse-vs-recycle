# Project Plan: Retired EV Battery Decision Framework
## Second-Life Industrial BESS vs. Immediate Recycling

This document is the required pre-execution deliverable (Section 16 of the brief): architecture, inputs, schema, sourcing gaps, module structure, execution sequence, validation plan, and blocking issues. No results are generated yet — this is planning only.

---

## A. Complete Project Architecture

```
EV Retirement → Diagnostic/SOH Assessment → Decision Node
                                                 │
                        ┌────────────────────────┴────────────────────────┐
                        │                                                 │
                 IMMEDIATE RECYCLING                          SECOND-LIFE REPURPOSING
                 (Scenario S1)                                 (Scenarios S2, S3, S4)
                        │                                                 │
                 Material Recovery                        Industrial BESS Operation
                                                          (Peak Shaving / Arbitrage / Combined)
                                                                          │
                                                              Second-Life EOL → Recycling
                                                                          │
                                                                Material Recovery

Reference: Scenario S0 = new-battery BESS (same duty, no retired-battery economics)
```

**Analytical layers (bottom-up):**

1. **Data layer** — hourly industrial load (raw CSV → validated/processed parquet-or-csv)
2. **Assumptions layer** — YAML config files, each parameter tagged with source status (see Section E)
3. **Physical/technical layer** — battery SOC model, dispatch strategies, degradation
4. **Economic layer** — tariff model, CAPEX/OPEX, NPV/IRR/payback, recycling economics
5. **Decision layer** — ΔNPV(S2/S3/S4 vs S1), decision maps over SOH / cost / tariff / degradation / recycling value
6. **Environmental layer** — screening-level comparison, not ISO LCA
7. **Sensitivity layer** — one-way, two-way, tornado, break-even
8. **Reporting layer** — figures, tables, final report assembled only after all numeric layers are validated (Phase 16)

**Core comparison the whole pipeline is built around:**
`ΔNPV = NPV_second_life(S2/S3/S4) − NPV_immediate(S1)`, evaluated across a multi-dimensional assumption grid, not a single point estimate.

---

## B. Required Input Files

| File | Status | Purpose |
|---|---|---|
| `data/raw/Industrial-General Manufacturer.csv` | **MISSING — blocking** | 8,760-hour load profile, primary sizing/dispatch input |
| `config/technical_assumptions.yaml` | To be built by me from sourced literature values | Battery, PCS, efficiency, degradation parameters |
| `config/economic_assumptions.yaml` | To be built | CAPEX/OPEX, discount rate, project life, currency |
| `config/tariff_assumptions.yaml` | To be built (or replaced with a real tariff schedule if you can supply one) | Energy/demand/ToD tariff structure |
| `config/recycling_assumptions.yaml` | To be built, chemistry-split (LFP vs NMC) | Recycling cost/revenue by route and chemistry |
| Literature source list (optional but preferred) | Not yet supplied | If you have specific papers/reports you want prioritized (e.g. a particular India BWMR/EPR document, a specific tariff schedule, a specific chemistry study), send them — otherwise I will source and cite peer-reviewed/government/industry data myself and clearly label each as literature-derived |

No other files are strictly required to start Phase 1–2 once the CSV is supplied; config YAMLs are things I generate, not things you need to provide, unless you want to override specific values.

---

## C. Data Schema Expected

### `Industrial-General Manufacturer.csv`
Expected columns (to be confirmed once uploaded — actual columns may differ and will be adapted to):

| Column | Type | Notes |
|---|---|---|
| timestamp or sequential index | datetime or int | If no real timestamp, I build a synthetic sequential non-leap-year hourly index (8,760 rows) and disclose this explicitly per the brief's methodological requirement — I will **not** assume a real calendar year |
| load_kW (or similarly named) | float | Hourly average demand in kW |

Validation on load will include: row count = 8,760, no duplicate index values, missing-value audit, unit sanity check (kW vs kWh), and independent recomputation of the summary statistics quoted in the brief (537.62 MWh annual energy, 17.4/61.37/167.4 kW min/avg/max, 36.66% load factor, 95th/99th percentiles) — these are **brief-supplied**, not yet **dataset-verified**, and will be labeled as such until Phase 1 confirms them.

### Config YAMLs (schema I will use)
Each parameter entry will follow this structure so provenance is always visible:

```yaml
parameter_name:
  value: <base_value>
  unit: <unit>
  source: <citation or "scenario assumption">
  year: <publication year, if literature>
  original_currency: <if economic>
  conversion_method: <if converted>
  sensitivity_range: [low, high]
  status: dataset_derived | literature_derived | regulatory | scenario_assumption
```

---

## D. External Parameters Still Requiring Sourced Values

These cannot be dataset-derived — they need literature, regulatory sourcing, or explicit scenario ranges (never invented point values):

**Battery technical**
- LFP and NMC second-life degradation rate coefficients (calendar + cycle terms)
- Round-trip efficiency by chemistry and age
- Second-life EOL threshold (commonly 60–80% of original rated capacity in literature — needs a cited range, not a default)
- Usable SOC window in second-life (typically narrower than first-life)

**Economic**
- Repurposing cost per kWh (pack/module/cell level — literature varies widely, e.g., testing, rebalancing, enclosure, BMS retrofit)
- PCS/inverter cost per kW
- BOS + installation cost
- O&M cost (%/yr of CAPEX or $/kW-yr)
- Discount rate (India industrial project convention — needs justification, not an arbitrary WACC)
- Battery acquisition cost / cost basis for the retired pack (is it acquired at zero cost, scrap value, or negotiated price? This materially changes NPV_second_life and needs an explicit scenario framing)

**Tariff**
- A real Indian industrial ToD tariff schedule (state-specific DISCOM tariff order) if you want a *real* tariff rather than the Base/Low-Spread/High-Spread scenario construction the brief allows as fallback — tell me if you have a target state/DISCOM in mind, otherwise I will build the three labeled scenarios and cite general ToD industrial tariff structure conventions

**Recycling**
- Net recycling value ($/kWh or $/kg) separately for LFP and NMC, by hydrometallurgical, direct, and (reference) pyrometallurgical routes
- Recovery efficiency by material (Li, Ni, Co, Mn, Cu, Al, Fe/P for LFP) and route
- Collection/transport/pretreatment cost assumptions

**Environmental**
- GHG intensity of avoided new-BESS production (kg CO2e/kWh) by chemistry
- GHG intensity of each recycling route
- Grid emissions factor for India (for any avoided-generation framing), if used

All of the above will be sourced from peer-reviewed literature, DISCOM/regulatory filings, and industry reports as I build `config/*.yaml`, each tagged per the schema in Section C. Where credible data conflict or don't exist for a specific chemistry/route combination, I will use a labeled scenario range rather than a fabricated point value, as the brief requires.

---

## E. Assumptions Table — Source Status (initial skeleton)

| Category | Example Parameter | Status (before sourcing work) |
|---|---|---|
| Load data | Annual energy, peak, load factor | Dataset-derived — **pending verification against actual CSV** |
| Battery technical | SOH scenarios (70/75/80%) | Scenario assumption (brief-specified) |
| Battery technical | Degradation coefficients | To be literature-derived |
| Battery technical | Round-trip efficiency | To be literature-derived, chemistry-split |
| Tariff | Energy/demand/ToD rates | Scenario assumption (Base/Low/High spread) unless a real DISCOM schedule is supplied |
| Economic | Discount rate, project life | To be literature/industry-convention derived, stated explicitly |
| Recycling | Net value by chemistry/route | To be literature-derived, chemistry-split, ranges where uncertain |
| Regulatory | Indian Battery Waste Management Rules, EPR | Regulatory — to be sourced from the actual rules text |
| Environmental | GHG factors | To be literature-derived |

This table will be fully populated as Table 3–6 equivalents once sourcing is complete in Phase 3.

---

## F. Proposed Python Module Structure

Confirming the brief's structure with implementation notes:

```
battery_circularity_project/
  data/raw/, data/processed/
  config/technical_assumptions.yaml, economic_assumptions.yaml,
         tariff_assumptions.yaml, recycling_assumptions.yaml
  src/
    01_data_validation.py        # load CSV, synthetic index, integrity checks, Table 2
    02_load_analysis.py          # annual/monthly/daily stats, LDC, Fig 2-5
    03_peak_event_analysis.py    # threshold exceedance, event duration/energy, Fig 6
    04_tariff_model.py           # energy/demand/ToD bill engine, Table 3
    05_battery_model.py          # SOC/SOH object, technical params, Table 4
    06_peak_shaving_dispatch.py  # threshold dispatch, Fig 7-11
    07_arbitrage_dispatch.py     # rule-based ToD dispatch, min profitable spread
    08_combined_dispatch.py      # value-stacking EMS, no double-counting
    09_degradation_model.py      # calendar+cycle loss, EFC, Fig 15
    10_sizing_optimization.py    # kW-kWh grid search, NPV/IRR/payback, Fig 14
    11_recycling_model.py        # chemistry-split route economics, Fig 16
    12_economic_model.py         # full cash flow, NPV/IRR/BCR, Table 5
    13_environmental_model.py    # screening LCA-lite, Fig 20
    14_decision_framework.py     # ΔNPV, decision map, Fig 17-18, Table 10
    15_sensitivity_analysis.py   # tornado, 2-way maps, break-evens, Fig 19
  results/figures/, results/tables/, results/scenario_outputs/
  notebooks/exploratory_analysis.ipynb, final_results.ipynb
  report/final_report.md
  README.md, requirements.txt
```

Each `src/*.py` module: pure functions with docstrings, no hardcoded assumptions (all pulled from `config/*.yaml`), writes its outputs to `results/scenario_outputs/` as the audit trail for reproducibility (Validation check #9).

---

## G. Execution Sequence

Following the brief's 16 phases exactly:

1. Validate data, reproduce load statistics
2. Peak-event analysis → initial BESS sizing envelope
3. Build sourced assumptions database (config YAMLs)
4. Baseline tariff + bill model
5. Battery SOC model + validation
6. Peak-shaving dispatch
7. Arbitrage dispatch
8. Combined dispatch
9. Degradation
10. kW-kWh sizing optimization
11. Recycling economics (chemistry-split)
12. Immediate-recycling vs. reuse-then-recycle NPV comparison
13. Environmental screening
14. Sensitivity and break-even analysis
15. Generate all figures/tables
16. Write report (only after all numeric results are validated)

I will execute module-by-module and show intermediate validated output at each phase rather than jumping ahead — per your instruction not to generate fictional final results before running calculations.

---

## H. Validation Plan

Matches brief Section "Validation and Quality Control," implemented as automated checks inside the relevant modules (not just narrative claims):

1. **Energy conservation** — assert `ΔE_battery == η-adjusted(charge − discharge)` per timestep, tolerance-checked
2. **SOC limits** — assert `SOC_min ≤ SOC_t ≤ SOC_max` for all t; hard fail if violated
3. **Power limits** — assert charge/discharge ≤ rated inverter/BESS power for all t
4. **No simultaneous charge/discharge** — assert `P_charge,t × P_discharge,t == 0` for all t
5. **Annual bill validation** — manually recompute at least one month's bill outside the main pipeline and diff against model output
6. **Baseline check** — zero-kW/zero-kWh BESS run must exactly reproduce the no-BESS baseline bill
7. **No-degradation check** — degradation flag off ⇒ usable capacity constant across the horizon
8. **Recycling mass balance** — recovered material mass ≤ feed mass, by element
9. **Reproducibility** — every scenario run's input assumption snapshot saved alongside its output in `results/scenario_outputs/`
10. **Figure/table generation only from validated numeric outputs** — no chart is built from an unvalidated intermediate

---

## I. Blocking Data Gaps

1. **`Industrial-General Manufacturer.csv` is not uploaded.** This blocks Phase 1 and everything downstream that depends on the real load shape (sizing, dispatch, savings, NPV, decision map). Please upload it and I'll begin Phase 1 immediately.
2. **No real tariff schedule specified.** Not strictly blocking (the brief allows a labeled Base/Low/High-spread scenario fallback), but if you have a target Indian state/DISCOM in mind, tell me and I'll source the actual ToD/demand tariff order instead of using constructed scenarios.
3. **No preferred discount rate / project life / cost-basis-of-retired-battery convention specified.** I'll propose literature-justified defaults with sensitivity ranges in Phase 3 unless you have a preference (e.g., a specific WACC or a specific "battery acquired at $0" vs. "battery acquired at scrap value" framing).
4. **No specific literature sources requested.** I'll source independently and cite everything; flag now if you want specific papers/reports prioritized (e.g., a specific EPR/BWMR document version).

None of these except #1 block starting work — I can begin Phase 1's structural/validation code and Phase 3's sourcing work in parallel, but Phase 1's actual numeric output requires the CSV.

---

**Next step:** upload `Industrial-General Manufacturer.csv`, and I'll begin Phase 1 (data validation + reproduction of the quoted load statistics) immediately, followed by Phase 2 (peak-event analysis) in the same pass.
