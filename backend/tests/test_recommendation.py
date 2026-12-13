"""Unit tests for congestion metrics and smart hospital recommendation engine."""

from app.db.models import Hospital
from app.schemas.healthcare import PatientTriageIn
from app.services.recommendation import compute_congestion_metrics, recommend_hospitals
from app.services.severity import analyze_medical_severity


def test_congestion_status_thresholds():
    idx_normal, status_normal = compute_congestion_metrics(
        total_beds=100, available_beds=70, icu_total=20, icu_available=15, er_wait_minutes=12.0, ambulance_queue=0
    )
    assert idx_normal < 45.0
    assert status_normal == "NORMAL"

    idx_divert, status_divert = compute_congestion_metrics(
        total_beds=100, available_beds=2, icu_total=20, icu_available=0, er_wait_minutes=85.0, ambulance_queue=6
    )
    assert idx_divert >= 85.0
    assert status_divert == "DIVERT"


def test_recommendation_prefers_low_congestion_specialty_icu_hospital():
    hospitals = [
        Hospital(
            id="H-OVERLOADED",
            name="Overloaded General",
            district="Core",
            latitude=37.7750,
            longitude=-122.4190,
            total_beds=200,
            available_beds=4,
            icu_total=20,
            icu_available=0,
            er_wait_minutes=75.0,
            ambulance_queue=5,
            congestion_index=91.0,
            status="DIVERT",
            specialties=["general"],
        ),
        Hospital(
            id="H-OPTIMAL",
            name="Optimal Heart Center",
            district="Bay",
            latitude=37.7810,
            longitude=-122.4210,
            total_beds=220,
            available_beds=80,
            icu_total=30,
            icu_available=12,
            er_wait_minutes=14.0,
            ambulance_queue=1,
            congestion_index=34.0,
            status="NORMAL",
            specialties=["cardiac", "general"],
        ),
    ]

    patient = PatientTriageIn(
        patient_code="PT-CARD-1",
        age=66,
        symptoms=["chest pain"],
        required_specialty="cardiac",
        heart_rate=136,
        spo2=87.0,
        bp_systolic=90,
        bp_diastolic=56,
        temperature_c=37.0,
        triage_level=1,
        latitude=37.7749,
        longitude=-122.4194,
    )
    severity = analyze_medical_severity(patient)
    recs = recommend_hospitals(patient, severity, hospitals, limit=2)

    assert len(recs) == 2
    assert recs[0].hospital_id == "H-OPTIMAL"
    assert recs[0].specialty_match is True
    assert recs[0].overall_score > recs[1].overall_score
