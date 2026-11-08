from app.services import support_insights_service as service


def test_percentage_change_handles_zero_previous_period():
    assert service._percentage_change(4, 0) == 100.0
    assert service._percentage_change(0, 0) == 0.0
    assert service._percentage_change(12, 10) == 20.0


def test_period_status_count_is_deterministic():
    counts = {"resolved": 8, "open": 3, "triaged": 2, "escalated": 1}
    assert service.count_status_for_period(counts, {"open", "triaged"}) == 5


def test_ai_insights_returns_unavailable_without_openai_key(monkeypatch):
    monkeypatch.setattr(service.settings, "openai_api_key", "")
    monkeypatch.setattr(
        service,
        "build_insights_overview",
        lambda db, user_id, period_days: {"period_days": period_days},
    )

    result = service.generate_ai_insights(object(), "user-id", 30)

    assert result["status"] == "unavailable"
    assert result["reason"] == "openai_api_key_missing"
    assert result["recurring_issues"] == []
    assert result["recommendations"] == []
