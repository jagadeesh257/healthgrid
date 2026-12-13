"""Hospital network seeding and real-time healthcare telemetry simulator."""

import asyncio
import random
import uuid

from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import Hospital, PatientEvent
from app.schemas.healthcare import PatientTriageIn
from app.services.alerts import (
    evaluate_hospital_congestion_alert,
    evaluate_patient_alert,
    ws_manager,
)
from app.services.hdfs_client import archive_batch_to_hdfs
from app.services.recommendation import compute_congestion_metrics, recommend_hospitals
from app.services.severity import analyze_medical_severity

SEED_HOSPITALS = [
    {
        "id": "HOSP-METRO-01",
        "name": "Metro General Trauma Center",
        "district": "Downtown Core",
        "latitude": 37.7793,
        "longitude": -122.4193,
        "total_beds": 320,
        "available_beds": 58,
        "icu_total": 48,
        "icu_available": 9,
        "er_wait_minutes": 24.0,
        "ambulance_queue": 2,
        "specialties": ["cardiac", "trauma", "neuro", "respiratory", "general"],
    },
    {
        "id": "HOSP-STJUDE-02",
        "name": "St. Jude Regional Medical",
        "district": "North Bay",
        "latitude": 37.8012,
        "longitude": -122.4368,
        "total_beds": 260,
        "available_beds": 92,
        "icu_total": 36,
        "icu_available": 14,
        "er_wait_minutes": 14.0,
        "ambulance_queue": 1,
        "specialties": ["cardiac", "respiratory", "pediatric", "general"],
    },
    {
        "id": "HOSP-PACIFIC-03",
        "name": "Pacific Heart & Neuro Institute",
        "district": "Westside",
        "latitude": 37.7621,
        "longitude": -122.4581,
        "total_beds": 210,
        "available_beds": 26,
        "icu_total": 40,
        "icu_available": 4,
        "er_wait_minutes": 38.0,
        "ambulance_queue": 4,
        "specialties": ["cardiac", "neuro", "general"],
    },
    {
        "id": "HOSP-HARBOR-04",
        "name": "Harborview Emergency Hospital",
        "district": "East Harbor",
        "latitude": 37.7524,
        "longitude": -122.3921,
        "total_beds": 180,
        "available_beds": 74,
        "icu_total": 24,
        "icu_available": 11,
        "er_wait_minutes": 12.0,
        "ambulance_queue": 0,
        "specialties": ["trauma", "pediatric", "respiratory", "general"],
    },
    {
        "id": "HOSP-VALLEY-05",
        "name": "Valley Crest Community Care",
        "district": "South Valley",
        "latitude": 37.7311,
        "longitude": -122.4312,
        "total_beds": 150,
        "available_beds": 68,
        "icu_total": 18,
        "icu_available": 8,
        "er_wait_minutes": 11.0,
        "ambulance_queue": 1,
        "specialties": ["pediatric", "general", "respiratory"],
    },
    {
        "id": "HOSP-APEX-06",
        "name": "Apex Trauma & Critical Care",
        "district": "Midtown",
        "latitude": 37.7715,
        "longitude": -122.4045,
        "total_beds": 240,
        "available_beds": 19,
        "icu_total": 44,
        "icu_available": 2,
        "er_wait_minutes": 51.0,
        "ambulance_queue": 5,
        "specialties": ["trauma", "cardiac", "neuro", "general"],
    },
]

SAMPLE_SCENARIOS = [
    ("cardiac", ["chest pain", "shortness of breath"], 1, 134, 87.5, 92, 58, 37.1),
    ("neuro", ["stroke symptoms", "dizziness"], 1, 108, 93.0, 188, 104, 36.9),
    ("respiratory", ["shortness of breath", "cough"], 2, 118, 89.2, 124, 78, 38.9),
    ("trauma", ["severe bleeding", "fracture"], 2, 126, 94.0, 96, 62, 36.7),
    ("pediatric", ["fever", "rash"], 3, 112, 97.5, 102, 66, 39.2),
    ("general", ["abdominal pain"], 4, 88, 98.4, 122, 78, 37.4),
]


def seed_initial_hospitals(db: Session) -> None:
    """Populate initial hospitals if the database is empty."""
    if db.query(Hospital).count() > 0:
        return

    for item in SEED_HOSPITALS:
        congestion_index, status = compute_congestion_metrics(
            total_beds=item["total_beds"],
            available_beds=item["available_beds"],
            icu_total=item["icu_total"],
            icu_available=item["icu_available"],
            er_wait_minutes=item["er_wait_minutes"],
            ambulance_queue=item["ambulance_queue"],
        )
        db.add(
            Hospital(
                **item,
                congestion_index=congestion_index,
                status=status,
            )
        )
    db.commit()


