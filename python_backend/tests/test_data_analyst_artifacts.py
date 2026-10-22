from app.services.data_analyst_artifacts import (
    _chart_png,
    _csv_bytes,
    _combined_analysis_rows,
    generate_requested_artifacts,
    _report_docx_bytes,
    _report_pdf_bytes,
    _xlsx_bytes,
)


def _sample():
    analysis = {
        "operation": "aggregate",
        "rows_analyzed": 2,
        "totals": {"sum_Revenue": 4000},
    }
    rows = [{"Region": "North", "Revenue": 2200}, {"Region": "West", "Revenue": 1800}]
    return analysis, rows


def test_generates_png_chart():
    payload = _chart_png({"chartType": "bar", "title": "Revenue by region",
                          "data": [{"x": "North", "y": 2200}, {"x": "West", "y": 1800}]})
    assert payload.startswith(b"\x89PNG\r\n\x1a\n")


def test_generates_csv_and_xlsx_exports():
    analysis, rows = _sample()
    assert _csv_bytes(rows).startswith(b"\xef\xbb\xbf")
    assert _xlsx_bytes(rows, "sales.csv", analysis).startswith(b"PK")


def test_generates_pdf_and_docx_reports():
    analysis, rows = _sample()
    assert _report_pdf_bytes("Report", "sales.csv", analysis, rows).startswith(b"%PDF")
    assert _report_docx_bytes("Report", "sales.csv", analysis, rows).startswith(b"PK")


def test_persist_artifact_creates_provenance_record(monkeypatch):
    import uuid
    from app.models.file_record import FileRecord
    from app.services import data_analyst_artifacts as service

    class FakeDB:
        record = None
        def add(self, record): self.record = record
        def commit(self): pass
        def refresh(self, record): pass
        def rollback(self): pass

    monkeypatch.setattr(service, "build_object_key", lambda *args: "test/generated.png")
    monkeypatch.setattr(service, "upload_file", lambda *args, **kwargs: None)
    parent = FileRecord(
        id=uuid.uuid4(), user_id=uuid.uuid4(), conversation_id=uuid.uuid4(),
        original_filename="sales.csv", storage_key="test/source.csv", extension=".csv",
        content_type="text/csv", size_bytes=10, sha256="a" * 64,
    )
    db = FakeDB()
    artifact = service.persist_artifact(
        db, user_id=parent.user_id, conversation_id=parent.conversation_id,
        source_file=parent, filename="sales_chart.png", content_type="image/png",
        artifact_type="chart_image", payload=b"png-bytes", metadata={"kind": "chart"},
    )
    assert db.record.file_role == "generated_artifact"
    assert db.record.created_by_type == "agent"
    assert db.record.message_id is None  # linked to the assistant message after it is persisted
    assert db.record.artifact_metadata == {"kind": "chart", "source_file_id": str(parent.id)}
    assert artifact["download_url"].startswith("/api/v1/files/")



def test_combined_export_uses_generic_columns_and_includes_analysis_sections():
    import pandas as pd

    frame = pd.DataFrame({
        "Occurred At": ["2026-01-01", "2026-02-02", "2026-02-12"],
        "Department": ["A", "B", "A"],
        "Amount": [10, 20, 5],
        "Quantity Sold": [2, 3, 1],
    })
    analysis = {
        "operation": "aggregate", "rows_analyzed": 3,
        "totals": {"sum_Amount": 35},
        "group_column": "Department",
        "groups": [{"Department": "A", "sum_Amount": 15}, {"Department": "B", "sum_Amount": 20}],
    }
    rows = _combined_analysis_rows(frame, analysis)
    sections = {row["section"] for row in rows}
    assert "raw_data" in sections
    assert "analysis_metrics" in sections
    assert "current_analysis:aggregate" in sections
    assert "group_summary:Department:Amount" in sections
    assert "monthly_summary:Occurred At:Amount" in sections
    assert "top_records:Amount" in sections


def test_requesting_pdf_and_docx_generates_both_artifacts(monkeypatch):
    import uuid
    import pandas as pd
    from app.models.file_record import FileRecord
    from app.services import data_analyst_artifacts as service

    class FakeDB:
        records = []
        def add(self, record): self.records.append(record)
        def commit(self): pass
        def refresh(self, record): pass
        def rollback(self): pass

    monkeypatch.setattr(service, "build_object_key", lambda *args: f"test/{uuid.uuid4()}.bin")
    monkeypatch.setattr(service, "upload_file", lambda *args, **kwargs: None)
    source = FileRecord(
        id=uuid.uuid4(), user_id=uuid.uuid4(), conversation_id=uuid.uuid4(),
        original_filename="staff.csv", storage_key="test/source.csv", extension=".csv",
        content_type="text/csv", size_bytes=10, sha256="b" * 64,
    )
    db = FakeDB()
    artifacts, warnings = service.generate_requested_artifacts(
        db, user_id=source.user_id, conversation_id=source.conversation_id,
        source_file=source, query="Create both PDF and DOCX reports", filename="staff.csv",
        analysis={"operation": "summary", "rows_analyzed": 2, "totals": {"sum_Salary": 100}},
        chart_spec=None, source_dataframe=pd.DataFrame({"Department": ["A", "B"], "Salary": [40, 60]}),
    )
    assert not warnings
    assert {artifact["format"] for artifact in artifacts} == {"pdf", "docx"}
    assert len(db.records) == 2



