"""Validate compact chart specifications for client-side rendering."""
from __future__ import annotations

from typing import Any
from langchain_core.tools import StructuredTool

ALLOWED_CHART_TYPES = {"bar", "line", "pie"}
MAX_POINTS = 100


def build_chart_spec(rows: list[dict[str, Any]], chart_type: str, x_key: str, y_key: str, title: str = "Analysis chart") -> dict[str, Any]:
    if chart_type not in ALLOWED_CHART_TYPES:
        raise ValueError("chart_type must be bar, line, or pie")
    if not rows or len(rows) > MAX_POINTS:
        raise ValueError(f"rows must contain between 1 and {MAX_POINTS} items")
    if any(x_key not in row or y_key not in row for row in rows):
        raise ValueError("Each row must contain the selected x_key and y_key")
    data = []
    for row in rows:
        value = row[y_key]
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"{y_key} must be numeric for charting")
        data.append({"x": str(row[x_key])[:200], "y": value})
    if chart_type == "pie":
        return {"chartType": "pie", "title": title[:200], "nameKey": "x", "valueKey": "y", "series": [{"dataKey": "y", "label": y_key}], "data": data}
    return {"chartType": chart_type, "title": title[:200], "xKey": "x", "series": [{"dataKey": "y", "label": y_key}], "data": data}


def build_chart_tools():
    # StructuredTool's schema uses JSON-compatible rows, keeping chart creation
    # separate from calculations and avoiding executable plotting code.
    return [StructuredTool.from_function(
        func=build_chart_spec,
        name="build_chart_spec",
        description="Build a validated bar, line, or pie chart specification from already-computed rows. Values must already be numeric; this tool does not calculate data.",
    )]
