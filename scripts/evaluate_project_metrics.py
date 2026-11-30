"""Reproducible evaluation for BloodLink forecasting and matching metrics.

Run from the repository root:
    python scripts/evaluate_project_metrics.py

The legacy matching comparison intentionally resets supplier inventory for each
shortage case, simulating the duplicate-allocation bug where separate shortage
cases can reuse the same supplier surplus. The fixed comparison shares and
decrements one inventory state across all shortage cases, as the current
matching agent does.
"""

from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import sys

from sklearn.metrics import mean_absolute_error

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.forecast_agent import (  # noqa: E402
    load_data,
    prepare_ml_data,
    split_data,
    train_random_forest,
    evaluate_model,
)
from agents.matching_agent import (  # noqa: E402
    calculate_projected_inventory,
    find_forecasted_shortages,
    get_surplus_hospitals,
    rank_suppliers,
    find_best_suppliers,
)


def build_initial_inventory_state(df, model, feature_columns):
    """Recreate the starting projected surplus map used by matching."""
    state = {}

    for hospital in df["hospital"].unique():
        for blood_type in df["blood_type"].unique():
            projection = calculate_projected_inventory(
                df, model, feature_columns, hospital, blood_type
            )
            if projection.empty:
                continue

            last = projection.iloc[-1]
            surplus = max(
                0,
                last["projected_stock"] - last["safety_stock"],
            )
            state[(hospital, blood_type)] = {
                "surplus": int(surplus),
                "projected_stock": float(last["projected_stock"]),
                "safety_stock": float(last["safety_stock"]),
            }

    return state


def collect_allocations(df, model, feature_columns, shortages,
                        initial_state, reset_for_each_shortage):
    """Run allocation and return recommendation records."""
    shared_state = deepcopy(initial_state)
    records = []

    for shortage in shortages:
        state = (
            deepcopy(initial_state)
            if reset_for_each_shortage
            else shared_state
        )

        suppliers = get_surplus_hospitals(
            df,
            blood_type=shortage["blood_type"],
            shortage_hospital=shortage["hospital"],
            inventory_state=state,
            model=model,
            feature_columns=feature_columns,
        )
        ranked = rank_suppliers(suppliers)
        recommendations = find_best_suppliers(
            ranked,
            shortage["required_units"],
            state,
            shortage["blood_type"],
        )

        for item in recommendations:
            records.append({
                "shortage_hospital": shortage["hospital"],
                "blood_type": shortage["blood_type"],
                "supplier_hospital": item["supplier_hospital"],
                "units": int(item["recommended_transfer"]),
            })

    return records


def count_overallocated_recommendations(records, initial_state):
    """Count recommendation rows and units that exceed supplier surplus."""
    allocated = defaultdict(int)
    overallocated_rows = 0
    overallocated_units = 0

    for item in records:
        key = (item["supplier_hospital"], item["blood_type"])
        available = int(initial_state.get(key, {}).get("surplus", 0))
        before = allocated[key]
        after = before + item["units"]

        if after > available:
            overallocated_rows += 1
            overallocated_units += after - max(before, available)

        allocated[key] = after

    return overallocated_rows, overallocated_units


def main():
    df = load_data()
    ml_data = prepare_ml_data(df)
    train, test = split_data(ml_data, test_size=0.2)

    model, feature_columns = train_random_forest(train)
    random_forest_mae, _ = evaluate_model(model, test, feature_columns)

    # rolling_7 is a leakage-safe trailing 7-day mean, computed only
    # from demand values before the target date. It is evaluated on
    # exactly the same chronological test rows as the Random Forest.
    baseline_mae = mean_absolute_error(
        test["units_demanded"],
        test["rolling_7"],
    )

    print("FORECAST EVALUATION (same chronological 20% holdout)")
    print(f"Training rows: {len(train)}")
    print(f"Testing rows: {len(test)}")
    print(f"Random Forest MAE: {random_forest_mae:.4f} units")
    print(f"7-day moving-average baseline MAE: {baseline_mae:.4f} units")
    if baseline_mae:
        improvement = (baseline_mae - random_forest_mae) / baseline_mae * 100
        print(f"MAE improvement vs baseline: {improvement:.2f}%")
    else:
        print("MAE improvement vs baseline: not defined (baseline MAE is zero)")

    initial_state = build_initial_inventory_state(df, model, feature_columns)
    shortages = find_forecasted_shortages(df, model, feature_columns)

    # Simulated pre-fix behavior: each shortage case starts with the
    # full supplier surplus again, allowing the same units to be promised
    # to more than one shortage case.
    legacy_records = collect_allocations(
        df, model, feature_columns, shortages, initial_state,
        reset_for_each_shortage=True,
    )

    # Current behavior: one shared inventory state is decremented after
    # every allocation across the entire network.
    fixed_records = collect_allocations(
        df, model, feature_columns, shortages, initial_state,
        reset_for_each_shortage=False,
    )

    legacy_rows, legacy_units = count_overallocated_recommendations(
        legacy_records, initial_state
    )
    fixed_rows, fixed_units = count_overallocated_recommendations(
        fixed_records, initial_state
    )

    print("\nDUPLICATE / OVER-ALLOCATION REPLAY")
    print(f"Forecasted shortage cases: {len(shortages)}")
    print(f"Legacy simulated over-allocated recommendations: {legacy_rows}")
    print(f"Legacy simulated over-allocated units: {legacy_units}")
    print(f"Fixed over-allocated recommendations: {fixed_rows}")
    print(f"Fixed over-allocated units: {fixed_units}")
    print("\nNote: legacy is a controlled simulation that resets supplier")
    print("surplus for each shortage case; it is not a claim about a")
    print("historical production count unless that exact old behavior was deployed.")


if __name__ == "__main__":
    main()
