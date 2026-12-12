from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str
    database_url: str
    redis_url: str
    groq_api_key: str
    api_id: int
    api_hash: str

    telegram_session: str = "radar_session"
    source_channel: str = "FreelancehuntProjects"
    max_order_age_hours: int = 30
    searches_before_cooldown: int = 5
    cooldown_minutes: int = 40

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()