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


def test_cached_insights_read_does_not_calculate_fingerprint_or_enqueue(monkeypatch):
    class ReadOnlySession:
        def scalar(self, statement):
            return None

    def unexpected_fingerprint(*args, **kwargs):
        raise AssertionError("read path must not calculate a fingerprint")

    monkeypatch.setattr(service, "insights_data_fingerprint", unexpected_fingerprint)

    result = service.get_cached_insights(
        ReadOnlySession(), "00000000-0000-0000-0000-000000000001", 30
    )

    assert result["status"] == "unavailable"
    assert result["result"] is None
    assert result["refresh_queued"] is False


def test_cached_insights_always_reads_canonical_30_day_snapshot():
    class Snapshot:
        status = "available"
        result = {"executive_summary": "Stable snapshot"}
        generated_at = None

    class ReadOnlySession:
        def __init__(self):
            self.statement = None

        def scalar(self, statement):
            self.statement = statement
            return Snapshot()

    db = ReadOnlySession()
    result = service.get_cached_insights(db, "user-id", 7)

    assert result["status"] == "available"
    assert result["result"]["executive_summary"] == "Stable snapshot"
    assert result["analysis_period_days"] == 30
    assert result["refresh_queued"] is False
    assert db.statement.compile().params["period_days_1"] == 30
