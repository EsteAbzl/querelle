from app.config import Settings


def test_password_with_special_characters_survives():
    settings = Settings(_env_file=None, auth_db_password="p@ss/w:rd", auth_db_host="postgres", auth_db_port=5432)

    assert settings.database_url.password == "p@ss/w:rd"
    assert settings.database_url.host == "postgres"
    assert settings.database_url.port == 5432
    assert settings.database_url.database == "auth_db"


def test_password_is_hidden_when_displayed():
    settings = Settings(_env_file=None, auth_db_password="hunter2")

    assert "hunter2" not in repr(settings)
    assert "hunter2" not in str(settings.database_url)
