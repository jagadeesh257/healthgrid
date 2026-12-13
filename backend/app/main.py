"""FastAPI application entrypoint for HEALTHGRID."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import SessionLocal, get_db, init_db
from app.db.models import EmergencyAlert, HdfsArchiveLog, Hospital, PatientEvent
from app.schemas.healthcare import (
    AlertAckIn,
    AnalyticsOverviewOut,
    EmergencyAlertOut,
    HdfsArchiveOut,
    HospitalOut,
    HospitalTelemetryIn,
    PatientEventOut,
    PatientTriageIn,
    PatientTriageResponse,
)
from app.services.alerts import evaluate_hospital_congestion_alert, ws_manager
from app.services.hdfs_client import archive_batch_to_hdfs
from app.services.recommendation import compute_congestion_metrics
from app.services.simulator import (
    process_patient_intake,
    run_background_simulator,
    seed_initial_hospitals,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema, seed network, and start simulator if enabled."""
    init_db()
    db = SessionLocal()
    try:
        seed_initial_hospitals(db)
    finally:
        db.close()

    stop_event = asyncio.Event()
    sim_task: asyncio.Task | None = None
    if settings.simulator_enabled:
        sim_task = asyncio.create_task(run_background_simulator(stop_event))

    yield

    if sim_task:
        stop_event.set()
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="HEALTHGRID API",
    description="Real-Time Healthcare Load Balancing System (Kafka, Spark, FastAPI, PostgreSQL, HDFS)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Return service and database readiness status."""
    hospital_count = db.query(Hospital).count()
    return {
        "status": "healthy",
        "service": settings.app_name,
        "environment": settings.app_env,
        "simulator_enabled": settings.simulator_enabled,
        "hospitals_tracked": hospital_count,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/hospitals", response_model=list[HospitalOut])
def list_hospitals(db: Session = Depends(get_db)) -> list[Hospital]:
    """List all hospitals sorted by lowest congestion first."""
    return db.query(Hospital).order_by(Hospital.congestion_index.asc()).all()


@app.post("/api/hospitals/telemetry", response_model=HospitalOut)
async def ingest_hospital_telemetry(
    payload: HospitalTelemetryIn, db: Session = Depends(get_db)
) -> Hospital:
    """Ingest real-time hospital bed and ER telemetry from Kafka/Spark streams."""
    hospital = db.query(Hospital).filter(Hospital.id == payload.id).first()

    if hospital is None:
        if not payload.name or payload.total_beds is None or payload.icu_total is None:
            raise HTTPException(
                status_code=404,
                detail="Unknown hospital; provide name, total_beds, and icu_total to register.",
            )
        hospital = Hospital(
            id=payload.id,
            name=payload.name,
            district=payload.district or "Metro",
            latitude=payload.latitude or 37.7749,
            longitude=payload.longitude or -122.4194,
            total_beds=payload.total_beds,
            available_beds=payload.available_beds,
            icu_total=payload.icu_total,
            icu_available=payload.icu_available,
            er_wait_minutes=payload.er_wait_minutes,
            ambulance_queue=payload.ambulance_queue,
            specialties=payload.specialties or ["general"],
        )
        db.add(hospital)
    else:
        if payload.total_beds is not None:
            hospital.total_beds = payload.total_beds
        if payload.icu_total is not None:
            hospital.icu_total = payload.icu_total
        hospital.available_beds = min(hospital.total_beds, payload.available_beds)
        hospital.icu_available = min(hospital.icu_total, payload.icu_available)
        hospital.er_wait_minutes = payload.er_wait_minutes
        hospital.ambulance_queue = payload.ambulance_queue
        if payload.specialties is not None:
            hospital.specialties = payload.specialties

    hospital.congestion_index, hospital.status = compute_congestion_metrics(
        hospital.total_beds,
        hospital.available_beds,
        hospital.icu_total,
        hospital.icu_available,
        hospital.er_wait_minutes,
        hospital.ambulance_queue,
    )
    hospital.updated_at = datetime.now(timezone.utc)

    alert = evaluate_hospital_congestion_alert(db, hospital)
    db.commit()
    db.refresh(hospital)

    await ws_manager.broadcast(
        "hospital_telemetry",
        {"hospital_id": hospital.id, "congestion_index": hospital.congestion_index, "alert": bool(alert)},
    )
    return hospital


@app.post("/api/patients/triage", response_model=PatientTriageResponse)
async def triage_and_route_patient(
    payload: PatientTriageIn, db: Session = Depends(get_db)
) -> PatientTriageResponse:
    """Analyze patient severity, recommend optimal hospitals, and emit emergency alerts."""
    result = process_patient_intake(db, payload)
    event = result["patient_event"]
    recommendations = result["recommendations"]
    alert = result["alert"]

    await ws_manager.broadcast(
        "patient_routed",
        {
            "patient_event_id": event.id,
            "urgency_tier": event.urgency_tier,
            "recommended_hospital_id": event.recommended_hospital_id,
            "alert_id": alert.id if alert else None,
        },
    )

    return PatientTriageResponse(
        patient_event_id=event.id,
        patient_code=event.patient_code,
        severity=result["severity"],
        recommended_hospital=recommendations[0] if recommendations else None,
        alternatives=recommendations[1:],
        alert_triggered=alert is not None,
        alert_id=alert.id if alert else None,
    )


@app.get("/api/patients/recent", response_model=list[PatientEventOut])
def list_recent_patients(limit: int = 20, db: Session = Depends(get_db)) -> list[PatientEvent]:
    """Return most recent patient triage and routing events."""
    return (
        db.query(PatientEvent)
        .order_by(PatientEvent.created_at.desc())
        .limit(min(limit, 100))
        .all()
    )


@app.get("/api/alerts", response_model=list[EmergencyAlertOut])
def list_alerts(
    only_unacknowledged: bool = False,
    limit: int = 30,
    db: Session = Depends(get_db),
) -> list[EmergencyAlert]:
    """Return active and recent emergency alerts."""
    query = db.query(EmergencyAlert)
    if only_unacknowledged:
        query = query.filter(EmergencyAlert.acknowledged.is_(False))
    return query.order_by(EmergencyAlert.created_at.desc()).limit(min(limit, 100)).all()


@app.post("/api/alerts/{alert_id}/acknowledge", response_model=EmergencyAlertOut)
async def acknowledge_alert(
    alert_id: str,
    body: AlertAckIn,
    db: Session = Depends(get_db),
) -> EmergencyAlert:
    """Mark an emergency alert as acknowledged by an operator."""
    alert = db.query(EmergencyAlert).filter(EmergencyAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Emergency alert not found")

    alert.acknowledged = True
    alert.acknowledged_by = body.acknowledged_by
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)

    await ws_manager.broadcast("alert_acknowledged", {"alert_id": alert.id})
    return alert


@app.get("/api/analytics/overview", response_model=AnalyticsOverviewOut)
def get_analytics_overview(db: Session = Depends(get_db)) -> AnalyticsOverviewOut:
    """Compute real-time network KPIs and load-balancing efficiency."""
    hospitals = db.query(Hospital).all()
    total_hospitals = len(hospitals)
    overloaded = sum(1 for h in hospitals if h.status in ("CONGESTED", "DIVERT"))
    avg_congestion = (
        round(sum(h.congestion_index for h in hospitals) / total_hospitals, 1)
        if total_hospitals
        else 0.0
    )
    avg_wait = (
        round(sum(h.er_wait_minutes for h in hospitals) / total_hospitals, 1)
        if total_hospitals
        else 0.0
    )
    avail_beds = sum(h.available_beds for h in hospitals)
    avail_icu = sum(h.icu_available for h in hospitals)

    # Load balance efficiency: 100 minus spread/std-dev penalty of congestion across hospitals
    if total_hospitals > 1:
        variance = sum((h.congestion_index - avg_congestion) ** 2 for h in hospitals) / total_hospitals
        std_dev = variance ** 0.5
        efficiency = round(max(40.0, min(99.5, 100.0 - std_dev * 1.15)), 1)
    else:
        efficiency = 95.0

    total_patients = db.query(PatientEvent).count()
    critical_patients = (
        db.query(PatientEvent).filter(PatientEvent.urgency_tier == "CRITICAL").count()
    )
    active_alerts = (
        db.query(EmergencyAlert).filter(EmergencyAlert.acknowledged.is_(False)).count()
    )
    hdfs_batches = db.query(HdfsArchiveLog).count()

    return AnalyticsOverviewOut(
        total_hospitals=total_hospitals,
        hospitals_overloaded=overloaded,
        total_patients_routed=total_patients,
        critical_patients_count=critical_patients,
        active_alerts_count=active_alerts,
        avg_network_congestion=avg_congestion,
        avg_er_wait_minutes=avg_wait,
        total_available_beds=avail_beds,
        total_icu_available=avail_icu,
        load_balance_efficiency_pct=efficiency,
        hdfs_batches_archived=hdfs_batches,
    )


@app.get("/api/storage/hdfs", response_model=list[HdfsArchiveOut])
def list_hdfs_archives(limit: int = 15, db: Session = Depends(get_db)) -> list[HdfsArchiveLog]:
    """Return recent HDFS batch archival entries."""
    return (
        db.query(HdfsArchiveLog)
        .order_by(HdfsArchiveLog.created_at.desc())
        .limit(min(limit, 50))
        .all()
    )


@app.post("/api/storage/hdfs/flush", response_model=HdfsArchiveOut)
def flush_snapshot_to_hdfs(db: Session = Depends(get_db)) -> HdfsArchiveLog:
    """Archive a current hospital network snapshot batch to HDFS."""
    hospitals = db.query(Hospital).all()
    records = [
        {
            "id": h.id,
            "name": h.name,
            "congestion_index": h.congestion_index,
            "available_beds": h.available_beds,
            "icu_available": h.icu_available,
            "er_wait_minutes": h.er_wait_minutes,
            "status": h.status,
            "updated_at": h.updated_at.isoformat(),
        }
        for h in hospitals
    ]
    entry = archive_batch_to_hdfs(db, "hospital_snapshots", records)
    db.commit()
    db.refresh(entry)
    return entry


@app.websocket("/ws/live")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Real-time WebSocket stream for dashboard live updates."""
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
