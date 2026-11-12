from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.llm_usage import LLMUsage


def get_usage_summary(
    db: Session,
    *,
    user_id: UUID | None = None,
    workflow: str | None = None,
    agent_name: str | None = None,
) -> dict[str, Any]:
    """Return aggregate token/cost totals and grouped usage without loading raw rows."""
    filters = []
    if user_id is not None:
        filters.append(LLMUsage.user_id == user_id)
    if workflow:
        filters.append(LLMUsage.workflow == workflow)
    if agent_name:
        filters.append(LLMUsage.agent_name == agent_name)

    totals = db.execute(
        select(
            func.count(LLMUsage.id),
            func.coalesce(func.sum(LLMUsage.input_tokens), 0),
            func.coalesce(func.sum(LLMUsage.output_tokens), 0),
            func.coalesce(func.sum(LLMUsage.total_tokens), 0),
            func.sum(LLMUsage.estimated_cost_usd),
            func.avg(LLMUsage.latency_ms),
            func.count(LLMUsage.id).filter(LLMUsage.estimated_cost_usd.is_(None)),
            func.sum(case((LLMUsage.status == "succeeded", 1), else_=0)),
            func.sum(case((LLMUsage.status == "failed", 1), else_=0)),
        ).where(*filters)
    ).one()

    grouped_rows = db.execute(
        select(
            LLMUsage.agent_name,
            LLMUsage.workflow,
            LLMUsage.model,
            func.count(LLMUsage.id),
            func.coalesce(func.sum(LLMUsage.input_tokens), 0),
            func.coalesce(func.sum(LLMUsage.output_tokens), 0),
            func.coalesce(func.sum(LLMUsage.total_tokens), 0),
            func.sum(LLMUsage.estimated_cost_usd),
        )
        .where(*filters)
        .group_by(LLMUsage.agent_name, LLMUsage.workflow, LLMUsage.model)
        .order_by(LLMUsage.agent_name, LLMUsage.workflow, LLMUsage.model)
    ).all()

    return {
        "invocations": totals[0],
        "input_tokens": totals[1],
        "output_tokens": totals[2],
        "total_tokens": totals[3],
        "estimated_cost_usd": float(totals[4]) if totals[4] is not None else None,
        "average_latency_ms": float(totals[5]) if totals[5] is not None else None,
        "unpriced_invocations": totals[6],
        "succeeded_invocations": totals[7] or 0,
        "failed_invocations": totals[8] or 0,
        "by_agent_workflow_model": [
            {
                "agent_name": row[0],
                "workflow": row[1],
                "model": row[2],
                "invocations": row[3],
                "input_tokens": row[4],
                "output_tokens": row[5],
                "total_tokens": row[6],
                "estimated_cost_usd": float(row[7]) if row[7] is not None else None,
            }
            for row in grouped_rows
        ],
    }
