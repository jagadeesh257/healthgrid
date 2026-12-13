"""Apache Spark Structured Streaming pipeline for HEALTHGRID.

Consumes `patient-arrivals` and `hospital-metrics` from Kafka, computes windowed
hospital congestion and patient severity metrics, writes Parquet archives to HDFS,
forwards patient triage events & hospital telemetry to FastAPI/PostgreSQL, and emits
critical emergency alerts to Kafka `emergency-alerts`.
"""

import json
import os

import httpx
from kafka import KafkaProducer
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    ArrayType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
SPARK_MASTER = os.getenv("SPARK_MASTER_URL", "local[*]")
BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://backend:8000")
HDFS_DEFAULT_FS = os.getenv("HDFS_DEFAULT_FS", "hdfs://namenode:9000")

TOPIC_PATIENTS = os.getenv("KAFKA_TOPIC_PATIENTS", "patient-arrivals")
TOPIC_HOSPITALS = os.getenv("KAFKA_TOPIC_HOSPITALS", "hospital-metrics")
TOPIC_ALERTS = os.getenv("KAFKA_TOPIC_ALERTS", "emergency-alerts")

PATIENT_SCHEMA = StructType(
    [
        StructField("patient_code", StringType(), True),
        StructField("age", IntegerType(), True),
        StructField("symptoms", ArrayType(StringType()), True),
        StructField("required_specialty", StringType(), True),
        StructField("heart_rate", IntegerType(), True),
        StructField("spo2", DoubleType(), True),
        StructField("bp_systolic", IntegerType(), True),
        StructField("bp_diastolic", IntegerType(), True),
        StructField("temperature_c", DoubleType(), True),
        StructField("triage_level", IntegerType(), True),
        StructField("latitude", DoubleType(), True),
        StructField("longitude", DoubleType(), True),
        StructField("timestamp", StringType(), True),
    ]
)

HOSPITAL_SCHEMA = StructType(
    [
        StructField("id", StringType(), True),
        StructField("total_beds", IntegerType(), True),
        StructField("available_beds", IntegerType(), True),
        StructField("icu_total", IntegerType(), True),
        StructField("icu_available", IntegerType(), True),
        StructField("er_wait_minutes", DoubleType(), True),
        StructField("ambulance_queue", IntegerType(), True),
        StructField("timestamp", StringType(), True),
    ]
)


def process_patient_microbatch(batch_df: DataFrame, batch_id: int) -> None:
    """Route each microbatch of patients through FastAPI and publish critical alerts."""
    rows = batch_df.collect()
    if not rows:
        return

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP.split(","),
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    with httpx.Client(timeout=5.0) as client:
        for row in rows:
            payload = row.asDict(recursive=True)
            payload.pop("event_ts", None)
            try:
                resp = client.post(f"{BACKEND_API_URL}/api/patients/triage", json=payload)
                if resp.status_code == 200:
                    body = resp.json()
                    if body.get("alert_triggered"):
                        producer.send(
                            TOPIC_ALERTS,
                            value={
                                "alert_id": body.get("alert_id"),
                                "patient_code": body.get("patient_code"),
                                "severity": body.get("severity"),
                            },
                        )
            except Exception as exc:
                print(f"[SparkStreaming] Patient microbatch {batch_id} error: {exc}")
    producer.flush()
    producer.close()


def process_hospital_microbatch(batch_df: DataFrame, batch_id: int) -> None:
    """Forward updated hospital telemetry microbatches to FastAPI/PostgreSQL."""
    rows = batch_df.collect()
    if not rows:
        return

    with httpx.Client(timeout=5.0) as client:
        for row in rows:
            payload = row.asDict(recursive=True)
            payload.pop("event_ts", None)
            try:
                client.post(f"{BACKEND_API_URL}/api/hospitals/telemetry", json=payload)
            except Exception as exc:
                print(f"[SparkStreaming] Hospital microbatch {batch_id} error: {exc}")


def build_spark_session() -> SparkSession:
    """Create SparkSession with Kafka connector package."""
    return (
        SparkSession.builder.appName("HEALTHGRID-Streaming")
        .master(SPARK_MASTER)
        .config(
            "spark.jars.packages",
            "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1",
        )
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )


def main() -> None:
    """Start Spark Structured Streaming queries for patients, hospitals, and HDFS archival."""
    spark = build_spark_session()
    spark.sparkContext.setLogLevel("WARN")

    patients_raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", TOPIC_PATIENTS)
        .option("startingOffsets", "latest")
        .load()
    )

    patients_df = (
        patients_raw.select(F.from_json(F.col("value").cast("string"), PATIENT_SCHEMA).alias("data"))
        .select("data.*")
        .withColumn("event_ts", F.to_timestamp("timestamp"))
    )

    hospitals_raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", TOPIC_HOSPITALS)
        .option("startingOffsets", "latest")
        .load()
    )

    hospitals_df = (
        hospitals_raw.select(F.from_json(F.col("value").cast("string"), HOSPITAL_SCHEMA).alias("data"))
        .select("data.*")
        .withColumn("event_ts", F.to_timestamp("timestamp"))
    )

    # Query 1: Real-time patient triage & smart routing microbatches
    q_patients = (
        patients_df.writeStream.foreachBatch(process_patient_microbatch)
        .option("checkpointLocation", "/tmp/checkpoints/patients")
        .start()
    )

    # Query 2: Real-time hospital congestion telemetry updates
    q_hospitals = (
        hospitals_df.writeStream.foreachBatch(process_hospital_microbatch)
        .option("checkpointLocation", "/tmp/checkpoints/hospitals")
        .start()
    )

    # Query 3: Archive windowed hospital congestion metrics to HDFS in Parquet format
    windowed_hospitals = (
        hospitals_df.withWatermark("event_ts", "1 minute")
        .groupBy(F.window("event_ts", "30 seconds"), F.col("id").alias("hospital_id"))
        .agg(
            F.avg("available_beds").alias("avg_available_beds"),
            F.avg("icu_available").alias("avg_icu_available"),
            F.avg("er_wait_minutes").alias("avg_er_wait_minutes"),
            F.max("ambulance_queue").alias("max_ambulance_queue"),
        )
    )

    q_hdfs = (
        windowed_hospitals.writeStream.format("parquet")
        .option("path", f"{HDFS_DEFAULT_FS}/healthgrid/analytics/hospital_windows")
        .option("checkpointLocation", "/tmp/checkpoints/hdfs_hospitals")
        .outputMode("append")
        .start()
    )

    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
