"""
Module 01: Data Validation
---------------------------
Loads the raw industrial hourly load CSV, validates it, constructs a synthetic
sequential non-leap-year hourly index (since the raw file has NO real timestamps),
and independently reproduces summary statistics for comparison against the
brief-supplied figures.

Outputs:
    data/processed/load_profile_validated.csv
    results/tables/table2_dataset_statistics.csv
    results/scenario_outputs/01_validation_report.yaml
"""

import pandas as pd
import numpy as np
import yaml
from pathlib import Path

RAW_PATH = Path("data/raw/Industrial-General_Manufacturer_Hourly_Load.csv")
PROCESSED_PATH = Path("data/processed/load_profile_validated.csv")
TABLE_OUT = Path("results/tables/table2_dataset_statistics.csv")
REPORT_OUT = Path("results/scenario_outputs/01_validation_report.yaml")

LOAD_COL_RAW = "Power [kW]"
LOAD_COL = "load_kW"


def load_raw(path: Path) -> pd.DataFrame:
    """Load the raw CSV exactly as supplied, no assumptions about content yet."""
    df = pd.read_csv(path)
    return df


def build_synthetic_index(n_rows: int) -> pd.DatetimeIndex:
    """
    Construct a synthetic sequential non-leap-year hourly index.

    IMPORTANT METHODOLOGICAL DISCLOSURE (per brief Section 6):
    The raw CSV contains no timestamp column. We therefore do NOT claim this
    data belongs to any real calendar year. We assign a synthetic non-leap
    reference year (2021, chosen only because it is a non-leap year with no
    other significance) purely to obtain calendar structure (month, weekday)
    for downstream monthly/weekday analysis. This is a labeled scenario
    assumption, not a dataset-derived fact.
    """
    if n_rows != 8760:
        raise ValueError(
            f"Expected 8760 hourly rows for a non-leap year, got {n_rows}. "
            "Synthetic index cannot be safely constructed."
        )
    synthetic_year = 2021  # non-leap year, arbitrarily chosen, disclosed as assumption
    idx = pd.date_range(start=f"{synthetic_year}-01-01 00:00", periods=n_rows, freq="h")
    return idx


def validate(df: pd.DataFrame) -> dict:
    """Run integrity checks: missing values, duplicates, negative/implausible values."""
    report = {}

    report["n_rows"] = int(len(df))
    report["expected_rows"] = 8760
    report["row_count_ok"] = bool(len(df) == 8760)

    report["columns_found"] = list(df.columns)
    report["expected_load_column_found"] = bool(LOAD_COL_RAW in df.columns)

    missing = df[LOAD_COL_RAW].isna().sum()
    report["n_missing_values"] = int(missing)
    report["missing_value_check_pass"] = bool(missing == 0)

    n_duplicates = int(df.duplicated().sum())
    report["n_duplicate_rows"] = n_duplicates
    report["duplicate_check_pass"] = bool(n_duplicates == 0)

    neg = int((df[LOAD_COL_RAW] < 0).sum())
    report["n_negative_values"] = neg
    report["negative_value_check_pass"] = bool(neg == 0)

    zero = int((df[LOAD_COL_RAW] == 0).sum())
    report["n_zero_values"] = zero

    report["has_timestamp_column"] = False
    report["synthetic_index_required"] = True
    report["synthetic_index_disclosure"] = (
        "No real timestamp present in source file. A synthetic sequential "
        "non-leap-year (2021) hourly index was constructed for calendar "
        "structure only. No claim is made that the data corresponds to "
        "calendar year 2021 or any other real year."
    )

    return report


def compute_statistics(df: pd.DataFrame) -> dict:
    """Independently compute summary statistics for comparison against brief-supplied values."""
    load = df[LOAD_COL]

    annual_energy_kwh = load.sum() * 1.0  # 1-hour resolution => kWh = kW * 1h
    annual_energy_mwh = annual_energy_kwh / 1000.0

    stats = {
        "annual_energy_MWh": round(float(annual_energy_mwh), 3),
        "min_load_kW": round(float(load.min()), 3),
        "avg_load_kW": round(float(load.mean()), 3),
        "max_load_kW": round(float(load.max()), 3),
        "load_factor_pct": round(float(load.mean() / load.max() * 100), 3),
        "p95_kW": round(float(np.percentile(load, 95)), 3),
        "p99_kW": round(float(np.percentile(load, 99)), 3),
        "std_kW": round(float(load.std()), 3),
        "median_kW": round(float(load.median()), 3),
    }
    return stats


def compare_to_brief(computed: dict) -> dict:
    """Compare computed statistics to the brief-supplied figures and flag discrepancies."""
    brief_supplied = {
        "annual_energy_MWh": 537.62,
        "min_load_kW": 17.4,
        "avg_load_kW": 61.37,
        "max_load_kW": 167.4,
        "load_factor_pct": 36.66,
        "p95_kW": 145.5,
        "p99_kW": 155.24,
    }
    comparison = {}
    for key, brief_val in brief_supplied.items():
        computed_val = computed[key]
        diff_pct = abs(computed_val - brief_val) / brief_val * 100 if brief_val != 0 else None
        comparison[key] = {
            "brief_supplied": brief_val,
            "dataset_computed": computed_val,
            "abs_pct_difference": round(diff_pct, 3) if diff_pct is not None else None,
            "material_discrepancy_gt_1pct": bool(diff_pct is not None and diff_pct > 1.0),
        }
    return comparison


def main():
    df = load_raw(RAW_PATH)
    validation_report = validate(df)

    if not validation_report["row_count_ok"]:
        raise SystemExit(
            f"BLOCKING: row count is {validation_report['n_rows']}, expected 8760. "
            "Cannot safely build synthetic non-leap-year index. Halting."
        )
    if not validation_report["expected_load_column_found"]:
        raise SystemExit(
            f"BLOCKING: expected column '{LOAD_COL_RAW}' not found. "
            f"Columns present: {validation_report['columns_found']}. Halting."
        )

    df = df.rename(columns={LOAD_COL_RAW: LOAD_COL})
    idx = build_synthetic_index(len(df))
    df.index = idx
    df.index.name = "synthetic_timestamp"

    computed_stats = compute_statistics(df)
    comparison = compare_to_brief(computed_stats)

    Path("data/processed").mkdir(parents=True, exist_ok=True)
    Path("results/tables").mkdir(parents=True, exist_ok=True)
    Path("results/scenario_outputs").mkdir(parents=True, exist_ok=True)

    df.to_csv(PROCESSED_PATH)

    table2 = pd.DataFrame(comparison).T
    table2.index.name = "statistic"
    table2.to_csv(TABLE_OUT)

    full_report = {
        "validation": validation_report,
        "computed_statistics": computed_stats,
        "comparison_to_brief_supplied_values": comparison,
    }
    with open(REPORT_OUT, "w") as f:
        yaml.dump(full_report, f, sort_keys=False)

    print("=== VALIDATION REPORT ===")
    for k, v in validation_report.items():
        print(f"{k}: {v}")
    print("\n=== COMPUTED STATISTICS (dataset-derived) ===")
    for k, v in computed_stats.items():
        print(f"{k}: {v}")
    print("\n=== COMPARISON TO BRIEF-SUPPLIED VALUES ===")
    for k, v in comparison.items():
        flag = " <-- DISCREPANCY >1%" if v["material_discrepancy_gt_1pct"] else ""
        print(f"{k}: brief={v['brief_supplied']}  dataset={v['dataset_computed']}  "
              f"diff={v['abs_pct_difference']}%{flag}")


if __name__ == "__main__":
    main()
