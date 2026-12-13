"""Apache Kafka telemetry producer for patient arrivals and hospital capacity updates."""

import json
import os
import random
import time
from datetime import datetime, timezone

from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPIC_PATIENTS = os.getenv("KAFKA_TOPIC_PATIENTS", "patient-arrivals")
TOPIC_HOSPITALS = os.getenv("KAFKA_TOPIC_HOSPITALS", "hospital-metrics")
STREAM_INTERVAL_SEC = float(os.getenv("STREAM_INTERVAL_SEC", "2.5"))

HOSPITALS = [
    ("HOSP-METRO-01", 320, 48),
    ("HOSP-STJUDE-02", 260, 36),
    ("HOSP-PACIFIC-03", 210, 40),
    ("HOSP-HARBOR-04", 180, 24),
    ("HOSP-VALLEY-05", 150, 18),
    ("HOSP-APEX-06", 240, 44),
]

PATIENT_PROFILES = [
    ("cardiac", ["chest pain", "shortness of breath"], 1, 134, 87.5, 92, 58, 37.1),
    ("neuro", ["stroke symptoms", "dizziness"], 1, 108, 93.0, 188, 104, 36.9),
    ("respiratory", ["shortness of breath", "fever"], 2, 118, 89.2, 124, 78, 38.9),
    ("trauma", ["severe bleeding", "fracture"], 2, 126, 94.0, 96, 62, 36.7),
    ("pediatric", ["fever", "rash"], 3, 112, 97.5, 102, 66, 39.2),
    ("general", ["abdominal pain"], 4, 88, 98.4, 122, 78, 37.4),
]


def create_producer_with_retry() -> KafkaProducer:
    """Connect to Kafka broker with exponential backoff."""
    delay = 2.0
    while True:
        try:
            producer = KafkaProducer(
                bootstrap_servers=BOOTSTRAP_SERVERS.split(","),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                acks="all",
                retries=5,
            )
            print(f"[KafkaProducer] Connected to {BOOTSTRAP_SERVERS}")
            return producer
        except NoBrokersAvailable:
            print(f"[KafkaProducer] Broker unavailable at {BOOTSTRAP_SERVERS}, retrying in {delay}s...")
            time.sleep(delay)
            delay = min(15.0, delay * 1.5)


def main() -> None:
    """Continuously emit realistic hospital and patient stream events to Kafka."""
    producer = create_producer_with_retry()

    while True:
        now_iso = datetime.now(timezone.utc).isoformat()

        # Emit hospital telemetry updates
        for hosp_id, total_beds, icu_total in HOSPITALS:
            available_beds = random.randint(4, int(total_beds * 0.45))
            icu_available = random.randint(0, int(icu_total * 0.45))
            hospital_event = {
                "id": hosp_id,
                "total_beds": total_beds,
                "available_beds": available_beds,
                "icu_total": icu_total,
                "icu_available": icu_available,
                "er_wait_minutes": round(random.uniform(8.0, 68.0), 1),
                "ambulance_queue": random.randint(0, 6),
                "timestamp": now_iso,
            }
            producer.send(TOPIC_HOSPITALS, value=hospital_event)

        # Emit incoming patient triage event
        spec, symptoms, esi, hr, spo2, sys_bp, dia_bp, temp = random.choice(PATIENT_PROFILES)
        patient_event = {
            "patient_code": f"PT-{random.randint(1000, 9999)}",
            "age": random.randint(5, 88),
            "symptoms": symptoms,
            "required_specialty": spec,
            "heart_rate": max(40, min(200, hr + random.randint(-10, 10))),
            "spo2": round(max(78.0, min(100.0, spo2 + random.uniform(-2.0, 2.0))), 1),
            "bp_systolic": max(70, min(220, sys_bp + random.randint(-10, 10))),
            "bp_diastolic": max(40, min(130, dia_bp + random.randint(-6, 6))),
            "temperature_c": round(temp + random.uniform(-0.3, 0.4), 1),
            "triage_level": esi,
            "latitude": round(37.765 + random.uniform(-0.035, 0.035), 4),
            "longitude": round(-122.425 + random.uniform(-0.035, 0.035), 4),
            "timestamp": now_iso,
        }
        producer.send(TOPIC_PATIENTS, value=patient_event)
        producer.flush()

        print(f"[KafkaProducer] Published patient={patient_event['patient_code']} + {len(HOSPITALS)} hospital events")
        time.sleep(STREAM_INTERVAL_SEC)


if __name__ == "__main__":
    main()
