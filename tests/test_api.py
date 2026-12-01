
from fastapi.testclient import TestClient

from api.main import app
import pandas as pd
from unittest.mock import patch

client = TestClient(app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to BloodLink Network API",
        "status": "running"
    }


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy"
    }

def test_inventory_endpoint_returns_latest_inventory():
    mock_data = pd.DataFrame({
        "date": ["2026-11-29", "2026-11-30", "2026-11-30"],
        "hospital": ["Hospital A", "Hospital A", "Hospital B"],
        "blood_type": ["O+", "O+", "B+"],
        "units_available": [10, 15, 20]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/inventory")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert all(item["date"] == "2026-11-30" for item in response.json())


def test_hospital_inventory_endpoint():
    mock_data = pd.DataFrame({
        "date": ["2026-11-30", "2026-11-30"],
        "hospital": ["Hospital A", "Hospital B"],
        "blood_type": ["O+", "B+"],
        "units_available": [15, 20]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/inventory/Hospital A")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["hospital"] == "Hospital A"
    assert response.json()[0]["units_available"] == 15


def test_hospital_inventory_not_found():
    mock_data = pd.DataFrame({
        "date": ["2026-11-30"],
        "hospital": ["Hospital A"],
        "blood_type": ["O+"],
        "units_available": [15]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/inventory/Unknown Hospital")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Hospital not found",
        "hospital": "Unknown Hospital"
    }


def test_shortages_endpoint_identifies_shortage():
    mock_data = pd.DataFrame({
        "date": [
            "2026-11-29", "2026-11-30",
            "2026-11-29", "2026-11-30"
        ],
        "hospital": [
            "Hospital A", "Hospital A",
            "Hospital B", "Hospital B"
        ],
        "blood_type": ["O+", "O+", "B+", "B+"],
        "units_demanded": [4, 6, 2, 2],
        "closing_stock": [12, 10, 30, 30]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/shortages")

    assert response.status_code == 200

    shortages = response.json()

    # Hospital A's O+ stock is below its safety stock.
    assert len(shortages) == 1
    assert shortages[0]["hospital"] == "Hospital A"
    assert shortages[0]["blood_type"] == "O+"
    assert shortages[0]["average_daily_demand"] == 5.0
    assert shortages[0]["safety_stock"] == 15.0


def test_shortages_endpoint_returns_empty_when_no_shortages():
    mock_data = pd.DataFrame({
        "date": ["2026-11-29", "2026-11-30"],
        "hospital": ["Hospital A", "Hospital A"],
        "blood_type": ["O+", "O+"],
        "units_demanded": [2, 2],
        "closing_stock": [25, 25]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/shortages")

    assert response.status_code == 200
    assert response.json() == []

def test_forecast_endpoint_returns_forecast():
    mock_data = pd.DataFrame({
        "date": ["2026-11-29", "2026-11-30"],
        "hospital": ["Hospital A", "Hospital A"],
        "blood_type": ["O+", "O+"],
        "units_demanded": [4, 5],
        "closing_stock": [20, 18]
    })

    mock_forecast = pd.DataFrame({
        "date": pd.to_datetime([
            "2026-12-01", "2026-12-02", "2026-12-03"
        ]),
        "predicted_demand": [5, 6, 4]
    })

    with (
        patch("api.main.pd.read_csv", return_value=mock_data),
        patch("api.main.prepare_ml_data", return_value=pd.DataFrame()),
        patch("api.main.split_data", return_value=(pd.DataFrame(), pd.DataFrame())),
        patch("api.main.train_random_forest", return_value=("mock_model", ["feature1"])),
        patch("api.main.forecast_next_7_days", return_value=mock_forecast),
        patch("api.main.calculate_safety_stock", return_value=15)
    ):
        response = client.get("/forecast/Hospital A/O+")

    assert response.status_code == 200

    data = response.json()

    assert data["hospital"] == "Hospital A"
    assert data["blood_type"] == "O+"
    assert data["safety_stock"] == 15.0
    assert len(data["forecast"]) == 3
    assert data["forecast"][0]["date"] == "2026-12-01"


def test_forecast_endpoint_hospital_or_blood_type_not_found():
    mock_data = pd.DataFrame({
        "date": ["2026-11-30"],
        "hospital": ["Hospital A"],
        "blood_type": ["O+"],
        "units_demanded": [5],
        "closing_stock": [20]
    })

    with patch("api.main.pd.read_csv", return_value=mock_data):
        response = client.get("/forecast/Unknown Hospital/B+")

    assert response.status_code == 200
    assert response.json() == {
        "error": "Hospital or blood type not found"
    }

def test_matching_recommendations_endpoint():
    mock_result = {
        "mae": 1.08,
        "shortages": [
            {"hospital": "Hospital A", "blood_type": "O+"},
            {"hospital": "Hospital B", "blood_type": "B+"}
        ],
        "matching_results": [
            {
                "shortage_hospital": "Hospital A",
                "supplier_hospital": "Hospital C",
                "blood_type": "O+",
                "recommended_units": 5
            }
        ]
    }

    with patch(
        "api.main.get_cached_matching_results",
        return_value=mock_result
    ):
        response = client.get("/matching-recommendations")

    assert response.status_code == 200

    data = response.json()

    assert data["mae"] == 1.08
    assert data["total_shortages"] == 2
    assert len(data["matching_results"]) == 1
    assert data["matching_results"][0]["supplier_hospital"] == "Hospital C"


def test_matching_recommendations_empty_results():
    mock_result = {
        "mae": 0.0,
        "shortages": [],
        "matching_results": []
    }

    with patch(
        "api.main.get_cached_matching_results",
        return_value=mock_result
    ):
        response = client.get("/matching-recommendations")

    assert response.status_code == 200
    assert response.json() == {
        "mae": 0.0,
        "total_shortages": 0,
        "matching_results": []
    }
def test_get_coordination_requests():
    mock_requests = [
        {
            "request_id": "test-001",
            "shortage_hospital": "Hospital A",
            "supplier_hospital": "Hospital B",
            "blood_type": "O+",
            "recommended_units": 5,
            "status": "PENDING_APPROVAL"
        }
    ]

    with patch(
        "api.main.list_transfer_requests",
        return_value=mock_requests
    ):
        response = client.get("/coordination/requests")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["request_id"] == "test-001"
    assert data[0]["status"] == "PENDING_APPROVAL"
def test_generate_coordination_requests():
    mock_matching = {
        "matching_results": [
            {
                "shortage_hospital": "Hospital A",
                "supplier_hospital": "Hospital B",
                "blood_type": "O+",
                "recommended_units": 5
            }
        ]
    }

    mock_requests = [
        {
            "request_id": "test-002",
            "shortage_hospital": "Hospital A",
            "supplier_hospital": "Hospital B",
            "blood_type": "O+",
            "recommended_units": 5,
            "priority": "HIGH",
            "status": "PENDING_APPROVAL"
        }
    ]

    with patch(
        "api.main.list_transfer_requests",
        return_value=[]
    ), patch(
        "api.main.get_cached_matching_results",
        return_value=mock_matching
    ), patch(
        "api.main.build_transfer_requests",
        return_value=mock_requests
    ), patch(
        "api.main.send_email"
    ) as mock_email:

        response = client.post("/coordination/requests/generate")

    assert response.status_code == 200
    assert response.json() == mock_requests
    mock_email.assert_called_once()
def test_generate_coordination_requests_does_not_email_duplicates():
    existing_request = {
        "request_id": "test-003",
        "shortage_hospital": "Hospital A",
        "supplier_hospital": "Hospital B",
        "blood_type": "B+",
        "recommended_units": 3,
        "priority": "MEDIUM",
        "status": "PENDING_APPROVAL"
    }

    mock_matching = {
        "matching_results": [{"shortage_hospital": "Hospital A"}]
    }

    with patch(
        "api.main.list_transfer_requests",
        return_value=[existing_request]
    ), patch(
        "api.main.get_cached_matching_results",
        return_value=mock_matching
    ), patch(
        "api.main.build_transfer_requests",
        return_value=[existing_request]
    ), patch(
        "api.main.send_email"
    ) as mock_email:

        response = client.post("/coordination/requests/generate")

    assert response.status_code == 200
    assert response.json() == [existing_request]
    mock_email.assert_not_called()
def test_approve_coordination_request():
    mock_result = {
        "request_id": "test-004",
        "shortage_hospital": "Hospital A",
        "supplier_hospital": "Hospital B",
        "blood_type": "O+",
        "recommended_units": 5,
        "status": "APPROVED_SIMULATED"
    }

    with patch(
        "api.main.decide_transfer_request",
        return_value=mock_result
    ) as mock_decide, patch(
        "api.main.send_transfer_notification"
    ) as mock_email, patch(
        "api.main.send_transfer_whatsapp_notification"
    ) as mock_whatsapp:

        response = client.post(
            "/coordination/requests/test-004/decision",
            json={
                "decision": "approve",
                "note": "Approved for testing"
            }
        )

    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED_SIMULATED"

    mock_decide.assert_called_once_with(
        "test-004",
        "approve",
        "Approved for testing"
    )

    mock_email.assert_called_once()
    mock_whatsapp.assert_called_once()
def test_reject_coordination_request():
    mock_result = {
        "request_id": "test-005",
        "shortage_hospital": "Hospital A",
        "supplier_hospital": "Hospital B",
        "blood_type": "B+",
        "recommended_units": 3,
        "status": "REJECTED"
    }

    with patch(
        "api.main.decide_transfer_request",
        return_value=mock_result
    ) as mock_decide, patch(
        "api.main.send_transfer_notification"
    ) as mock_email, patch(
        "api.main.send_transfer_whatsapp_notification"
    ) as mock_whatsapp:

        response = client.post(
            "/coordination/requests/test-005/decision",
            json={
                "decision": "reject",
                "note": "Insufficient stock"
            }
        )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"

    mock_decide.assert_called_once_with(
        "test-005",
        "reject",
        "Insufficient stock"
    )

    mock_email.assert_called_once()
    mock_whatsapp.assert_called_once()
def test_coordination_request_invalid_decision():
    with patch(
        "api.main.decide_transfer_request",
        side_effect=ValueError("Invalid decision")
    ):
        response = client.post(
            "/coordination/requests/test-006/decision",
            json={
                "decision": "maybe",
                "note": "Invalid test"
            }
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid decision"
def test_coordination_request_not_found():
    with patch(
        "api.main.decide_transfer_request",
        return_value=None
    ):
        response = client.post(
            "/coordination/requests/nonexistent/decision",
            json={
                "decision": "approve",
                "note": "Testing missing request"
            }
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Transfer request not found"
def test_coordination_approval_succeeds_when_notifications_fail():
    mock_result = {
        "request_id": "test-007",
        "shortage_hospital": "Hospital A",
        "supplier_hospital": "Hospital B",
        "blood_type": "O+",
        "recommended_units": 5,
        "status": "APPROVED_SIMULATED"
    }

    with patch(
        "api.main.decide_transfer_request",
        return_value=mock_result
    ), patch(
        "api.main.send_transfer_notification",
        side_effect=Exception("Email failed")
    ), patch(
        "api.main.send_transfer_whatsapp_notification",
        side_effect=Exception("WhatsApp failed")
    ):

        response = client.post(
            "/coordination/requests/test-007/decision",
            json={
                "decision": "approve",
                "note": "Testing notification failure"
            }
        )

    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED_SIMULATED"