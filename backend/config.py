from functools import lru_cache

from pydantic import AnyHttpUrl, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = Field(default="development", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    dashboard_url: AnyHttpUrl | None = Field(default=None, alias="DASHBOARD_URL")
    jwt_secret: str | None = Field(default=None, alias="JWT_SECRET")

    whatsapp_access_token: str | None = Field(default=None, alias="WHATSAPP_ACCESS_TOKEN")
    whatsapp_app_secret: str | None = Field(default=None, alias="WHATSAPP_APP_SECRET")
    whatsapp_verify_token: str | None = Field(default=None, alias="WHATSAPP_VERIFY_TOKEN")
    wa_phone_number_id: str | None = Field(default=None, alias="WA_PHONE_NUMBER_ID")

    instagram_access_token: str | None = Field(default=None, alias="INSTAGRAM_ACCESS_TOKEN")
    instagram_app_secret: str | None = Field(default=None, alias="INSTAGRAM_APP_SECRET")
    instagram_verify_token: str | None = Field(default=None, alias="INSTAGRAM_VERIFY_TOKEN")
    instagram_enabled: bool = Field(default=False, alias="INSTAGRAM_ENABLED")

    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    admin_secret: str | None = Field(default=None, alias="ADMIN_SECRET")

    @field_validator("database_url")
    @classmethod
    def normalize_asyncpg_dsn(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.replace("postgresql+asyncpg://", "postgresql://", 1)

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @model_validator(mode="after")
    def validate_production_config(self) -> "Settings":
        if not self.is_production:
            return self

        required = {
            "DATABASE_URL": self.database_url,
            "JWT_SECRET": self.jwt_secret,
            "WHATSAPP_APP_SECRET": self.whatsapp_app_secret,
            "WHATSAPP_VERIFY_TOKEN": self.whatsapp_verify_token,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError(f"Missing production settings: {', '.join(missing)}")

        if self.instagram_enabled and (not self.instagram_app_secret or not self.instagram_verify_token):
            raise ValueError("Instagram is enabled but Instagram webhook settings are missing")

        if self.dashboard_url and self.dashboard_url.scheme != "https":
            raise ValueError("DASHBOARD_URL must use HTTPS in production")

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
