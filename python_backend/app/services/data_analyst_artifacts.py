"""Generate and persist bounded Data Analyst artifacts in Backblaze B2."""
from __future__ import annotations

import io
import json
import logging
import re
import secrets
import uuid
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill, Alignment
from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from app.models.file_record import FileRecord
from app.services.b2_storage import build_object_key, upload_file

logger = logging.getLogger(__name__)

MAX_ARTIFACT_BYTES = 15 * 1024 * 1024


def _slug(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._-")
    return (value or "analysis")[:100]


def _analysis_records(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("groups", "rows", "counts", "columns"):
        rows = analysis.get(key)
        if isinstance(rows, list) and rows and all(isinstance(row, dict) for row in rows):
            return rows
    totals = analysis.get("totals")
    if isinstance(totals, dict) and totals:
        return [{"metric": key, "value": value} for key, value in totals.items()]
    stats = analysis.get("numeric_summary")
    if isinstance(stats, dict) and stats:
        records = []
        for column, values in stats.items():
            if isinstance(values, dict):
                records.append({"column": column, **values})
        return records
    return []


def _combined_analysis_rows(source_dataframe: pd.DataFrame, analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """Build one sectioned export using the source schema, without domain-specific columns."""
    output: list[dict[str, Any]] = []

    def add(section: str, record: dict[str, Any]) -> None:
        if len(output) < 20_000:
            output.append({"section": section, **{str(key): value for key, value in record.items()}})

    for record in source_dataframe.head(10_000).to_dict(orient="records"):
        add("raw_data", record)
    for metric, value in (analysis.get("totals") or {}).items():
        add("analysis_metrics", {"metric": metric, "value": value})
    for record in _analysis_records(analysis):
        add(f"current_analysis:{analysis.get('operation', 'analysis')}", record)

    numeric_columns: list[str] = []
    for column in source_dataframe.columns:
        values = pd.to_numeric(source_dataframe[column], errors="coerce")
        nonempty = int(source_dataframe[column].notna().sum())
        if values.notna().sum() and (not nonempty or values.notna().sum() / nonempty >= 0.5):
            numeric_columns.append(str(column))
    categorical_columns = [
        str(column) for column in source_dataframe.columns
        if str(column) not in numeric_columns and 1 < source_dataframe[column].nunique(dropna=False) <= 100
    ]

    for group_column in categorical_columns[:10]:
        for metric_column in numeric_columns[:10]:
            values = pd.to_numeric(source_dataframe[metric_column], errors="coerce")
            grouped = pd.DataFrame({"group": source_dataframe[group_column], "value": values}).groupby(
                "group", dropna=False
            )["value"].sum(min_count=1).sort_values(ascending=False)
            for group_value, total in grouped.items():
                add(f"group_summary:{group_column}:{metric_column}", {
                    group_column: group_value, f"sum_{metric_column}": total,
                })

    # Date detection is value-based so arbitrary date-column labels are supported.
    for date_column in source_dataframe.columns:
        if str(date_column) in numeric_columns:
            continue
        parsed = pd.to_datetime(source_dataframe[date_column], errors="coerce", format="mixed")
        nonempty = int(source_dataframe[date_column].notna().sum())
        if not nonempty or parsed.notna().sum() / nonempty < 0.7:
            continue
        for metric_column in numeric_columns[:10]:
            values = pd.to_numeric(source_dataframe[metric_column], errors="coerce")
            periods = parsed.dt.to_period("M").astype("string")
            grouped = pd.DataFrame({"period": periods, "value": values}).dropna(subset=["period"]).groupby(
                "period"
            )["value"].sum(min_count=1).sort_index()
            for period, total in grouped.items():
                add(f"monthly_summary:{date_column}:{metric_column}", {
                    "month": period, f"sum_{metric_column}": total,
                })

    for metric_column in numeric_columns[:10]:
        values = pd.to_numeric(source_dataframe[metric_column], errors="coerce")
        for rank, index in enumerate(values.nlargest(min(3, int(values.notna().sum()))).index, start=1):
            add(f"top_records:{metric_column}", {"rank": rank, **source_dataframe.loc[index].to_dict()})
    return output


def _dataset_export_requested(text: str) -> bool:
    return bool(re.search(
        r"\b(dataset|raw data|raw transaction data|source data|original data|full data|all rows|entire dataset)\b|\bdata\s+and\s+.*summary\b",
        text,
    ))


def _summary_export_rows(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    groups = analysis.get("groups")
    return groups if isinstance(groups, list) and groups else _analysis_records(analysis)


def _csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")


def _xlsx_bytes(
    rows: list[dict[str, Any]],
    filename: str,
    analysis: dict[str, Any],
    *,
    source_dataframe: pd.DataFrame | None = None,
    summary_rows: list[dict[str, Any]] | None = None,
    dashboard: bool = False,
) -> bytes:
    """Build one bounded workbook with separate worksheets for related outputs."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        if source_dataframe is not None:
            source_dataframe.head(10_000).to_excel(writer, index=False, sheet_name="Source Data")
        analysis_rows = summary_rows if summary_rows else rows
        pd.DataFrame(analysis_rows).to_excel(writer, index=False, sheet_name="Analysis")
        totals_rows = [{"metric": key, "value": value} for key, value in (analysis.get("totals") or {}).items()]
        if totals_rows:
            pd.DataFrame(totals_rows).to_excel(writer, index=False, sheet_name="Totals")
        pd.DataFrame([{"filename": filename, "operation": analysis.get("operation"),
                       "rows_analyzed": analysis.get("rows_analyzed")}]).to_excel(
            writer, index=False, sheet_name="Metadata"
        )

        if dashboard:
            workbook = writer.book
            sheet = workbook.create_sheet("Dashboard", 0)
            sheet["A1"] = f"Data Dashboard — {Path(filename).stem}"
            sheet["A1"].font = Font(size=16, bold=True)
            sheet["A3"] = "Source file"
            sheet["B3"] = filename
            sheet["A4"] = "Rows analysed"
            sheet["B4"] = analysis.get("rows_analyzed", len(source_dataframe) if source_dataframe is not None else None)
            metric_row = 6
            for key, value in (analysis.get("totals") or {}).items():
                sheet.cell(metric_row, 1, str(key))
                sheet.cell(metric_row, 2, value)
                metric_row += 1
            for cell in sheet[1]:
                cell.fill = PatternFill("solid", fgColor="D9EAF7")
            sheet.column_dimensions["A"].width = 28
            sheet.column_dimensions["B"].width = 24

            chart_source = summary_rows or rows
            if chart_source:
                frame = pd.DataFrame(chart_source)
                if len(frame.columns) >= 2:
                    label_col = str(frame.columns[0])
                    value_col = next((str(c) for c in frame.columns[1:] if pd.to_numeric(frame[c], errors="coerce").notna().any()), None)
                    if value_col:
                        start = max(metric_row + 1, 12)
                        sheet.cell(start, 1, label_col)
                        sheet.cell(start, 2, value_col)
                        for offset, record in enumerate(chart_source[:30], start=1):
                            sheet.cell(start + offset, 1, str(record.get(label_col, ""))[:100])
                            numeric = pd.to_numeric(pd.Series([record.get(value_col)]), errors="coerce").iloc[0]
                            sheet.cell(start + offset, 2, float(numeric) if pd.notna(numeric) else None)
                        if len(chart_source) > 0:
                            chart = BarChart()
                            chart.type = "col"
                            chart.style = 10
                            chart.title = f"{value_col} by {label_col}"
                            chart.y_axis.title = value_col
                            chart.x_axis.title = label_col
                            data = Reference(sheet, min_col=2, min_row=start, max_row=start + min(len(chart_source), 30))
                            categories = Reference(sheet, min_col=1, min_row=start + 1, max_row=start + min(len(chart_source), 30))
                            chart.add_data(data, titles_from_data=True)
                            chart.set_categories(categories)
                            chart.height = 7
                            chart.width = 14
                            sheet.add_chart(chart, "D3")
            sheet.freeze_panes = "A3"
    return output.getvalue()


def _requested_filename(text: str, extension: str, default: str) -> str:
    """Honor an explicitly requested output filename with a matching extension."""
    ext = re.escape(extension.lstrip("."))
    named = re.search(
        r"\b(?:named|called|filename(?:\s+is)?|save\s+as)\s+[\"']?([A-Za-z0-9][A-Za-z0-9._ -]{0,100}?\." + ext + r")\b",
        text, re.IGNORECASE,
    )
    match = named or re.search(r"\b([A-Za-z0-9][A-Za-z0-9._-]{0,100}\." + ext + r")\b", text, re.IGNORECASE)
    if not match:
        return default
    return _slug(match.group(1).strip().replace(" ", "_"))


def _chart_png(spec: dict[str, Any]) -> bytes:
    chart_type = spec.get("chartType")
    data = spec.get("data") or []
    if not data:
        raise ValueError("Chart has no data points")
    labels = [str(item.get("x", item.get("name", "")))[:80] for item in data]
    values = [float(item.get("y", item.get("value", 0))) for item in data]
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=150)
    if chart_type == "pie":
        ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
        ax.axis("equal")
    elif chart_type == "line":
        ax.plot(labels, values, marker="o")
        ax.tick_params(axis="x", rotation=35)
    else:
        ax.bar(labels, values)
        ax.tick_params(axis="x", rotation=35)
    ax.set_title(str(spec.get("title") or "Data analysis chart")[:200])
    fig.tight_layout()
    output = io.BytesIO()
    fig.savefig(output, format="png", bbox_inches="tight")
    plt.close(fig)
    return output.getvalue()


def _report_docx_bytes(title: str, filename: str, analysis: dict[str, Any], rows: list[dict[str, Any]]) -> bytes:
    document = Document()
    document.add_heading(title, level=0)
    document.add_paragraph(f"Source file: {filename}")
    document.add_paragraph(f"Operation: {analysis.get('operation', 'analysis')}")
    document.add_paragraph(f"Rows analysed: {analysis.get('rows_analyzed', 'unknown')}")
    totals = analysis.get("totals") or {}
    if totals:
        document.add_heading("Calculated metrics", level=1)
        table = document.add_table(rows=1, cols=2)
        table.style = "Light Shading Accent 1"
        table.rows[0].cells[0].text = "Metric"
        table.rows[0].cells[1].text = "Value"
        for key, value in totals.items():
            cells = table.add_row().cells
            cells[0].text = str(key)
            cells[1].text = str(value)
    if rows:
        document.add_heading("Results", level=1)
        keys = list(rows[0].keys())[:12]
        table = document.add_table(rows=1, cols=len(keys))
        table.style = "Light Shading Accent 1"
        for index, key in enumerate(keys):
            table.rows[0].cells[index].text = str(key)[:100]
        for row in rows[:100]:
            cells = table.add_row().cells
            for index, key in enumerate(keys):
                cells[index].text = str(row.get(key, ""))[:500]
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _report_pdf_bytes(title: str, filename: str, analysis: dict[str, Any], rows: list[dict[str, Any]]) -> bytes:
    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=0.45*inch,
                            leftMargin=0.45*inch, topMargin=0.45*inch, bottomMargin=0.45*inch)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 8),
             Paragraph(f"Source file: {filename}", styles["BodyText"]),
             Paragraph(f"Operation: {analysis.get('operation', 'analysis')} | Rows analysed: {analysis.get('rows_analyzed', 'unknown')}", styles["BodyText"]), Spacer(1, 10)]
    totals = analysis.get("totals") or {}
    if totals:
        story.append(Paragraph("Calculated metrics", styles["Heading2"]))
        table_data = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in totals.items()]
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e8eef7")),
                                   ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
                                   ("VALIGN", (0,0), (-1,-1), "TOP")]))
        story.extend([table, Spacer(1, 10)])
    if rows:
        story.append(Paragraph("Results", styles["Heading2"]))
        keys = list(rows[0].keys())[:10]
        table_data = [[str(k)[:60] for k in keys]]
        table_data.extend([[str(row.get(k, ""))[:120] for k in keys] for row in rows[:100]])
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e8eef7")),
                                   ("GRID", (0,0), (-1,-1), 0.3, colors.grey),
                                   ("FONTSIZE", (0,0), (-1,-1), 7),
                                   ("VALIGN", (0,0), (-1,-1), "TOP")]))
        story.append(table)
    doc.build(story)
    return output.getvalue()


def persist_artifact(
    db, *, user_id, conversation_id, source_file: FileRecord, filename: str,
    content_type: str, artifact_type: str, payload: bytes, metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not payload or len(payload) > MAX_ARTIFACT_BYTES:
        raise ValueError("Generated artifact is empty or exceeds the 15 MB limit")
    file_id = uuid.uuid4()
    extension = Path(filename).suffix.lower()
    object_name = f"{secrets.token_hex(16)}{extension}"
    object_key = build_object_key(str(user_id), str(conversation_id), str(file_id), object_name)
    import hashlib
    digest = hashlib.sha256(payload).hexdigest()
    uploaded = False
    committed = False
    try:
        upload_file(io.BytesIO(payload), object_key, content_type, digest)
        uploaded = True
        record = FileRecord(
            id=file_id, user_id=user_id, conversation_id=conversation_id,
            original_filename=filename, storage_key=object_key, extension=extension,
            content_type=content_type, size_bytes=len(payload), sha256=digest,
            ingestion_status="completed", file_role="generated_artifact",
            created_by_type="agent", artifact_type=artifact_type,
            message_id=None,
            artifact_metadata={**(metadata or {}), "source_file_id": str(source_file.id)},
        )
        db.add(record)
        db.commit()
        committed = True
        db.refresh(record)
    except Exception:
        db.rollback()
        if uploaded and not committed:
            try:
                from app.services.b2_storage import delete_file
                delete_file(object_key)
            except Exception:
                logger.exception("Could not clean up failed artifact upload")
        raise
    return {
        "id": str(record.id), "file_id": str(record.id), "filename": record.original_filename,
        "title": Path(filename).stem.replace("_", " "), "type": artifact_type,
        "format": extension.lstrip("."), "content_type": content_type,
        "size_bytes": len(payload), "file_role": record.file_role,
        "download_url": f"/api/v1/files/{record.id}/download?conversation_id={conversation_id}",
        "metadata": metadata or {},
    }


def generate_requested_artifacts(
    db, *, user_id, conversation_id, source_file: FileRecord, query: str,
    filename: str, analysis: dict[str, Any], chart_spec: dict[str, Any] | None,
    source_dataframe: pd.DataFrame | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Generate requested artifacts independently so one failed format does not block others."""
    text = query.casefold()
    rows = _analysis_records(analysis)
    dataset_requested = _dataset_export_requested(text) or bool(
        re.search(r"\b(raw|source|original|full|entire)\s+(data|dataset)\b", text)
    )
    combined_requested = bool(re.search(
        r"\b(combine|combined|single file|one csv|one file|everything into one|all calculated sections|same workbook|same excel|in one workbook)\b", text
    )) or bool(re.search(r"\b(source|raw|original|transaction)\s+(data|dataset)\b.{0,100}\b(and|with)\b.{0,60}\b(summary|dashboard|analysis)\b", text))
    if source_dataframe is not None and dataset_requested:
        rows = source_dataframe.head(10_000).to_dict(orient="records")
    summary_rows = _summary_export_rows(analysis)
    combined_rows = (
        _combined_analysis_rows(source_dataframe, analysis)
        if source_dataframe is not None and combined_requested
        else []
    )
    artifacts: list[dict[str, Any]] = []
    warnings: list[str] = []
    title = f"Data analysis report - {Path(filename).stem}"
    requests_dashboard = bool(re.search(r"\b(dashboard|dashboard in excel|excel dashboard)\b", text))
    requests_chart = bool(re.search(r"\b(chart|plot|graph|visuali[sz]e)\b", text))
    requests_csv = bool(re.search(r"\b(csv|export to csv|download csv)\b", text))
    requests_xlsx = bool(re.search(r"\b(xlsx|excel|spreadsheet|workbook)\b", text))
    requests_docx = bool(re.search(r"\b(doc|docx|word document|word report|doc report|word file)\b", text))
    requests_pdf = bool(re.search(r"\b(pdf|pdf report)\b", text))
    # A dashboard explicitly requested in Excel belongs inside that workbook;
    # do not create a separate PNG artifact for the same chart.
    requests_chart_image = requests_chart and not requests_xlsx and not requests_dashboard

    def save_one(label: str, builder, *, artifact_filename: str, content_type: str,
                 artifact_type: str, metadata: dict[str, Any]) -> None:
        try:
            payload = builder()
            artifacts.append(persist_artifact(
                db, user_id=user_id, conversation_id=conversation_id, source_file=source_file,
                filename=artifact_filename, content_type=content_type,
                artifact_type=artifact_type, payload=payload, metadata=metadata,
            ))
        except Exception as exc:
            logger.exception("Could not generate or persist requested %s artifact", label)
            warnings.append(f"The analysis succeeded, but the {label} artifact could not be saved ({type(exc).__name__}).")

    source_metadata = {"source_file_id": str(source_file.id), "operation": analysis.get("operation")}
    if requests_chart_image:
        if chart_spec:
            save_one("PNG chart", lambda: _chart_png(chart_spec),
                     artifact_filename=f"{_slug(Path(filename).stem)}_chart.png", content_type="image/png",
                     artifact_type="chart_image", metadata={**source_metadata, "chart_spec": chart_spec})
        else:
            warnings.append("No suitable chart specification was produced, so no chart image was saved.")
    if requests_csv:
        if source_dataframe is not None and (combined_requested or (dataset_requested and summary_rows)):
            csv_rows = combined_rows or _combined_analysis_rows(source_dataframe, analysis)
            csv_name = _requested_filename(query, ".csv", f"{_slug(Path(filename).stem)}_analysis.csv")
            save_one("CSV export", lambda: _csv_bytes(csv_rows),
                     artifact_filename=csv_name, content_type="text/csv",
                     artifact_type="csv_export", metadata={**source_metadata, "sections": True})
        elif rows:
            save_one("CSV export", lambda: _csv_bytes(rows),
                     artifact_filename=_requested_filename(query, ".csv", f"{_slug(Path(filename).stem)}_analysis.csv"), content_type="text/csv",
                     artifact_type="csv_export", metadata=source_metadata)
        else:
            warnings.append("There are no tabular results to export as CSV for this request.")
    if requests_xlsx or requests_dashboard:
        include_source = source_dataframe is not None and (
            dataset_requested or combined_requested or requests_dashboard or (requests_chart and requests_xlsx)
            or bool(re.search(r"\b(source|raw|original|transaction)\s+(data|dataset)\b", text))
        )
        include_summary = bool(summary_rows) and (
            include_source or combined_requested or requests_dashboard
            or bool(re.search(r"\b(summary|monthly|grouped|analysis)\b", text))
        )
        workbook_rows = summary_rows if include_summary else rows
        default_name = f"{_slug(Path(filename).stem)}_analysis.xlsx"
        requested_name = _requested_filename(query, ".xlsx", default_name)
        save_one(
            "Excel workbook",
            lambda: _xlsx_bytes(
                workbook_rows, filename, analysis,
                source_dataframe=source_dataframe if include_source else None,
                summary_rows=summary_rows if include_summary else None,
                dashboard=requests_dashboard or (requests_chart and requests_xlsx),
            ),
            artifact_filename=requested_name,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            artifact_type="excel_export",
            metadata={**source_metadata, "includes_source_data": include_source,
                      "includes_summary": include_summary, "dashboard": requests_dashboard or (requests_chart and requests_xlsx)},
        )
    report_rows = combined_rows or rows
    if requests_docx:
        save_one("DOCX report", lambda: _report_docx_bytes(title, filename, analysis, report_rows),
                 artifact_filename=_requested_filename(query, ".docx", f"{_slug(Path(filename).stem)}_report.docx"),
                 content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                 artifact_type="report", metadata={**source_metadata, "format": "docx"})
    if requests_pdf:
        save_one("PDF report", lambda: _report_pdf_bytes(title, filename, analysis, report_rows),
                 artifact_filename=_requested_filename(query, ".pdf", f"{_slug(Path(filename).stem)}_report.pdf"), content_type="application/pdf",
                 artifact_type="report", metadata={**source_metadata, "format": "pdf"})
    return artifacts, warnings