def process_patient_intake(db: Session, payload: PatientTriageIn) -> dict:
    """Analyze severity, compute hospital recommendations, persist, and trigger alerts."""
    hospitals = db.query(Hospital).all()
    severity = analyze_medical_severity(payload)
    recommendations = recommend_hospitals(payload, severity, hospitals, limit=3)
    top_rec = recommendations[0] if recommendations else None

    event_id = f"PAT-{uuid.uuid4().hex[:10].upper()}"
    patient_event = PatientEvent(
        id=event_id,
        patient_code=payload.patient_code,
        age=payload.age,
        symptoms=payload.symptoms,
        required_specialty=payload.required_specialty,
        heart_rate=payload.heart_rate,
        spo2=payload.spo2,
        bp_systolic=payload.bp_systolic,
        bp_diastolic=payload.bp_diastolic,
        temperature_c=payload.temperature_c,
        triage_level=payload.triage_level,
        severity_score=severity.severity_score,
        urgency_tier=severity.urgency_tier,
        latitude=payload.latitude,
        longitude=payload.longitude,
        recommended_hospital_id=top_rec.hospital_id if top_rec else None,
        recommendation_score=top_rec.overall_score if top_rec else None,
        estimated_eta_min=top_rec.estimated_eta_min if top_rec else None,
    )
    db.add(patient_event)

    # Update target hospital capacity on routing
    if top_rec:
        target = db.query(Hospital).filter(Hospital.id == top_rec.hospital_id).first()
        if target and target.available_beds > 0:
            target.available_beds = max(0, target.available_beds - 1)
            if severity.icu_required and target.icu_available > 0:
                target.icu_available = max(0, target.icu_available - 1)
            target.er_wait_minutes = round(min(120.0, target.er_wait_minutes + 1.5), 1)
            target.congestion_index, target.status = compute_congestion_metrics(
                target.total_beds,
                target.available_beds,
                target.icu_total,
                target.icu_available,
                target.er_wait_minutes,
                target.ambulance_queue,
            )
            evaluate_hospital_congestion_alert(db, target)

    alert = evaluate_patient_alert(
        db, patient_event, severity, top_rec.hospital_name if top_rec else None
    )
    db.commit()
    db.refresh(patient_event)

    return {
        "patient_event": patient_event,
        "severity": severity,
        "recommendations": recommendations,
        "alert": alert,
    }


async def run_background_simulator(stop_event: asyncio.Event) -> None:
    """Periodically simulate Kafka/Spark healthcare stream ticks in dev mode."""
    tick = 0
    archive_buffer: list[dict] = []

    while not stop_event.is_set():
        await asyncio.sleep(4.0)
        tick += 1
        db = SessionLocal()
        try:
            hospitals = db.query(Hospital).all()
            if not hospitals:
                seed_initial_hospitals(db)
                hospitals = db.query(Hospital).all()

            # Drift hospital telemetry smoothly (discharges & arrivals)
            for h in hospitals:
                bed_delta = random.randint(-2, 3)
                h.available_beds = max(0, min(h.total_beds, h.available_beds + bed_delta))
                icu_delta = random.randint(-1, 1)
                h.icu_available = max(0, min(h.icu_total, h.icu_available + icu_delta))
                h.er_wait_minutes = round(
                    max(6.0, min(95.0, h.er_wait_minutes + random.uniform(-3.5, 3.0))), 1
                )
                h.ambulance_queue = max(0, min(8, h.ambulance_queue + random.randint(-1, 1)))
                h.congestion_index, h.status = compute_congestion_metrics(
                    h.total_beds,
                    h.available_beds,
                    h.icu_total,
                    h.icu_available,
                    h.er_wait_minutes,
                    h.ambulance_queue,
                )
                evaluate_hospital_congestion_alert(db, h)
            db.commit()

            # Simulate an incoming patient triage event every tick
            spec, symptoms, esi, hr, spo2, sys_bp, dia_bp, temp = random.choice(
                SAMPLE_SCENARIOS
            )
            patient_in = PatientTriageIn(
                patient_code=f"PT-{random.randint(1000, 9999)}",
                age=random.randint(6, 86),
                symptoms=symptoms,
                required_specialty=spec,
                heart_rate=max(40, min(200, hr + random.randint(-8, 8))),
                spo2=round(max(78.0, min(100.0, spo2 + random.uniform(-1.5, 1.5))), 1),
                bp_systolic=max(70, min(220, sys_bp + random.randint(-10, 10))),
                bp_diastolic=max(40, min(130, dia_bp + random.randint(-6, 6))),
                temperature_c=round(temp + random.uniform(-0.3, 0.4), 1),
                triage_level=esi,
                latitude=round(37.765 + random.uniform(-0.035, 0.035), 4),
                longitude=round(-122.425 + random.uniform(-0.035, 0.035), 4),
            )
            result = process_patient_intake(db, patient_in)
            ev = result["patient_event"]
            archive_buffer.append(
                {
                    "event_id": ev.id,
                    "patient_code": ev.patient_code,
                    "severity_score": ev.severity_score,
                    "urgency_tier": ev.urgency_tier,
                    "recommended_hospital_id": ev.recommended_hospital_id,
                    "timestamp": ev.created_at.isoformat(),
                }
            )

            # Flush batch to HDFS / staging every 5 ticks
            if len(archive_buffer) >= 5:
                archive_batch_to_hdfs(db, "patient_events", archive_buffer)
                db.commit()
                archive_buffer.clear()

            await ws_manager.broadcast(
                "stream_update",
                {
                    "tick": tick,
                    "latest_patient_id": ev.id,
                    "urgency_tier": ev.urgency_tier,
                    "recommended_hospital_id": ev.recommended_hospital_id,
                    "alert_triggered": result["alert"] is not None,
                },
            )
        except Exception:
            db.rollback()
        finally:
            db.close()
