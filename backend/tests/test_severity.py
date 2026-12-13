"""Unit tests for medical severity analysis."""

from app.schemas.healthcare import PatientTriageIn
from app.services.severity import analyze_medical_severity


def test_critical_cardiac_patient_triggers_critical_tier():
    patient = PatientTriageIn(
        patient_code="PT-CRIT-1",
        age=78,
        symptoms=["chest pain", "shortness of breath"],
        required_specialty="cardiac",
        heart_rate=142,
        spo2=85.5,
        bp_systolic=82,
        bp_diastolic=50,
        temperature_c=37.2,
        triage_level=1,
    )
    result = analyze_medical_severity(patient)
    assert result.urgency_tier == "CRITICAL"
    assert result.icu_required is True
    assert result.severity_score >= 75.0
    assert any("SpO2" in factor for factor in result.risk_factors)


def test_stable_low_acuity_patient():
    patient = PatientTriageIn(
        patient_code="PT-LOW-1",
        age=29,
        symptoms=["minor sprain"],
        required_specialty="general",
        heart_rate=76,
        spo2=99.0,
        bp_systolic=118,
        bp_diastolic=76,
        temperature_c=36.8,
        triage_level=5,
    )
    result = analyze_medical_severity(patient)
    assert result.urgency_tier == "LOW"
    assert result.icu_required is False
    assert result.severity_score < 28.0
