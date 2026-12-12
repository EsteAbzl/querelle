from app.config import Settings


def test_defaults_for_running_outside_docker(monkeypatch):
    for name in ("REDIS_URL", "CHAT_INTERNAL_URL", "AUTH_JWKS_URL"):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.redis_url == "redis://localhost:6380/0"
    assert settings.chat_internal_url == "http://localhost:8002"
    assert settings.auth_timeout == 5.0
    assert settings.membership_timeout == 2.0


def test_environment_overrides_defaults(monkeypatch):
    # C'est ainsi que le docker compose donnera les adresses internes.
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setenv("CHAT_INTERNAL_URL", "http://chat:8002")

    settings = Settings(_env_file=None)

    assert settings.redis_url == "redis://redis:6379/0"
    assert settings.chat_internal_url == "http://chat:8002"
