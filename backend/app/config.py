from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite+aiosqlite:///./murtelecom.db"
    secret_key: str = "dev-secret-change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: list[str] = ["http://127.0.0.1:5500", "http://localhost:5500"]

    # нейросеть (OpenAI-совместимый API); пустой адрес - всегда отвечает бот по ключевым словам
    llm_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "murzya"
    llm_timeout: float = 20


settings = Settings()
