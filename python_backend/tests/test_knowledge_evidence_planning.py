from app.agents.knowledge import agent


def test_workspace_wide_summary_bypasses_planner_when_context_exists(monkeypatch):
    def unexpected_planner(*args, **kwargs):
        raise AssertionError("LLM planner should not run for explicit workspace summaries")

    monkeypatch.setattr(agent, "create_chat_model", unexpected_planner)

    plan = agent._choose_evidence_plan(
        "Search my uploaded documents and summarize the key points, citing the relevant sources.",
        "[policy.pdf, 1]\nRelevant policy content",
        False,
    )

    assert plan.action == "none"
    assert plan.reason.startswith("Deterministic: workspace-wide summary")


def test_current_information_still_selects_web_search(monkeypatch):
    def unexpected_planner(*args, **kwargs):
        raise AssertionError("Current-information requests should be deterministic")

    monkeypatch.setattr(agent, "create_chat_model", unexpected_planner)

    plan = agent._choose_evidence_plan(
        "Summarize the latest news about AI",
        "[notes.pdf, 1]\nSome workspace notes",
        False,
    )

    assert plan.action == "web_search"


def test_focused_document_question_keeps_relevance_path(monkeypatch):
    def unexpected_planner(*args, **kwargs):
        raise AssertionError("Relevant focused document questions should not invoke planner")

    monkeypatch.setattr(agent, "create_chat_model", unexpected_planner)

    plan = agent._choose_evidence_plan(
        "What evidence is required for a contamination report?",
        "[policy.pdf, 1]\nContamination reports require photo evidence.",
        False,
    )

    assert plan.action == "none"
    assert plan.reason.startswith("Deterministic: retrieved workspace context")
