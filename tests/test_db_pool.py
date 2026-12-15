from app.core.config import settings
from app.db import models


def test_engine_uses_configured_database_pool(monkeypatch):
    captured = {}
    engine = object()

    def fake_create_async_engine(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return engine

    monkeypatch.setattr(models, "_engine", None)
    monkeypatch.setattr(models, "create_async_engine", fake_create_async_engine)

    result = models.get_engine("postgresql+asyncpg://localhost/test")

    assert result is engine
    assert captured["pool_size"] == settings.DB_POOL_SIZE
    assert captured["max_overflow"] == settings.DB_MAX_OVERFLOW
    assert captured["pool_timeout"] == settings.DB_POOL_TIMEOUT
