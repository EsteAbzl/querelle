from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Lue dans les variables d'environnement, sinon dans le .env à la racine du dépôt."""

    model_config = SettingsConfigDict(env_file="../../.env", extra="ignore")

    auth_db_password: SecretStr
    # Valeurs pour lancer auth hors de Docker ; le compose les remplacera.
    auth_db_host: str = "localhost"
    auth_db_port: int = 5433
    jwt_private_key_file: Path = Path("../../secrets/jwt-private.pem")
    # Connexion sans Google, pour les tests et la démo. Jamais en production.
    auth_demo_login: bool = False
    # Client OAuth créé sur Google Cloud. Vide : auth démarre, seule la connexion Google répond 503.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    # Adresse publique d'auth, pour l'URL de retour de Google. https://localhost derrière Traefik.
    public_base_url: str = "http://localhost:8001"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username="auth",
            password=self.auth_db_password.get_secret_value(),
            host=self.auth_db_host,
            port=self.auth_db_port,
            database="auth_db",
        )


settings = Settings()
