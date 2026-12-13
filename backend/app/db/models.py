"""ORM models for hospitals, patient triage events, emergency alerts, and HDFS archives."""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Hospital(Base):
    """Real-time hospital capacity, telemetry, and congestion metrics."""

    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    total_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    available_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    icu_total: Mapped[int] = mapped_column(Integer, nullable=False)
    icu_available: Mapped[int] = mapped_column(Integer, nullable=False)
    er_wait_minutes: Mapped[float] = mapped_column(Float, default=15.0)
    ambulance_queue: Mapped[int] = mapped_column(Integer, default=0)
    congestion_index: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="NORMAL")
    specialties: Mapped[list[str]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PatientEvent(Base):
    """Ingested patient triage event and smart hospital recommendation outcome."""

    __tablename__ = "patient_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_code: Mapped[str] = mapped_column(String(64), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    symptoms: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_specialty: Mapped[str] = mapped_column(String(64), nullable=False)
    heart_rate: Mapped[int] = mapped_column(Integer, nullable=False)
    spo2: Mapped[float] = mapped_column(Float, nullable=False)
    bp_systolic: Mapped[int] = mapped_column(Integer, nullable=False)
    bp_diastolic: Mapped[int] = mapped_column(Integer, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    triage_level: Mapped[int] = mapped_column(Integer, nullable=False)
    severity_score: Mapped[float] = mapped_column(Float, nullable=False)
    urgency_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_hospital_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("hospitals.id"), nullable=True
    )
    recommendation_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_eta_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EmergencyAlert(Base):
    """Critical patient or hospital surge alert requiring operator visibility."""

    __tablename__ = "emergency_alerts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    hospital_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    patient_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class HdfsArchiveLog(Base):
    """Metadata log of healthcare telemetry batches archived to HDFS."""

    __tablename__ = "hdfs_archive_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset: Mapped[str] = mapped_column(String(64), nullable=False)
    hdfs_path: Mapped[str] = mapped_column(String(512), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
