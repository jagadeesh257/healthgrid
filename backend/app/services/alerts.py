"""Emergency alert evaluation and WebSocket live-stream broadcasting."""

import json
import uuid
from datetime import datetime, timezone

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import EmergencyAlert, Hospital, PatientEvent
from app.schemas.healthcare import SeverityAnalysis


class ConnectionManager:
    """Tracks active dashboard WebSocket connections for real-time updates."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: dict) -> None:
        message = json.dumps(
            {
                "type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": payload,
            },
            default=str,
        )
        stale: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:
                stale.append(connection)
        for conn in stale:
            self.disconnect(conn)


ws_manager = ConnectionManager()


def evaluate_patient_alert(
    db: Session,
    patient_event: PatientEvent,
    severity: SeverityAnalysis,
    hospital_name: str | None,
) -> EmergencyAlert | None:
    """Create an emergency alert if patient severity crosses critical thresholds."""
    if severity.urgency_tier != "CRITICAL" and patient_event.spo2 >= settings.critical_spo2_threshold:
        return None

    alert = EmergencyAlert(
        id=f"ALT-{uuid.uuid4().hex[:10].upper()}",
        alert_type="CRITICAL_PATIENT",
        severity="CRITICAL",
        hospital_id=patient_event.recommended_hospital_id,
        patient_event_id=patient_event.id,
        title=f"Critical Triage {patient_event.patient_code} ({patient_event.required_specialty.upper()})",
        message=(
            f"Severity {severity.severity_score:.1f}/100 | SpO2 {patient_event.spo2:.1f}% | "
            f"HR {patient_event.heart_rate} bpm | Routed to {hospital_name or 'Pending Dispatch'}."
        ),
    )
    db.add(alert)
    return alert


def evaluate_hospital_congestion_alert(
    db: Session, hospital: Hospital
) -> EmergencyAlert | None:
    """Emit a surge alert when a hospital enters diversion or critical congestion."""
    if (
        hospital.congestion_index < settings.congestion_alert_threshold
        and hospital.icu_available > 0
    ):
        return None

    # Deduplicate unacknowledged surge alerts for the same hospital
    existing = (
        db.query(EmergencyAlert)
        .filter(
            EmergencyAlert.hospital_id == hospital.id,
            EmergencyAlert.alert_type == "HOSPITAL_SURGE",
            EmergencyAlert.acknowledged.is_(False),
        )
        .first()
    )
    if existing:
        return None

    alert_severity = "CRITICAL" if hospital.status == "DIVERT" else "HIGH"
    alert = EmergencyAlert(
        id=f"ALT-{uuid.uuid4().hex[:10].upper()}",
        alert_type="HOSPITAL_SURGE",
        severity=alert_severity,
        hospital_id=hospital.id,
        title=f"Surge Warning: {hospital.name} ({hospital.status})",
        message=(
            f"Congestion at {hospital.congestion_index:.1f}% | "
            f"Beds: {hospital.available_beds}/{hospital.total_beds} | "
            f"ICU free: {hospital.icu_available}/{hospital.icu_total} | "
            f"ER Wait: {hospital.er_wait_minutes:.0f} min."
        ),
    )
    db.add(alert)
    return alert
