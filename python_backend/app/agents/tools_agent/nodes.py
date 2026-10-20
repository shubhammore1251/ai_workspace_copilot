from app.agents.state import AgentState
from app.agents.tools_agent.agent import run_tools_actions_agent


def prepare_action(state: AgentState) -> dict:
    result = run_tools_actions_agent(
        db=state["db"],
        user_id=state["user_id"],
        query=state["query"],
        task_id=state.get("task_id"),
    )
    return {"agent_result": result}