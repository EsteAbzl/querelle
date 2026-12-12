from app.config import Settings


def test_defaults_point_to_local_services():
    settings = Settings(_env_file=None, chat_db_password="x")

    assert settings.database_url.host == "localhost"
    assert settings.database_url.port == 5433
    assert settings.database_url.database == "chat_db"
    assert settings.database_url.username == "chat"
    assert settings.redis_url == "redis://localhost:6380/0"


def test_password_with_special_characters_survives():
    settings = Settings(
        _env_file=None,
        chat_db_password="p@ss/w:rd",
        chat_db_host="postgres",
        chat_db_port=5432,
    )

    assert settings.database_url.password == "p@ss/w:rd"
    assert settings.database_url.host == "postgres"
    assert settings.database_url.port == 5432


def test_password_is_hidden_when_displayed():
    settings = Settings(_env_file=None, chat_db_password="hunter2")

    assert "hunter2" not in repr(settings)
    assert "hunter2" not in str(settings.database_url)
