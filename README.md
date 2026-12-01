# BloodLink Network

**BloodLink Network is an AI-assisted hospital blood-inventory forecasting and coordination prototype.** It analyzes synthetic inventory data, forecasts demand, identifies potential shortages, recommends nearby hospitals with projected surplus, and supports a simulated transfer-request review workflow.

<p align="center">
  <a href="https://bloodlink-network-t5darcmvftlnma3pdijun8.streamlit.app/"><strong>Live Dashboard</strong></a> ·
  <a href="https://bloodlink-network.onrender.com/docs"><strong>API Documentation</strong></a> ·
  <a href="https://bloodlink-network.onrender.com/health"><strong>API Health</strong></a>
</p>

> **Demo-data and safety notice:** The prototype uses generated data for eight simulated hospitals across Hyderabad, Vijayawada, and Guntur. It does not connect to real hospital systems or process patient data. Forecasts and transfer recommendations are not clinically validated. Approving a request changes its simulated workflow status only; it does not reserve, dispatch, or transfer blood.

## Project overview

BloodLink combines three main stages:

1. **Forecasting:** A Random Forest regression model uses historical demand and time-series features to forecast demand and estimate inventory over a seven-day horizon.
2. **Supplier matching:** The matching workflow detects projected shortages, identifies hospitals with projected surplus, ranks potential suppliers by geographic distance, and allocates projected surplus without reusing the same units.
3. **Coordination:** A coordination agent creates reviewable transfer-request records. A reviewer can approve or reject a pending request through the API. The decision is persisted in Neon PostgreSQL, and the application attempts email and WhatsApp notifications.

## Workflow

~~~mermaid
flowchart TD
    A["Synthetic hospital inventory data"] --> B["Data preparation and time-series features"]
    B --> C["Random Forest demand forecasting"]
    C --> D["Seven-day demand and inventory projection"]
    D --> E["Shortage-risk detection"]
    D --> F["Projected supplier surplus"]
    E --> G["Distance-aware supplier matching"]
    F --> G
    G --> H["Transfer recommendations"]
    H --> I["FastAPI backend"]
    I --> J["Streamlit dashboard"]
    H --> K["Coordination agent"]
    K --> L["Pending simulated transfer requests"]
    L --> M["Human review through API"]
    M --> N["Neon PostgreSQL persistence"]
    N --> O["Email notification attempt"]
    N --> P["WhatsApp notification attempt"]
~~~

## Live application

