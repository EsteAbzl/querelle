from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Lue dans les variables d'environnement, sinon dans le .env à la racine."""

    model_config = SettingsConfigDict(env_file="../../.env", extra="ignore")

    # Valeurs pour lancer realtime hors de Docker ; le compose les remplacera.
    redis_url: str = "redis://localhost:6380/0"
    # Route interne d'appartenance (ADR-0010), jamais exposée par Traefik.
    chat_internal_url: str = "http://localhost:8002"
    auth_jwks_url: str = "http://localhost:8001/api/auth/.well-known/jwks.json"

    # Délai pour envoyer le premier message auth, sinon fermeture 4001.
    auth_timeout: float = 5.0
    # Délai de réponse de chat pour vérifier l'appartenance (ADR-0010).
    membership_timeout: float = 2.0


settings = Settings()
