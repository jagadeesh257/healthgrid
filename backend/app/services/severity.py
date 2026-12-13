"""Medical severity scoring and clinical risk factor analysis."""

from app.schemas.healthcare import PatientTriageIn, SeverityAnalysis

HIGH_RISK_SYMPTOMS = {
    "chest pain",
    "shortness of breath",
    "stroke symptoms",
    "severe bleeding",
    "unconscious",
    "seizure",
    "anaphylaxis",
    "cardiac arrest",
}


def analyze_medical_severity(patient: PatientTriageIn) -> SeverityAnalysis:
    """Compute a 0-100 clinical severity score and urgency tier from vitals and ESI triage."""
    risk_factors: list[str] = []

    # Baseline score from ESI triage level (1 = immediate life threat, 5 = non-urgent)
    esi_base = {1: 68.0, 2: 50.0, 3: 32.0, 4: 18.0, 5: 8.0}[patient.triage_level]
    score = esi_base

    if patient.triage_level <= 2:
        risk_factors.append(f"High-acuity ESI level {patient.triage_level}")

    # Oxygen saturation risk
    if patient.spo2 < 88.0:
        score += 24.0
        risk_factors.append(f"Critical hypoxemia (SpO2 {patient.spo2:.1f}%)")
    elif patient.spo2 < 92.0:
        score += 14.0
        risk_factors.append(f"Low oxygen saturation (SpO2 {patient.spo2:.1f}%)")

    # Heart rate extremes
    if patient.heart_rate >= 135 or patient.heart_rate <= 42:
        score += 16.0
        risk_factors.append(f"Severe heart rate abnormality ({patient.heart_rate} bpm)")
    elif patient.heart_rate >= 115 or patient.heart_rate <= 50:
        score += 8.0
        risk_factors.append(f"Abnormal heart rate ({patient.heart_rate} bpm)")

    # Blood pressure extremes
    if patient.bp_systolic < 85 or patient.bp_systolic >= 195:
        score += 15.0
        risk_factors.append(
            f"Critical blood pressure ({patient.bp_systolic}/{patient.bp_diastolic} mmHg)"
        )
    elif patient.bp_systolic < 95 or patient.bp_systolic >= 165:
        score += 7.0
        risk_factors.append(
            f"Elevated/low blood pressure ({patient.bp_systolic}/{patient.bp_diastolic} mmHg)"
        )

    # Temperature extremes
    if patient.temperature_c >= 39.8 or patient.temperature_c <= 35.0:
        score += 9.0
        risk_factors.append(f"Critical temperature ({patient.temperature_c:.1f}°C)")
    elif patient.temperature_c >= 38.5:
        score += 4.0
        risk_factors.append(f"High fever ({patient.temperature_c:.1f}°C)")

    # Age vulnerability modifier
    if patient.age >= 75 or patient.age <= 3:
        score += 6.0
        risk_factors.append(f"Vulnerable age bracket ({patient.age} yrs)")

    # High-risk symptom keywords
    normalized_symptoms = {s.strip().lower() for s in patient.symptoms}
    matched_high_risk = sorted(normalized_symptoms & HIGH_RISK_SYMPTOMS)
    if matched_high_risk:
        score += min(12.0, 5.0 * len(matched_high_risk))
        risk_factors.append(f"High-risk symptoms: {', '.join(matched_high_risk)}")

    bounded_score = round(min(100.0, max(0.0, score)), 2)

    if bounded_score >= 75.0 or patient.triage_level == 1 or patient.spo2 < 88.0:
        urgency_tier = "CRITICAL"
    elif bounded_score >= 52.0 or patient.triage_level == 2:
        urgency_tier = "HIGH"
    elif bounded_score >= 28.0:
        urgency_tier = "MODERATE"
    else:
        urgency_tier = "LOW"

    icu_required = urgency_tier == "CRITICAL" or patient.spo2 < 90.0 or patient.bp_systolic < 85

    if not risk_factors:
        risk_factors.append("Vitals within stable baseline parameters")

    return SeverityAnalysis(
        severity_score=bounded_score,
        urgency_tier=urgency_tier,
        icu_required=icu_required,
        risk_factors=risk_factors,
    )
