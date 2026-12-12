from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Lue dans les variables d'environnement, sinon dans le .env à la racine."""

    model_config = SettingsConfigDict(env_file="../../.env", extra="ignore")

    chat_db_password: SecretStr
    # Valeurs pour lancer chat hors de Docker ; le compose les remplacera.
    chat_db_host: str = "localhost"
    chat_db_port: int = 5433
    redis_url: str = "redis://localhost:6380/0"
    auth_jwks_url: str = "http://localhost:8001/api/auth/.well-known/jwks.json"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username="chat",
            password=self.chat_db_password.get_secret_value(),
            host=self.chat_db_host,
            port=self.chat_db_port,
            database="chat_db",
        )


settings = Settings()
