from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    demo_mode: bool = True
    openai_api_key: SecretStr = SecretStr("")
    redis_url: str = "redis://localhost:6379/0"
    semantic_cache_threshold: float = Field(default=0.95, ge=0, le=1)
    cache_ttl_seconds: int = Field(default=86400, ge=1)
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    input_price_per_million: float = Field(default=0.15, ge=0)
    output_price_per_million: float = Field(default=0.60, ge=0)
    embedding_price_per_million: float = Field(default=0.02, ge=0)
    otel_exporter_otlp_endpoint: str = ""
    jaeger_ui_url: str = "http://localhost:16686"

    @model_validator(mode="after")
    def require_live_key(self):
        if not self.demo_mode and not self.openai_api_key.get_secret_value():
            raise ValueError("OPENAI_API_KEY is required when DEMO_MODE=false")
        return self
