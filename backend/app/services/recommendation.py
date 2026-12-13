"""Congestion scoring and smart hospital recommendation engine."""

import math

from app.db.models import Hospital
from app.schemas.healthcare import (
    HospitalRecommendation,
    PatientTriageIn,
    SeverityAnalysis,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    radius_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return round(radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def compute_congestion_metrics(
    total_beds: int,
    available_beds: int,
    icu_total: int,
    icu_available: int,
    er_wait_minutes: float,
    ambulance_queue: int,
) -> tuple[float, str]:
    """Compute a 0-100 congestion index and operational status label."""
    bed_occ = ((total_beds - min(available_beds, total_beds)) / max(1, total_beds)) * 100.0
    icu_occ = (
        ((icu_total - min(icu_available, icu_total)) / max(1, icu_total)) * 100.0
        if icu_total > 0
        else bed_occ
    )
    wait_pressure = min(100.0, (er_wait_minutes / 90.0) * 100.0)
    queue_pressure = min(100.0, ambulance_queue * 14.0)

    congestion_index = round(
        min(
            100.0,
            0.40 * bed_occ + 0.30 * icu_occ + 0.20 * wait_pressure + 0.10 * queue_pressure,
        ),
        2,
    )

    if congestion_index >= 85.0 or available_beds == 0:
        status = "DIVERT"
    elif congestion_index >= 68.0:
        status = "CONGESTED"
    elif congestion_index >= 45.0:
        status = "ELEVATED"
    else:
        status = "NORMAL"

    return congestion_index, status


def recommend_hospitals(
    patient: PatientTriageIn,
    severity: SeverityAnalysis,
    hospitals: list[Hospital],
    limit: int = 3,
) -> list[HospitalRecommendation]:
    """Rank hospitals using severity urgency, congestion penalty, ICU/specialty fit, and ETA."""
    if not hospitals:
        return []

    required_spec = patient.required_specialty.strip().lower()
    is_critical = severity.urgency_tier in ("CRITICAL", "HIGH")

    scored: list[HospitalRecommendation] = []
    for hospital in hospitals:
        distance_km = haversine_km(
            patient.latitude, patient.longitude, hospital.latitude, hospital.longitude
        )
        # Urban emergency transport speed ~42 km/h => ~1.43 min/km + 2 min dispatch overhead
        travel_min = round(2.0 + distance_km * 1.43, 1)
        total_eta_min = round(travel_min + (hospital.er_wait_minutes * (0.25 if is_critical else 0.65)), 1)

        hospital_specs = {s.strip().lower() for s in (hospital.specialties or [])}
        specialty_match = required_spec == "general" or required_spec in hospital_specs

        # Dynamic weight tuning: critical patients prioritize travel time, ICU & specialty over wait
        if severity.urgency_tier == "CRITICAL":
            score = 100.0
            score -= hospital.congestion_index * 0.32
            score -= min(35.0, travel_min * 1.35)
            score -= min(15.0, hospital.er_wait_minutes * 0.18)
            score += 18.0 if specialty_match else -22.0
            if severity.icu_required:
                score += 16.0 if hospital.icu_available > 0 else -38.0
        else:
            score = 100.0
            score -= hospital.congestion_index * 0.52
            score -= min(28.0, travel_min * 0.9)
            score -= min(25.0, hospital.er_wait_minutes * 0.35)
            score += 14.0 if specialty_match else -12.0

        # Bed availability & diversion penalties
        if hospital.available_beds <= 0:
            score -= 45.0
        elif hospital.available_beds <= 5:
            score -= 12.0

        if hospital.status == "DIVERT":
            score -= 20.0

        bounded_score = round(max(0.0, min(100.0, score)), 2)

        reasons = []
        if specialty_match:
            reasons.append(f"{patient.required_specialty} ready")
        else:
            reasons.append("general ED fallback")
        if severity.icu_required:
            reasons.append(
                f"{hospital.icu_available} ICU beds free"
                if hospital.icu_available > 0
                else "no ICU beds"
            )
        reasons.append(f"{hospital.congestion_index:.0f}% congestion")
        reasons.append(f"{distance_km:.1f} km away")

        scored.append(
            HospitalRecommendation(
                hospital_id=hospital.id,
                hospital_name=hospital.name,
                district=hospital.district,
                overall_score=bounded_score,
                congestion_index=hospital.congestion_index,
                hospital_status=hospital.status,
                distance_km=distance_km,
                estimated_eta_min=total_eta_min,
                er_wait_minutes=hospital.er_wait_minutes,
                available_beds=hospital.available_beds,
                icu_available=hospital.icu_available,
                specialty_match=specialty_match,
                reason=" · ".join(reasons),
            )
        )

    scored.sort(key=lambda item: item.overall_score, reverse=True)
    return scored[:limit]
