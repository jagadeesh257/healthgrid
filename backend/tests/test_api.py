"""Integration tests for FastAPI endpoints."""

import os

os.environ["SIMULATOR_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./test_healthgrid.db"

from fastapi.testclient import TestClient

from app.main import app


def test_end_to_end_triage_and_alert_ack():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["hospitals_tracked"] >= 6

        triage_resp = client.post(
            "/api/patients/triage",
            json={
                "patient_code": "PT-TEST-99",
                "age": 72,
                "symptoms": ["chest pain", "shortness of breath"],
                "required_specialty": "cardiac",
                "heart_rate": 140,
                "spo2": 86.0,
                "bp_systolic": 84,
                "bp_diastolic": 52,
                "temperature_c": 37.1,
                "triage_level": 1,
                "latitude": 37.7749,
                "longitude": -122.4194,
            },
        )
        assert triage_resp.status_code == 200
        data = triage_resp.json()
        assert data["severity"]["urgency_tier"] == "CRITICAL"
        assert data["recommended_hospital"] is not None
        assert data["alert_triggered"] is True

        ack_resp = client.post(
            f"/api/alerts/{data['alert_id']}/acknowledge",
            json={"acknowledged_by": "Unit Test Operator"},
        )
        assert ack_resp.status_code == 200
        assert ack_resp.json()["acknowledged"] is True

        overview = client.get("/api/analytics/overview")
        assert overview.status_code == 200
        assert overview.json()["total_patients_routed"] >= 1
