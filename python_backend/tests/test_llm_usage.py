import sys
from types import ModuleType, SimpleNamespace
from uuid import uuid4

from decimal import Decimal
from app.llm.pricing import PricingRate, calculate_cost_usd
from app.llm.usage import UsageContext, extract_token_usage, _uuid_or_none


def test_extract_token_usage_from_langchain_usage_metadata():
    response = SimpleNamespace(
        usage_metadata={
            "input_tokens": 120,
            "output_tokens": 35,
            "total_tokens": 155,
        }
    )
    assert extract_token_usage(response) == (120, 35, 155, None)


def test_extract_token_usage_from_openai_response_metadata():
    response = SimpleNamespace(
        response_metadata={
            "token_usage": {
                "prompt_tokens": 90,
                "completion_tokens": 10,
                "total_tokens": 100,
            }
        }
    )
    assert extract_token_usage(response) == (90, 10, 100, None)


def test_extract_token_usage_returns_unknown_when_missing():
    assert extract_token_usage(object()) == (None, None, None, None)


def test_cost_calculation_uses_database_rate_snapshot():
    pricing = PricingRate(
        id=uuid4(),
        input_price=Decimal("2"),
        output_price=Decimal("8"),
        cached_input_price=Decimal("0.5"),
        pricing_unit="per_1m_tokens",
    )
    assert calculate_cost_usd(
        pricing=pricing,
        input_tokens=1_000_000,
        output_tokens=500_000,
    ) == Decimal("6")


def test_cost_calculation_accounts_for_cached_input_tokens():
    pricing = PricingRate(
        id=uuid4(),
        input_price=Decimal("2"),
        output_price=Decimal("8"),
        cached_input_price=Decimal("0.5"),
        pricing_unit="per_1m_tokens",
    )
    assert calculate_cost_usd(
        pricing=pricing,
        input_tokens=1_000_000,
        output_tokens=0,
        cached_input_tokens=400_000,
    ) == Decimal("1.4")


def test_cost_is_unknown_for_non_token_billing_unit():
    pricing = PricingRate(
        id=uuid4(),
        input_price=None,
        output_price=None,
        cached_input_price=None,
        pricing_unit="per_minute",
    )
    assert (
        calculate_cost_usd(
            pricing=pricing,
            input_tokens=100,
            output_tokens=50,
        )
        is None
    )


def test_usage_context_normalizes_identifiers():
    user_id = uuid4()
    context = UsageContext(
        workflow="ticket_chat",
        agent_name="ticket_chat",
        operation="response_generation",
        user_id=str(user_id),
    )
    assert _uuid_or_none(context.user_id) == user_id
    assert _uuid_or_none("not-a-uuid") is None


def test_each_retry_attempt_is_persisted_independently(monkeypatch):
    from app.llm.usage import record_usage

    rows = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def add(self, row):
            rows.append(row)

        def scalar(self, statement):
            return None

        def commit(self):
            return None

    fake_session_module = ModuleType("app.db.session")
    fake_session_module.SessionLocal = FakeSession
    monkeypatch.setitem(sys.modules, "app.db.session", fake_session_module)
    context = UsageContext(
        workflow="ticket_chat",
        agent_name="ticket_chat",
        operation="response_generation",
    )

    record_usage(
        context=context,
        provider="openai",
        model="test-model",
        status="failed",
        error_type="RateLimitError",
    )
    record_usage(
        context=context,
        provider="openai",
        model="test-model",
        input_tokens=50,
        output_tokens=20,
        status="succeeded",
    )

    assert len(rows) == 2
    assert [row.status for row in rows] == ["failed", "succeeded"]
    assert rows[1].total_tokens == 70


def test_extract_cached_tokens_from_langchain_usage_metadata():
    response = SimpleNamespace(
        usage_metadata={
            "input_tokens": 1000,
            "output_tokens": 100,
            "total_tokens": 1100,
            "input_token_details": {"cache_read": 700},
        }
    )
    assert extract_token_usage(response) == (1000, 100, 1100, 700)


def test_extract_cached_tokens_from_openai_response_metadata():
    response = SimpleNamespace(
        response_metadata={
            "token_usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 100,
                "total_tokens": 1100,
                "prompt_tokens_details": {"cached_tokens": 650},
            }
        }
    )
    assert extract_token_usage(response) == (1000, 100, 1100, 650)


def test_cached_tokens_are_clamped_to_input_tokens():
    response = SimpleNamespace(
        usage_metadata={
            "input_tokens": 10,
            "output_tokens": 2,
            "input_token_details": {"cache_read": 99},
        }
    )
    assert extract_token_usage(response) == (10, 2, 12, 10)


