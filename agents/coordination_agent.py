"""
BloodLink Network - simulated hospital coordination agent.

Converts supplier recommendations into human-reviewable transfer requests.
Uses Neon PostgreSQL to persist requests and their approval/rejection history.

This module does not contact hospitals, reserve stock, or execute transfers.
"""

import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv


# Load the project's .env file.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

_lock = Lock()


def _get_connection():
    """Create a connection to Neon PostgreSQL."""
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is missing. Check your project's .env file."
        )

    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    )


def _initialize_database():
    """Create the transfer requests table if it does not exist."""

    with _get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS transfer_requests (
                request_id TEXT PRIMARY KEY,
                shortage_hospital TEXT NOT NULL,
                supplier_hospital TEXT NOT NULL,
                blood_type TEXT NOT NULL,
                recommended_units INTEGER NOT NULL,
                required_units INTEGER NOT NULL,
                distance_km DOUBLE PRECISION NOT NULL,
                shortage_date TEXT,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                decision_note TEXT,
                decided_at TEXT,
                simulation_only INTEGER NOT NULL DEFAULT 1
            )
        """)


def _priority(required_units, projected_stock, safety_stock):
    """Assign operational priority based on projected stock gap."""

    gap = max(0.0, float(safety_stock) - float(projected_stock))

    if float(projected_stock) < 0:
        return "CRITICAL"

    if gap >= max(10.0, float(required_units) * 0.75):
        return "HIGH"

    if gap > 0:
        return "MEDIUM"

    return "LOW"


def _rows_to_dicts(rows):
    """Convert database rows into ordinary dictionaries."""
    return [dict(row) for row in rows]


def build_transfer_requests(matching_results):
    """
    Create one pending simulated request per recommended allocation.

    If requests already exist, return them instead of generating duplicates.
    """

    with _lock:
        with _get_connection() as connection:

            existing = connection.execute(
                """
                SELECT * FROM transfer_requests
                ORDER BY created_at, request_id
                """
            ).fetchall()

            if existing:
                return _rows_to_dicts(existing)

            for case in matching_results:
                for recommendation in case.get("recommendations", []):

                    required = int(case.get("required_units", 0))
                    projected = float(case.get("current_stock", 0))
                    safety = float(case.get("safety_stock", 0))

                    request = {
                        "request_id": str(uuid4()),
                        "shortage_hospital": case["hospital"],
                        "supplier_hospital": recommendation[
                            "supplier_hospital"
                        ],
                        "blood_type": case["blood_type"],
                        "recommended_units": int(
                            recommendation["recommended_transfer"]
                        ),
                        "required_units": required,
                        "distance_km": float(
                            recommendation["distance_km"]
                        ),
                        "shortage_date": str(
                            case.get("shortage_date", "")
                        ),
                        "priority": _priority(
                            required, projected, safety
                        ),
                        "status": "PENDING_APPROVAL",
                        "created_at": datetime.now(
                            timezone.utc
                        ).isoformat(),
                        "decision_note": None,
                        "decided_at": None,
                        "simulation_only": 1,
                    }

                    columns = ", ".join(request.keys())
                    placeholders = ", ".join(
                        "%s" for _ in request
                    )

                    connection.execute(
                        f"""
                        INSERT INTO transfer_requests ({columns})
                        VALUES ({placeholders})
                        """,
                        tuple(request.values()),
                    )

            rows = connection.execute(
                """
                SELECT * FROM transfer_requests
                ORDER BY created_at, request_id
                """
            ).fetchall()

            return _rows_to_dicts(rows)


def list_transfer_requests():
    """Return all saved transfer requests."""

    with _get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM transfer_requests
            ORDER BY created_at, request_id
            """
        ).fetchall()

    return _rows_to_dicts(rows)


def decide_transfer_request(request_id, decision, note=None):
    """Record approval/rejection without executing a physical transfer."""

    normalized = str(decision).strip().upper()

    if normalized not in {"APPROVE", "REJECT"}:
        raise ValueError("decision must be APPROVE or REJECT")

    with _lock:
        with _get_connection() as connection:

            existing = connection.execute(
                """
                SELECT * FROM transfer_requests
                WHERE request_id = %s
                FOR UPDATE
                """,
                (request_id,),
            ).fetchone()

            if existing is None:
                return None

            if existing["status"] != "PENDING_APPROVAL":
                raise ValueError(
                    "only pending requests can be decided"
                )

            new_status = (
                "APPROVED_SIMULATED"
                if normalized == "APPROVE"
                else "REJECTED"
            )

            decided_at = datetime.now(timezone.utc).isoformat()

            connection.execute(
                """
                UPDATE transfer_requests
                SET status = %s,
                    decision_note = %s,
                    decided_at = %s
                WHERE request_id = %s
                """,
                (new_status, note, decided_at, request_id),
            )

            updated = connection.execute(
                """
                SELECT * FROM transfer_requests
                WHERE request_id = %s
                """,
                (request_id,),
            ).fetchone()

            return dict(updated)


# Initialize the PostgreSQL table when this module is loaded.
_initialize_database()