"""Safe, bounded data-analysis tool adapter; calculations stay in pandas."""
from langchain_core.tools import StructuredTool
from app.agents.data_analyst.agent import run_data_analyst_agent


def analyze_user_data(db, user_id, query: str) -> dict:
    return run_data_analyst_agent(db=db, user_id=user_id, query=query)


def build_data_tools(db, user_id):
    def _analyze(query: str) -> dict:
        return analyze_user_data(db, user_id, query)
    return [StructuredTool.from_function(
        func=_analyze,
        name="analyze_uploaded_data",
        description="Analyze the user's uploaded CSV/Excel file or supported clearly delimited document/image table using bounded pandas operations; do not execute generated code.",
    )]