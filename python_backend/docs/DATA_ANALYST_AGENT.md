# Data Analyst Agent

The Data Analyst uses the LLM to create a declarative `AnalysisPlan`; calculations are performed by bounded Pandas operations. It does not execute model-generated Python code.

## Supported analysis

- Schema/data-quality summary, sample rows, descriptive statistics, value counts, and correlation matrices.
- Multiple metrics per request: sum, mean, median, min, max, non-null count, distinct count, and standard deviation.
- Grouped metrics, per-group record counts, top-N groups, ascending/descending ranking, and percentage-of-total values.
- Declarative filters: equality/inequality, contains, numeric comparisons, membership, null, and non-null checks.
- Date grouping by day, week, month, quarter, or year when a usable date column is selected.
- Optional validated bar, line, or pie chart specifications.
- Markdown report artifacts for requests that explicitly ask for a report; chart/report artifacts are returned in the chat `execution.artifacts` field.

## Limits and safety

- Maximum 10,000 rows and 100 columns per file.
- Analysis is restricted to active, completed files owned by the current user and current conversation.
- Supported input extensions in the current loader: CSV, XLSX, DOCX native table, PDF text tables, and image tables with completed extraction. PDF/image extraction still requires clearly delimited table text; the DOCX loader currently reads the first native table.
- The planner's schema output is validated against actual columns before execution. Filters and aggregation are declarative and bounded.
- The report artifact is Markdown content in the API response, not yet a persisted downloadable file. The frontend must render the `execution.artifacts` payload to show charts/reports as rich UI.

## Tests

`tests/test_data_analyst_engine.py` covers multi-metric aggregations, top-N grouped results, percentages, filters, record counts, missingness/duplicates, currency-formatted numeric strings, and monthly grouping.
