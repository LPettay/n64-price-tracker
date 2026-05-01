from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(default="postgresql+psycopg://n64:changeme@db:5432/n64_prices")

    ollama_base_url: str = Field(default="http://ollama:11434")
    ollama_model: str = Field(default="qwen2.5:7b")

    ebay_app_id: str = ""
    ebay_cert_id: str = ""
    ebay_dev_id: str = ""
    ebay_env: str = "PRODUCTION"
    ebay_lookback_days: int = 30

    pricecharting_mode: str = "api"
    pricecharting_api_key: str = ""

    drift_threshold: float = 0.15
    daily_run_hour: int = 4

    log_level: str = "INFO"


settings = Settings()
