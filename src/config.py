from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)
    rabbitmq_url: str | None = None
    cors_origins: str = "http://localhost:5173,https://portafolio-blond-five-68.vercel.app"
    sql_echo: bool = False

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",")]


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        # El error original incluye los valores recibidos y acabaría en los logs.
        problems = "; ".join(f"{e['loc'][0].upper()}: {e['msg']}" for e in error.errors())
        raise RuntimeError(f"Configuración no válida. {problems}. Consulta .env.example.") from None


settings = load_settings()
