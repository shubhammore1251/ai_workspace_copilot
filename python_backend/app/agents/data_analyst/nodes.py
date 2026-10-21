from app.agents.data_analyst.agent import run_data_analyst_agent


def analyze_tabular_file(state: dict) -> dict:
    result = run_data_analyst_agent(
        db=state["db"],
        user_id=state["user_id"],
        conversation_id=state["conversation_id"],
        query=state["query"],
    )

    return {"agent_result": result}
