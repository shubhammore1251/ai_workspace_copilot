import pandas as pd

from app.agents.data_analyst.agent import AnalysisPlan, _stabilize_plan_from_query


def test_monthly_revenue_request_gets_monthly_grouping():
    frame = pd.DataFrame({"Date": ["2026-01-01", "2026-02-01"], "Revenue": [10, 20]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(operation="summary"), "Show monthly revenue")
    assert plan.operation == "aggregate"
    assert plan.group_column == "Date"
    assert plan.time_granularity == "month"
    assert plan.metrics[0].column == "Revenue"
    assert plan.metrics[0].function == "sum"


def test_product_comparison_keeps_all_groups_when_requested():
    frame = pd.DataFrame({"Product": ["A", "B"], "Revenue": [10, 20]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(operation="summary"), "Compare all products by revenue")
    assert plan.operation == "aggregate"
    assert plan.group_column == "Product"
    assert plan.top_n == 100


def test_top_three_transactions_uses_revenue_sort():
    frame = pd.DataFrame({"Transaction": ["A", "B", "C", "D"], "Revenue": [1, 4, 2, 3]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(operation="summary"), "Show top 3 transactions")
    assert plan.operation == "head"
    assert plan.sort_by == "Revenue"
    assert plan.row_limit == 3


def test_count_by_region_uses_record_counts_and_percentages():
    frame = pd.DataFrame({"Region": ["East", "East", "West"]})
    plan = _stabilize_plan_from_query(frame, AnalysisPlan(operation="summary"), "Count records by region and show percentage contribution")
    assert plan.operation == "group_by"
    assert plan.include_percentage is True