| Component | Link |
|---|---|
| Streamlit dashboard | [Open BloodLink Dashboard](https://bloodlink-network-t5darcmvftlnma3pdijun8.streamlit.app/) |
| FastAPI service | [Open API](https://bloodlink-network.onrender.com/) |
| Interactive API documentation | [Swagger UI](https://bloodlink-network.onrender.com/docs) |
| Health check | [API health](https://bloodlink-network.onrender.com/health) |

The API is deployed on Render, the dashboard on Streamlit Community Cloud, and coordination records are stored in Neon PostgreSQL.

## Features

### Forecasting and inventory analysis

- Generates 90 days of synthetic daily inventory activity for 8 hospitals and 8 blood groups.
- Trains a Random Forest regression model using a chronological train/test split.
- Uses historical demand features, including previous-day and previous-week demand, rolling averages, day of week, and hospital metadata.
- Produces seven-day demand and projected-inventory estimates.
- Calculates safety stock and identifies potential shortage risk.

### Supplier matching

- Finds potential suppliers using projected surplus inventory.
- Calculates geographic distance using the Haversine formula.
- Ranks nearby suppliers, with a 300 km matching limit.
- Allocates whole units while updating remaining projected surplus to avoid duplicate allocation.

### Coordination and notifications

- Generates simulated transfer requests from matching recommendations.
- Supports the request statuses `PENDING_APPROVAL`, `APPROVED_SIMULATED`, and `REJECTED`.
- Stores decision notes and timestamps in Neon PostgreSQL.
- Prevents an already-decided request from being decided again.
- Attempts an email summary when new requests are generated.
- Attempts email and WhatsApp notifications after an approval or rejection is saved.
- Handles notification failures separately so a delivery issue does not undo a saved decision.

**Notification and workflow scope:** These are prototype notifications and simulated decisions. They do not indicate that a hospital has accepted a real transfer or that blood has been reserved or moved. WhatsApp development integration uses the Twilio WhatsApp Sandbox.

## API endpoints

Open the deployed [Swagger UI](https://bloodlink-network.onrender.com/docs) to inspect request schemas and try the endpoints.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Check API health |
| `GET` | `/inventory` | Retrieve the latest inventory records |
| `GET` | `/inventory/{hospital_name}` | Retrieve the latest inventory for a hospital |
| `GET` | `/shortages` | Retrieve inventory below the calculated safety-stock level |
| `GET` | `/forecast/{hospital_name}/{blood_type}` | Generate a seven-day forecast |
| `GET` | `/matching-recommendations` | Retrieve shortage and supplier-matching recommendations |
| `GET` | `/coordination/requests` | Retrieve saved transfer requests |
| `POST` | `/coordination/requests/generate` | Generate simulated requests and email a summary when new requests are created |
| `POST` | `/coordination/requests/{request_id}/decision` | Approve or reject a pending request and attempt notifications |

Example decision request body:

~~~json
{
  "decision": "APPROVE",
  "note": "Approved for workflow testing"
}
~~~

Use `REJECT` to test the rejection path. The response uses `APPROVED_SIMULATED` or `REJECTED` as the resulting status. A decision is a workflow update only; no physical transfer is initiated.

## Tech stack

- **Language:** Python
- **Data processing:** Pandas, NumPy
- **Machine learning:** scikit-learn, Random Forest Regressor
- **API:** FastAPI, Uvicorn
- **Dashboard:** Streamlit
- **Database:** Neon PostgreSQL, accessed with psycopg 3
- **Notifications:** Gmail SMTP, Twilio WhatsApp API
- **Configuration:** python-dotenv
- **Deployment:** Render (API), Streamlit Community Cloud (dashboard)

## Repository structure

~~~text
bloodlink-network/
├── agents/
│   ├── forecast_agent.py          # Demand features, model training and forecasts
│   ├── matching_agent.py          # Projected surplus and supplier allocation
│   └── coordination_agent.py      # Transfer requests and PostgreSQL persistence
├── api/
│   └── main.py                    # FastAPI routes and workflow notifications
├── dashboard/
│   └── app.py                     # Streamlit dashboard
├── services/
│   ├── email_service.py           # Gmail SMTP notification service
│   └── whatsapp_service.py        # Twilio WhatsApp notification service
├── tests/
│   ├── test_api.py                # FastAPI endpoint and coordination workflow tests
│   └── test_matching_agent.py     # Supplier matching and allocation tests
├── data/
│   └── hospital_blood_data.csv    # Synthetic inventory dataset
├── data_sim/
│   └── generate_data.py           # Synthetic dataset generator
├── docs/
│   └── images/
│       └── bloodlink-dashboard.png
├── .streamlit/
├── requirements.txt
└── README.md
~~~

## Run locally

Use Python 3.10 or later. Run the commands from the repository root.

### 1. Clone the repository

~~~bash
git clone https://github.com/AmishaSingh0408/bloodlink-network.git
cd bloodlink-network
~~~

### 2. Create and activate a virtual environment

Windows PowerShell:

~~~powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
~~~

macOS/Linux:

~~~bash
python -m venv venv
source venv/bin/activate
~~~

### 3. Install dependencies

~~~bash
python -m pip install --upgrade pip
pip install -r requirements.txt
~~~

### 4. Configure environment variables

Create a root-level `.env` file. The API's coordination agent requires a Neon PostgreSQL connection string in `DATABASE_URL`.

~~~dotenv
DATABASE_URL=your_neon_postgresql_connection_string

# Optional: configure these only if you want to test notifications.
SMTP_EMAIL=your_sender_email
SMTP_APP_PASSWORD=your_email_app_password
ALERT_RECIPIENT=recipient_email

TWILIO_ACCOUNT_SID=your_twilio_account_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_WHATSAPP_NUMBER=whatsapp:+your_sandbox_number
TWILIO_WHATSAPP_RECIPIENT=whatsapp:+your_joined_number
~~~

Get the PostgreSQL connection string from your own Neon project. Keep the `.env` file private: **never commit credentials or paste them into public issues or screenshots.**

For Gmail SMTP, use an app password where required by your Google account settings, not your normal account password. For WhatsApp testing, configure a Twilio WhatsApp Sandbox and join it from the recipient WhatsApp account. Notification credentials are optional for running the core API, but notifications will not be delivered without valid configuration.

### 5. Generate the synthetic dataset (optional)

The repository includes a generated dataset. To regenerate it, run:

~~~bash
python data_sim/generate_data.py
~~~

This overwrites `data/hospital_blood_data.csv`.

### 6. Start the API

~~~bash
uvicorn api.main:app --reload
~~~

The coordination agent initializes the PostgreSQL table when the API module loads, so a valid `DATABASE_URL` is required to start the API.

Open the local API documentation at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 7. Start the dashboard

Open a second terminal, activate the same virtual environment, and run:

~~~bash
streamlit run dashboard/app.py
~~~

Open the dashboard at [http://localhost:8501](http://localhost:8501).

The dashboard's API URL is configured for the deployed Render backend by default. To use your local API, update the `API_URL` setting in `dashboard/app.py` to `http://127.0.0.1:8000` before launching Streamlit.

## Automated tests

The project includes **29 automated tests** covering the FastAPI endpoints, coordination workflows, and supplier-matching logic.

Run the full test suite from the repository root:

~~~bash
python -m pytest tests -v
~~~

To run the tests with a coverage report:

~~~bash
python -m pytest tests -v --cov --cov-report=term-missing
~~~

The current test suite contains:

- **19 API tests** covering health, inventory, shortages, forecasts, matching recommendations, coordination request generation, approval/rejection decisions, and notification-failure handling.
- **10 matching tests** covering distance calculations, unit allocation, supplier ranking, inventory limits, and empty or ineligible supplier cases.

The latest recorded coverage run reported **93% coverage for `api/main.py`** and **52% overall project coverage**. Coverage can change as the code and tests evolve; the terminal report is the current source of truth.

Coordination database operations, matching dependencies where appropriate, and email/WhatsApp notification calls are mocked in the API tests. The automated suite therefore does not write to the live Neon database or send real notifications. The live coordination workflow described below is a separate manual integration test.

## Testing the coordination workflow

1. Start the API with a valid Neon `DATABASE_URL`.
2. Open Swagger UI at `http://127.0.0.1:8000/docs`.
3. Call `GET /coordination/requests` to view saved requests.
4. To create requests, call `POST /coordination/requests/generate`. The endpoint avoids creating another set when requests already exist; it sends a summary email only when new requests are created.
5. Choose a request with `PENDING_APPROVAL` status.
6. Call `POST /coordination/requests/{request_id}/decision` with an `APPROVE` or `REJECT` decision and an optional note.
7. Call `GET /coordination/requests` again to verify the saved status and decision details.

Use separate pending requests to test approval and rejection. Decisions are persisted in Neon PostgreSQL. Email and WhatsApp delivery depends on valid credentials and, for WhatsApp, an active Twilio Sandbox join. Avoid repeatedly testing the live endpoint with real notification recipients unless you intend to send test messages.

## Model evaluation and matching checks

Run the reproducible project evaluation from the repository root:

~~~bash
python scripts/evaluate_project_metrics.py
~~~

### Forecast error

The Random Forest model was evaluated against a simple 7-day moving-average baseline on the same chronological holdout set.

| Metric | Result |
|---|---:|
| Training rows | 3,840 |
| Test rows | 1,024 |
| Random Forest MAE | **1.0824 units** |
| 7-day moving-average baseline MAE | 1.0914 units |
| MAE improvement over baseline | **0.82%** |

MAE is measured in predicted blood-demand units; lower is better. The model's MAE was modestly lower than the baseline on this evaluation split.

### Supplier over-allocation replay

The evaluation script also compares shared-inventory allocation with a controlled legacy simulation that resets a supplier's available surplus independently for each shortage case.

| Metric across 30 forecasted shortage cases | Reset-surplus simulation | Shared-inventory logic |
|---|---:|---:|
| Over-allocated recommendations | 1 | **0** |
| Over-allocated units | 2 | **0** |

The shared inventory state is decremented after each recommendation, preventing the same projected surplus units from being allocated more than once within the matching run. The reset-surplus column is a controlled simulation, **not a verified historical production count**.

These figures are evaluation results for the repository's synthetic dataset and current benchmark script; they are not clinical performance claims or evidence from live hospital operations.

## Dashboard screenshot

The dashboard below displays figures generated from the synthetic demo dataset.

![BloodLink dashboard](docs/images/bloodlink-dashboard.png)

## Limitations and future work

- **Synthetic data:** Inventory and demand are generated for demonstration and do not represent actual hospital stock.
- **Experimental forecasts:** Model outputs and supplier recommendations have not been clinically validated.
- **Simplified logistics:** Matching uses static geographic coordinates and straight-line distance. It does not model road travel time, transport constraints, blood-component compatibility rules, expiry, cold-chain logistics, or hospital operating procedures.
- **Simulated decisions:** Approving a request changes its workflow status only. It does not reserve, dispatch, or transfer blood.
- **Notification scope:** Email and WhatsApp messages are prototype workflow notifications, not integrations with hospital communication systems.
- **Production readiness:** Live hospital inventory integrations, identity and role-based access control, security and audit reviews, monitoring, clinical validation, regulatory review, and production-grade reliability remain future work.

## Author

**Amisha Singh**  
[GitHub](https://github.com/AmishaSingh0408)

---

If you find the project useful, feel free to explore the code and open an issue with feedback.