def test_unknown_model_is_persisted_without_cost_or_pricing(monkeypatch):
    from app.llm.pricing import clear_pricing_cache
    from app.llm.usage import record_usage

    rows = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def scalar(self, statement):
            return None

        def add(self, row):
            rows.append(row)

        def commit(self):
            pass

    fake_session_module = ModuleType("app.db.session")
    fake_session_module.SessionLocal = FakeSession
    monkeypatch.setitem(sys.modules, "app.db.session", fake_session_module)
    clear_pricing_cache()

    record_usage(
        context=UsageContext(
            workflow="test_unknown_model",
            agent_name="test_agent",
            operation="test_call",
        ),
        provider="openai",
        model="unknown-model-for-pricing-test",
        input_tokens=100,
        output_tokens=20,
    )

    assert len(rows) == 1
    assert rows[0].pricing_id is None
    assert rows[0].estimated_cost_usd is None


def test_usage_summary_returns_totals_and_agent_workflow_groups():
    from app.llm.queries import get_usage_summary

    class FakeResult:
        def __init__(self, row):
            self.row = row

        def one(self):
            return self.row

        def all(self):
            return self.row

    class FakeDB:
        def __init__(self):
            self.calls = 0

        def execute(self, statement):
            self.calls += 1
            if self.calls == 1:
                return FakeResult((3, 300, 90, 390, Decimal("0.0125"), 250.0, 1, 2, 1))
            return FakeResult(
                [
                    (
                        "ticket_intelligence",
                        "ticket_chat",
                        "gpt-5-nano",
                        2,
                        200,
                        60,
                        260,
                        Decimal("0.0100"),
                    ),
                    (
                        "tools_agent",
                        "support_resolution",
                        "gpt-4o-mini",
                        1,
                        100,
                        30,
                        130,
                        Decimal("0.0025"),
                    ),
                ]
            )

    summary = get_usage_summary(FakeDB())

    assert summary["invocations"] == 3
    assert summary["input_tokens"] == 300
    assert summary["output_tokens"] == 90
    assert summary["total_tokens"] == 390
    assert summary["estimated_cost_usd"] == 0.0125
    assert summary["unpriced_invocations"] == 1
    assert summary["succeeded_invocations"] == 2
    assert summary["failed_invocations"] == 1
    assert summary["by_agent_workflow_model"] == [
        {
            "agent_name": "ticket_intelligence",
            "workflow": "ticket_chat",
            "model": "gpt-5-nano",
            "invocations": 2,
            "input_tokens": 200,
            "output_tokens": 60,
            "total_tokens": 260,
            "estimated_cost_usd": 0.01,
        },
        {
            "agent_name": "tools_agent",
            "workflow": "support_resolution",
            "model": "gpt-4o-mini",
            "invocations": 1,
            "input_tokens": 100,
            "output_tokens": 30,
            "total_tokens": 130,
            "estimated_cost_usd": 0.0025,
        },
    ]


def test_ticket_usage_feature_classification_separates_chat_analysis_and_email():
    from app.llm.usage_classification import classify_usage_feature

    assert (
        classify_usage_feature(
            workflow="ticket_chat",
            agent_name="tools_agent",
            operation="tool_selection",
            modality="text",
        )
        == "Ticket Chat"
    )
    assert (
        classify_usage_feature(
            workflow="support_resolution",
            agent_name="support_resolution",
            operation="customer_response_generation",
            modality="text",
        )
        == "Support Resolution"
    )
    assert (
        classify_usage_feature(
            workflow="ticket_intelligence",
            agent_name="ticket_intelligence",
            operation="create_embeddings",
            modality="embedding",
        )
        == "Embeddings"
    )
    assert (
        classify_usage_feature(
            workflow="ticket_chat",
            agent_name="gmail_email_summary",
            operation="email_fetch_summary",
            modality="text",
        )
        == "Email Summarization"
    )
    assert (
        classify_usage_feature(
            workflow="ticket_automation",
            agent_name="automation_agent",
            operation="generate_action",
            modality="text",
        )
        == "Automation"
    )
    assert (
        classify_usage_feature(
            workflow="unknown",
            agent_name="unknown",
            operation="unknown",
            modality="text",
        )
        == "Other"
    )


def test_usage_operation_labels_preserve_granular_operations():
    from app.llm.usage_classification import classify_usage_operation

    assert (
        classify_usage_operation(operation="tool_selection", modality="text")
        == "Tool Selection"
    )
    assert (
        classify_usage_operation(operation="response_generation", modality="text")
        == "AI Response Generation"
    )
    assert (
        classify_usage_operation(
            operation="ticket_context_embeddings", modality="embedding"
        )
        == "Ticket Context Embedding Generation"
    )
    assert (
        classify_usage_operation(operation="custom_internal_operation", modality="text")
        == "Custom Internal Operation"
    )
