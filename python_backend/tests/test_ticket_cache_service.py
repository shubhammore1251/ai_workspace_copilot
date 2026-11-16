from uuid import uuid4

from app.services import ticket_cache_service as cache


def test_ticket_list_cache_key_includes_all_query_dimensions():
    user_id = uuid4()
    base = {
        "limit": 20,
        "offset": 0,
        "status": None,
        "priority": None,
        "category": None,
        "source": None,
        "search": None,
        "sort": "created_at_desc_id_desc",
    }
    key = cache.ticket_list_cache_key(user_id, base)
    assert key == cache.ticket_list_cache_key(user_id, dict(base))
    assert key != cache.ticket_list_cache_key(user_id, {**base, "offset": 20})
    assert key != cache.ticket_list_cache_key(user_id, {**base, "status": "open"})
    assert key != cache.ticket_list_cache_key(uuid4(), base)


def test_ticket_cache_ttls(monkeypatch):
    calls = []
    monkeypatch.setattr(cache, "set_json", lambda key, value, ttl_seconds: calls.append((key, value, ttl_seconds)))
    cache.set_ticket_list_cache("list-key", {"items": [], "total": 0})
    cache.set_ticket_summary_cache("summary-key", {"total": 0})
    assert calls == [
        ("list-key", {"items": [], "total": 0}, 30),
        ("summary-key", {"total": 0}, 30),
    ]


def test_ticket_cache_invalidation_targets_only_user(monkeypatch):
    calls = []
    monkeypatch.setattr(cache, "delete_pattern", calls.append)
    user_id = uuid4()
    cache.invalidate_ticket_caches(user_id)
    assert calls == [
        f"awc:tickets:list:{user_id}:*",
        f"awc:tickets:summary:{user_id}:*",
    ]


def test_ticket_cache_read_returns_cache_value(monkeypatch):
    monkeypatch.setattr(cache, "get_json", lambda key: {"items": [], "total": 4})
    assert cache.get_ticket_list_cache("key") == {"items": [], "total": 4}


def test_orm_ticket_commit_invalidates_user_cache(monkeypatch):
    from types import SimpleNamespace
    from app.models.support_ticket import SupportTicket

    invalidated = []
    monkeypatch.setattr(cache, "invalidate_ticket_caches", invalidated.append)
    user_id = uuid4()
    ticket = SupportTicket(
        user_id=user_id,
        subject="A valid test subject",
        body="A sufficiently long ticket body.",
        source="portal",
        status="open",
        priority="normal",
    )
    session = SimpleNamespace(
        info={},
        new={ticket},
        dirty=set(),
        deleted=set(),
    )
    cache._collect_ticket_cache_users(session, None, None)
    assert session.info["_ticket_cache_user_ids"] == {str(user_id)}
    cache._invalidate_committed_ticket_users(session)
    assert invalidated == [str(user_id)]
    assert "_ticket_cache_user_ids" not in session.info
