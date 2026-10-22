import pandas as pd
import pytest

from app.agents.data_analyst.agent import (
    AnalysisPlan,
    FilterSpec,
    MetricSpec,
    _execute_analysis,
)


def test_aggregate_supports_multiple_metrics_and_averages():
    frame = pd.DataFrame({"Revenue": [10, 20, 30], "Profit": [2, 5, 9]})
    plan = AnalysisPlan(
        operation="aggregate",
        metrics=[
            MetricSpec(column="Revenue", function="sum"),
            MetricSpec(column="Revenue", function="mean"),
            MetricSpec(column="Profit", function="sum"),
        ],
        chart_type="none",
    )

    result = _execute_analysis(frame, plan)

    assert result["totals"] == {
        "sum_Revenue": 60,
        "mean_Revenue": 20,
        "sum_Profit": 16,
    }
    assert result["rows_analyzed"] == 3


def test_grouped_analysis_returns_top_n_and_percentages():
    frame = pd.DataFrame({
        "Region": ["East", "East", "West", "North", "North", "North"],
        "Revenue": [10, 20, 40, 15, 15, 30],
        "Profit": [1, 2, 8, 2, 3, 5],
    })
    plan = AnalysisPlan(
        operation="aggregate",
        group_column="Region",
        metrics=[
            MetricSpec(column="Revenue", function="sum"),
            MetricSpec(column="Profit", function="sum"),
        ],
        sort_by="Revenue",
        top_n=2,
        include_percentage=True,
        chart_type="none",
    )

    result = _execute_analysis(frame, plan)

    assert [row["Region"] for row in result["groups"]] == ["North", "West"]
    assert result["groups"][0]["sum_Revenue"] == 60
    assert result["groups"][1]["sum_Revenue"] == 40
    assert result["groups"][0]["percentage_of_total"] == pytest.approx(46.1538)
    assert result["groups"][1]["percentage_of_total"] == pytest.approx(30.7692)
    assert result["top_group"]["Region"] == "North"


def test_filters_are_applied_before_aggregation():
    frame = pd.DataFrame({"Region": ["East", "West", "East"], "Revenue": [10, 50, 30]})
    plan = AnalysisPlan(
        operation="aggregate",
        metrics=[MetricSpec(column="Revenue", function="sum")],
        filters=[FilterSpec(column="Region", operator="eq", value="East")],
        chart_type="none",
    )

    result = _execute_analysis(frame, plan)

    assert result["totals"]["sum_Revenue"] == 40
    assert result["rows_before_filters"] == 3
    assert result["rows_analyzed"] == 2


def test_group_by_without_metrics_returns_record_counts():
    frame = pd.DataFrame({"Channel": ["Online", "Offline", "Online", None]})
    plan = AnalysisPlan(operation="group_by", group_column="Channel", top_n=10, chart_type="none")

    result = _execute_analysis(frame, plan)

    counts = {row["Channel"]: row["record_count"] for row in result["groups"]}
    assert counts == {"Online": 2, "Offline": 1, None: 1}


def test_summary_includes_missingness_and_duplicate_rows():
    frame = pd.DataFrame({"A": [1, 1, None], "B": ["x", "x", "y"]})
    result = _execute_analysis(frame, AnalysisPlan(operation="summary", chart_type="none"))

    columns = {item["name"]: item for item in result["columns"]}
    assert columns["A"]["missing_values"] == 1
    assert columns["A"]["missing_percentage"] == pytest.approx(33.3333)
    assert result["duplicate_rows"] == 1


def test_numeric_strings_with_currency_symbols_are_analysed():
    frame = pd.DataFrame({"Revenue": ["$1,200.50", "$300.25"]})
    plan = AnalysisPlan(
        operation="aggregate",
        metrics=[MetricSpec(column="Revenue", function="sum")],
        chart_type="none",
    )

    result = _execute_analysis(frame, plan)

    assert result["totals"]["sum_Revenue"] == pytest.approx(1500.75)


def test_monthly_grouping_consolidates_dates_into_periods():
    frame = pd.DataFrame({
        "Date": ["2025-01-01", "2025-01-19", "2025-02-02"],
        "Revenue": [10, 20, 30],
    })
    plan = AnalysisPlan(
        operation="aggregate",
        group_column="Date",
        metrics=[MetricSpec(column="Revenue", function="sum")],
        time_granularity="month",
        top_n=12,
        chart_type="none",
    )

    result = _execute_analysis(frame, plan)

    assert result["groups"] == [
        {"Date": "2025-01", "record_count": 2, "sum_Revenue": 30},
        {"Date": "2025-02", "record_count": 1, "sum_Revenue": 30},
    ]

def test_mixed_currency_and_plain_values_are_summed():
    frame = pd.DataFrame({"Revenue": ["$1,200", "500", "₹300"]})
    plan = AnalysisPlan(operation="aggregate", metrics=[MetricSpec(column="Revenue", function="sum")], chart_type="none")
    result = _execute_analysis(frame, plan)
    assert result["totals"]["sum_Revenue"] == 2000


def test_top_rows_are_sorted_by_requested_numeric_column():
    frame = pd.DataFrame({"Transaction": ["A", "B", "C"], "Revenue": [100, 900, 400]})
    plan = AnalysisPlan(operation="head", sort_by="Revenue", row_limit=2, chart_type="none")
    result = _execute_analysis(frame, plan)
    assert [row["Transaction"] for row in result["rows"]] == ["B", "C"]


def test_summary_reports_invalid_dates_and_numeric_outliers():
    frame = pd.DataFrame({"OrderDate": ["2026-01-01", "bad-date", "2026-01-03", "2026-01-04"],
                          "Revenue": [10, 11, 12, 1000]})
    result = _execute_analysis(frame, AnalysisPlan(operation="summary", chart_type="none"))
    assert result["invalid_dates"][0]["invalid_values"] == 1
    assert any(item["column"] == "Revenue" for item in result["numeric_outliers"])