def test_dataset_and_summary_exports_create_each_requested_format(monkeypatch):
    import uuid
    import pandas as pd
    from app.models.file_record import FileRecord
    from app.services import data_analyst_artifacts as service

    class FakeDB:
        records = []
        def add(self, record): self.records.append(record)
        def commit(self): pass
        def refresh(self, record): pass
        def rollback(self): pass

    monkeypatch.setattr(service, "build_object_key", lambda *args: f"test/{uuid.uuid4()}.bin")
    monkeypatch.setattr(service, "upload_file", lambda *args, **kwargs: None)
    source = FileRecord(
        id=uuid.uuid4(), user_id=uuid.uuid4(), conversation_id=uuid.uuid4(),
        original_filename="dataset.csv", storage_key="test/source.csv", extension=".csv",
        content_type="text/csv", size_bytes=10, sha256="c" * 64,
    )
    analysis = {
        "operation": "aggregate", "rows_analyzed": 2,
        "groups": [{"Department": "A", "sum_Amount": 10}, {"Department": "B", "sum_Amount": 20}],
        "totals": {"sum_Amount": 30},
    }
    artifacts, warnings = service.generate_requested_artifacts(
        FakeDB(), user_id=source.user_id, conversation_id=source.conversation_id,
        source_file=source,
        query="Export the dataset and summary to CSV and Excel",
        filename="dataset.csv", analysis=analysis, chart_spec=None,
        source_dataframe=pd.DataFrame({"Department": ["A", "B"], "Amount": [10, 20]}),
    )
    assert not warnings
    assert len(artifacts) == 2
    assert {item["format"] for item in artifacts} == {"csv", "xlsx"}
    assert all(item["metadata"].get("includes_source_data") for item in artifacts if item["format"] == "xlsx")
    assert all(item["metadata"].get("includes_summary") for item in artifacts if item["format"] == "xlsx")


def test_excel_report_creates_one_workbook_and_never_assumes_pdf(monkeypatch):
    import io
    import uuid
    import pandas as pd
    from openpyxl import load_workbook
    from app.models.file_record import FileRecord
    from app.services import data_analyst_artifacts as service

    class FakeDB:
        records = []
        def add(self, record): self.records.append(record)
        def commit(self): pass
        def refresh(self, record): pass
        def rollback(self): pass

    monkeypatch.setattr(service, "build_object_key", lambda *args: f"test/{uuid.uuid4()}.bin")
    monkeypatch.setattr(service, "upload_file", lambda *args, **kwargs: None)
    source = FileRecord(
        id=uuid.uuid4(), user_id=uuid.uuid4(), conversation_id=uuid.uuid4(),
        original_filename="sales_test.csv", storage_key="test/source.csv", extension=".csv",
        content_type="text/csv", size_bytes=10, sha256="d" * 64,
    )
    frame = pd.DataFrame({"Date": ["2026-01-01", "2026-02-01"], "Revenue": [100, 200]})
    analysis = {
        "operation": "aggregate", "rows_analyzed": 2, "totals": {"sum_Revenue": 300},
        "groups": [
            {"Date": "2026-01", "sum_Revenue": 100, "record_count": 1},
            {"Date": "2026-02", "sum_Revenue": 200, "record_count": 1},
        ],
    }
    captured = []
    original_persist = service.persist_artifact
    def capture_persist(*args, **kwargs):
        captured.append((kwargs["filename"], kwargs["payload"]))
        return original_persist(*args, **kwargs)
    monkeypatch.setattr(service, "persist_artifact", capture_persist)

    artifacts, warnings = service.generate_requested_artifacts(
        FakeDB(), user_id=source.user_id, conversation_id=source.conversation_id,
        source_file=source,
        query="Generate a downloadable Excel report named sales_report.xlsx containing the source transaction data and a monthly revenue summary.",
        filename="sales_test.csv", analysis=analysis, chart_spec=None, source_dataframe=frame,
    )
    assert not warnings
    assert len(artifacts) == 1
    assert artifacts[0]["format"] == "xlsx"
    assert artifacts[0]["filename"] == "sales_report.xlsx"
    assert len(captured) == 1
    workbook = load_workbook(io.BytesIO(captured[0][1]), data_only=True)
    assert "Source Data" in workbook.sheetnames
    assert "Analysis" in workbook.sheetnames
    assert "Totals" in workbook.sheetnames
    assert "sales_report.pdf" not in [item["filename"] for item in artifacts]
    summary = list(workbook["Analysis"].values)
    assert summary[1][0] == "2026-01"
    assert summary[2][0] == "2026-02"


def test_excel_dashboard_embeds_basic_chart():
    import io
    from openpyxl import load_workbook
    import pandas as pd
    from app.services.data_analyst_artifacts import _xlsx_bytes

    analysis = {"operation": "aggregate", "rows_analyzed": 2, "totals": {"sum_Revenue": 300}}
    rows = [{"Month": "2026-01", "sum_Revenue": 100}, {"Month": "2026-02", "sum_Revenue": 200}]
    payload = _xlsx_bytes(rows, "sales.csv", analysis, source_dataframe=pd.DataFrame({"Revenue": [100, 200]}), summary_rows=rows, dashboard=True)
    workbook = load_workbook(io.BytesIO(payload), data_only=False)
    assert "Dashboard" in workbook.sheetnames
    assert len(workbook["Dashboard"]._charts) == 1
    assert "Source Data" in workbook.sheetnames
    assert "Analysis" in workbook.sheetnames
