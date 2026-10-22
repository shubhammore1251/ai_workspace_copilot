# Data Analyst Agent

The Data Analyst uses a medium-reasoning model call to create a declarative `AnalysisPlan`; calculations are performed by bounded Pandas operations. It does not execute model-generated Python code. High-confidence request patterns (such as grouping by every month, comparisons over explicitly named numeric columns, and top records ranked by a requested metric) are normalized against the actual loaded schema before execution. Grouping and metric selection are based on the uploaded schema, not fixed sales columns.

## Supported analysis

- Schema and data-quality summary, sample rows, descriptive statistics, value counts, correlation matrices, and bounded numeric aggregation.
- Multiple metrics per request: sum, mean, median, min, max, non-null count, distinct count, and standard deviation.
- Grouped metrics, per-group record counts, top-N groups, ranking, percentage-of-total values, and date grouping by day/week/month/quarter/year.
- Declarative filters: equality/inequality, contains, numeric comparisons, membership, null, and non-null checks.
- Mixed currency-formatted numeric strings, including columns mixing formatted and plain values.
- Optional validated bar, line, or pie chart specifications for interactive client rendering, plus basic embedded Excel charts when an Excel dashboard is requested.
- Data-quality checks for missing values, duplicate rows, invalid values in date-named columns, and potential numeric outliers using the 1.5×IQR rule. Outliers are flagged for review, not declared erroneous.

## File formats

- Tabular input: CSV, XLSX, and XLS.
- Documents: DOCX (first native table) and text-based PDF tables.
- Images: PNG/JPG/JPEG/WEBP when extraction has completed and produced a clearly delimited table.
- XPS is not currently supported.
- PDF and image extraction must yield a clearly delimited table; arbitrary prose is not guessed into rows.

## Generated artifacts and persistence

When explicitly requested, the agent can generate:

- PNG chart images, alongside the structured chart specification for the chat UI.
- CSV exports as one CSV artifact. When both source data and analysis output are requested, the CSV uses a `section` column to keep the tables distinguishable.
- One XLSX workbook per Excel request, with separate worksheets for source data, analysis results, totals, metadata, and an optional basic dashboard. A requested dashboard uses a simple embedded Excel chart rather than requiring an expensive dashboard-generation model.
- PDF and DOCX reports only when those formats are explicitly requested. The word `report` alone never triggers PDF generation; if the format is unspecified, the agent asks before creating artifacts.
- Explicitly requested output filenames, when present, are preserved if they match the requested format.

Generated binary files are uploaded to Backblaze B2 and represented by `file_records`. File records include `file_role`, `created_by_type`, `artifact_type`, `message_id`, and JSON metadata. Uploads are associated with the next user message after upload; generated artifacts are associated with the assistant message that returns them. Existing records are migrated with safe defaults (`upload`, `user`, `source_data`). Artifact downloads use the existing authenticated `GET /files/{file_id}/download?conversation_id=...` endpoint, which verifies user and conversation ownership.

The chat response includes persistent artifact metadata in `execution.artifacts`; conversation/message reads also include `files` and `artifacts` on each message, sourced from `file_records` by `message_id`. The download URL is the authenticated backend endpoint, and the response uses the original safe filename rather than exposing the B2 storage key. The frontend is not included in this ZIP; it must render the `chart` artifact's `spec` with its chart component and present generated file artifacts using their `download_url`.

## Limits and security

- Maximum 10,000 rows and 100 columns per analysis.
- Analysis is restricted to active, completed files owned by the authenticated user and current conversation.
- The planner's schema output is validated against actual columns before execution. Filters and aggregations are declarative and bounded.
- Artifact persistence requires valid Backblaze B2 configuration. If file generation/storage fails, the analysis result is returned with an explicit warning rather than a fabricated download link.
- Gmail/Drive/Sheets are still handled by the existing Tools & Actions agent and approval flow. This update does not add a direct “analyze a Google Sheet or Gmail attachment as a Data Analyst input” ingestion bridge.

## Verification

Run `pytest -q` from the backend directory after installing the project dependencies. Focused tests cover mixed currency values, sorting top rows, data-quality diagnostics, intent normalization, and the existing analysis engine.
