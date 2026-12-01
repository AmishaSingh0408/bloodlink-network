import pandas as pd
import pytest

from agents.matching_agent import (
    haversine_distance,
    rank_suppliers,
    calculate_required_units,
    calculate_transfer_units,
    find_best_suppliers,
)


# --------------------------------------------------
# DISTANCE TESTS
# --------------------------------------------------

def test_same_location_distance_is_zero():
    distance = haversine_distance(
        17.385, 78.486,
        17.385, 78.486
    )
    assert distance == pytest.approx(0)


def test_distance_between_locations_is_positive():
    distance = haversine_distance(
        17.385, 78.486,
        16.506, 80.648
    )
    assert distance > 0


# --------------------------------------------------
# UNIT CALCULATION TESTS
# --------------------------------------------------

def test_required_units_round_up_to_whole_units():
    assert calculate_required_units(3, 8) == 5
    assert calculate_required_units(3.5, 8) == 5
    assert calculate_required_units(8, 8) == 0
    assert calculate_required_units(10, 8) == 0


def test_transfer_never_exceeds_required_or_surplus():
    assert calculate_transfer_units(5, 3) == 3
    assert calculate_transfer_units(3, 10) == 3
    assert calculate_transfer_units(5, 5) == 5
    assert calculate_transfer_units(0, 5) == 0


# --------------------------------------------------
# SUPPLIER RANKING TESTS
# --------------------------------------------------

def test_suppliers_are_ranked_nearest_first():
    suppliers = pd.DataFrame([
        {"hospital": "Far", "distance_km": 20},
        {"hospital": "Near", "distance_km": 5},
        {"hospital": "Middle", "distance_km": 10},
    ])

    ranked = rank_suppliers(suppliers)

    assert ranked["hospital"].tolist() == [
        "Near", "Middle", "Far"
    ]


def test_empty_supplier_dataframe_returns_empty():
    suppliers = pd.DataFrame()

    ranked = rank_suppliers(suppliers)

    assert ranked.empty


# --------------------------------------------------
# INVENTORY ALLOCATION TESTS
# --------------------------------------------------

def test_allocation_does_not_exceed_supplier_surplus():
    suppliers = pd.DataFrame([
        {
            "hospital": "Supplier A",
            "city": "Hyderabad",
            "distance_km": 5,
            "surplus": 3,
            "projected_stock": 10,
            "safety_stock": 5,
        }
    ])

    inventory_state = {
        ("Supplier A", "O-"): {"surplus": 3}
    }

    recommendations = find_best_suppliers(
        suppliers,
        required_units=5,
        inventory_state=inventory_state,
        blood_type="O-",
    )

    assert len(recommendations) == 1
    assert recommendations[0]["recommended_transfer"] == 3
    assert inventory_state[("Supplier A", "O-")]["surplus"] == 0


def test_inventory_is_shared_between_multiple_shortages():
    suppliers = pd.DataFrame([
        {
            "hospital": "Supplier A",
            "city": "Hyderabad",
            "distance_km": 5,
            "surplus": 10,
            "projected_stock": 15,
            "safety_stock": 5,
        }
    ])

    inventory_state = {
        ("Supplier A", "O-"): {"surplus": 10}
    }

    first_recommendation = find_best_suppliers(
        suppliers,
        required_units=6,
        inventory_state=inventory_state,
        blood_type="O-",
    )

    second_recommendation = find_best_suppliers(
        suppliers,
        required_units=6,
        inventory_state=inventory_state,
        blood_type="O-",
    )

    assert first_recommendation[0]["recommended_transfer"] == 6
    assert second_recommendation[0]["recommended_transfer"] == 4

    total_allocated = (
        first_recommendation[0]["recommended_transfer"]
        + second_recommendation[0]["recommended_transfer"]
    )

    assert total_allocated == 10
    assert inventory_state[("Supplier A", "O-")]["surplus"] == 0


def test_supplier_beyond_distance_limit_is_not_selected():
    suppliers = pd.DataFrame([
        {
            "hospital": "Far Supplier",
            "city": "Remote",
            "distance_km": 400,
            "surplus": 10,
            "projected_stock": 15,
            "safety_stock": 5,
        }
    ])

    inventory_state = {
        ("Far Supplier", "O-"): {"surplus": 10}
    }

    recommendations = find_best_suppliers(
        suppliers,
        required_units=5,
        inventory_state=inventory_state,
        blood_type="O-",
        max_distance_km=300,
    )

    assert recommendations == []


def test_supplier_with_zero_inventory_is_not_selected():
    suppliers = pd.DataFrame([
        {
            "hospital": "Supplier A",
            "city": "Hyderabad",
            "distance_km": 5,
            "surplus": 0,
            "projected_stock": 5,
            "safety_stock": 5,
        }
    ])

    inventory_state = {
        ("Supplier A", "O-"): {"surplus": 0}
    }

    recommendations = find_best_suppliers(
        suppliers,
        required_units=5,
        inventory_state=inventory_state,
        blood_type="O-",
    )

    assert recommendations == []