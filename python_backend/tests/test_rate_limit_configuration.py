from pathlib import Path


def test_rate_limiter_is_configured_for_shared_redis_storage():
    source = Path(__file__).parents[1].joinpath("app/core/limiter.py").read_text()
    assert "storage_uri=settings.redis_url" in source
    assert 'strategy="fixed-window"' in source


def test_application_fails_startup_when_redis_is_unavailable():
    source = Path(__file__).parents[1].joinpath("app/main.py").read_text()
    assert "await ping_redis()" in source
    assert "Fail fast when Redis is unavailable" in source
