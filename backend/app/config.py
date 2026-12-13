"""Application configuration settings for HEALTHGRID."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env file."""

    app_name: str = "HEALTHGRID"
    app_env: str = "development"
    simulator_enabled: bool = True

    database_url: str = "sqlite:///./healthgrid.db"

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_topic_patients: str = "patient-arrivals"
    kafka_topic_hospitals: str = "hospital-metrics"
    kafka_topic_alerts: str = "emergency-alerts"

    hdfs_namenode_url: str = "http://localhost:9870"
    hdfs_user: str = "root"
    hdfs_base_path: str = "/healthgrid"
    hdfs_staging_dir: str = "./hdfs_staging"

    congestion_alert_threshold: float = 85.0
    critical_spo2_threshold: float = 90.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
