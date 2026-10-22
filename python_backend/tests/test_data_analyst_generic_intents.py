from __future__ import annotations

import pandas as pd

from app.agents.data_analyst.agent import AnalysisPlan, _stabilize_plan_from_query, _execute_analysis


def test_every_month_intent_uses_date_grouping():
    frame = pd.DataFrame({"Occurred At": ["2026-01-01", "2026-02-02", "2026-02-11"], "Amount": [10, 20, 5]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(), "Calculate revenue for every month")
    assert plan.operation == "aggregate"
    assert plan.group_column == "Occurred At"
    assert plan.time_granularity == "month"
    result = _execute_analysis(frame, plan)
    assert len(result["groups"]) == 2
    assert {row["Occurred At"]: row["sum_Amount"] for row in result["groups"]} == {"2026-01": 10, "2026-02": 25}


def test_top_transactions_by_metric_ranks_rows_not_groups():
    frame = pd.DataFrame({"Department": ["A", "B", "A"], "Salary": [20, 90, 50]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(), "Return the top 2 transactions by Salary")
    assert plan.operation == "head"
    assert plan.sort_by == "Salary"
    result = _execute_analysis(frame, plan)
    assert [row["Salary"] for row in result["rows"]] == [90, 50]


def test_group_comparison_keeps_all_explicit_numeric_metrics_and_groups():
    frame = pd.DataFrame({"Item": ["A", "B", "A"], "Amount": [10, 20, 5], "Quantity Sold": [2, 3, 1]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(), "Compare every Item by Amount and Quantity Sold")
    assert plan.group_column == "Item"
    assert {metric.column for metric in plan.metrics} == {"Amount", "Quantity Sold"}
    result = _execute_analysis(frame, plan)
    assert len(result["groups"]) == 2
    assert {row["Item"] for row in result["groups"]} == {"A", "B"}


def test_format_only_clarification_does_not_trigger_hallucinated_month_grouping():
    from app.agents.data_analyst.agent import _repair_time_grouping_plan

    frame = pd.DataFrame({
        "Date": ["2026-01-05", "2026-02-03"],
        "Region": ["West", "East"],
        "Revenue": [1200, 800],
    })
    plan = AnalysisPlan(
        operation="aggregate",
        group_column="Region",
        time_granularity="month",
        metrics=[{"column": "Revenue", "function": "sum"}],
    )

    repaired = _repair_time_grouping_plan(frame, plan, "Original request: Generate a report. User's clarification answer: PDF")

    assert repaired.time_granularity is None
    assert repaired.group_column is None
    assert repaired.operation == "aggregate"


def test_monthly_request_repairs_non_date_group_column():
    from app.agents.data_analyst.agent import _repair_time_grouping_plan

    frame = pd.DataFrame({
        "Date": ["2026-01-05", "2026-02-03"],
        "Region": ["West", "East"],
        "Revenue": [1200, 800],
    })
    plan = AnalysisPlan(
        operation="aggregate",
        group_column="Region",
        time_granularity="month",
        metrics=[{"column": "Revenue", "function": "sum"}],
    )

    repaired = _repair_time_grouping_plan(frame, plan, "Calculate monthly revenue")

    assert repaired.group_column == "Date"
    assert repaired.time_granularity == "month"
    assert repaired.needs_clarification is False


def test_monthly_request_without_usable_date_column_asks_clarification():
    from app.agents.data_analyst.agent import _repair_time_grouping_plan

    frame = pd.DataFrame({"Region": ["West", "East"], "Revenue": [1200, 800]})
    plan = AnalysisPlan(
        operation="aggregate",
        group_column="Region",
        time_granularity="month",
        metrics=[{"column": "Revenue", "function": "sum"}],
    )

    repaired = _repair_time_grouping_plan(frame, plan, "Calculate monthly revenue")

    assert repaired.needs_clarification is True
    assert "date" in repaired.clarification_question.casefold()
