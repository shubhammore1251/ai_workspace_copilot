def test_triage_agent_classifies_urgent_security_ticket():
    from app.agents.triage.agent import run_triage_agent

    result = run_triage_agent(
        subject="Urgent: account takeover",
        body="We suspect an account takeover and need help immediately.",
    )

    triage = result["triage"]
    assert triage["priority"] == "urgent"
    assert triage["routing_recommendation"] == "security"
    assert triage["recommended_action"] == "escalate"
    assert triage["requires_human_review"] is True
    assert result["execution_trace"]["node"] == "triage_agent"


def test_triage_agent_preserves_existing_reviewed_fields():
    from app.agents.triage.agent import run_triage_agent

    result = run_triage_agent(
        subject="How do I configure the API?",
        body="Please explain how to configure the API integration.",
        existing={"category": "integration", "priority": "high"},
    )

    assert result["triage"]["category"] == "integration"
    assert result["triage"]["priority"] == "high"


def test_triage_agent_recognizes_reporting_ticket():
    from app.agents.triage.agent import run_triage_agent

    result = run_triage_agent(
        subject="Unable to export my monthly report",
        body="The export fails when I click Export PDF. We need to send the report to a client by the end of the day.",
    )

    assert result["triage"]["category"] == "reporting"
    assert result["triage"]["priority"] == "high"
