"""Pydantic request and response schemas for HEALTHGRID APIs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HospitalTelemetryIn(BaseModel):
    """Inbound telemetry payload from Kafka/Spark or edge hospital feeds."""

    id: str
    name: str | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    total_beds: int | None = Field(default=None, ge=1)
    available_beds: int = Field(ge=0)
    icu_total: int | None = Field(default=None, ge=0)
    icu_available: int = Field(ge=0)
    er_wait_minutes: float = Field(ge=0.0)
    ambulance_queue: int = Field(default=0, ge=0)
    specialties: list[str] | None = None


class HospitalOut(BaseModel):
    """Hospital capacity and live congestion representation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    district: str
    latitude: float
    longitude: float
    total_beds: int
    available_beds: int
    icu_total: int
    icu_available: int
    er_wait_minutes: float
    ambulance_queue: int
    congestion_index: float
    status: str
    specialties: list[str]
    updated_at: datetime


class PatientTriageIn(BaseModel):
    """Inbound patient vitals and triage intake payload."""

    patient_code: str = Field(default="PT-AUTO", max_length=64)
    age: int = Field(ge=0, le=120)
    symptoms: list[str] = Field(default_factory=list)
    required_specialty: str = Field(default="general")
    heart_rate: int = Field(ge=20, le=260)
    spo2: float = Field(ge=40.0, le=100.0)
    bp_systolic: int = Field(ge=40, le=280)
    bp_diastolic: int = Field(ge=20, le=180)
    temperature_c: float = Field(ge=30.0, le=44.0)
    triage_level: int = Field(default=3, ge=1, le=5, description="ESI 1 (most urgent) to 5")
    latitude: float = Field(default=37.7749)
    longitude: float = Field(default=-122.4194)


class SeverityAnalysis(BaseModel):
    """Computed medical severity score and clinical risk breakdown."""

    severity_score: float
    urgency_tier: Literal["CRITICAL", "HIGH", "MODERATE", "LOW"]
    icu_required: bool
    risk_factors: list[str]


class HospitalRecommendation(BaseModel):
    """Scored candidate hospital for routing a patient."""

    hospital_id: str
    hospital_name: str
    district: str
    overall_score: float
    congestion_index: float
    hospital_status: str
    distance_km: float
    estimated_eta_min: float
    er_wait_minutes: float
    available_beds: int
    icu_available: int
    specialty_match: bool
    reason: str


class PatientTriageResponse(BaseModel):
    """Result of patient severity assessment, smart routing, and any triggered alert."""

    patient_event_id: str
    patient_code: str
    severity: SeverityAnalysis
    recommended_hospital: HospitalRecommendation | None
    alternatives: list[HospitalRecommendation]
    alert_triggered: bool
    alert_id: str | None = None


class PatientEventOut(BaseModel):
    """Persisted patient routing record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    patient_code: str
    age: int
    symptoms: list[str]
    required_specialty: str
    heart_rate: int
    spo2: float
    bp_systolic: int
    bp_diastolic: int
    temperature_c: float
    triage_level: int
    severity_score: float
    urgency_tier: str
    recommended_hospital_id: str | None
    recommendation_score: float | None
    estimated_eta_min: float | None
    created_at: datetime


class EmergencyAlertOut(BaseModel):
    """Emergency alert returned to operators and dashboard."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    alert_type: str
    severity: str
    hospital_id: str | None
    patient_event_id: str | None
    title: str
    message: str
    acknowledged: bool
    acknowledged_by: str | None
    created_at: datetime
    acknowledged_at: datetime | None


class AlertAckIn(BaseModel):
    """Operator acknowledgment request."""

    acknowledged_by: str = Field(default="Dispatch Lead", min_length=1, max_length=100)


class AnalyticsOverviewOut(BaseModel):
    """Aggregated real-time KPIs across the hospital network."""

    total_hospitals: int
    hospitals_overloaded: int
    total_patients_routed: int
    critical_patients_count: int
    active_alerts_count: int
    avg_network_congestion: float
    avg_er_wait_minutes: float
    total_available_beds: int
    total_icu_available: int
    load_balance_efficiency_pct: float
    hdfs_batches_archived: int


class HdfsArchiveOut(BaseModel):
    """HDFS batch archival entry."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset: str
    hdfs_path: str
    record_count: int
    storage_backend: str
    created_at: datetime
