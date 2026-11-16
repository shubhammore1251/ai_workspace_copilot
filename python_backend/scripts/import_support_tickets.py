#!/usr/bin/env python3
"""Import public support-ticket datasets through the authenticated AWC API.

This script never connects to the application database or enqueues Celery jobs.
The API owns persistence, idempotency, ticket workflow dispatch and authorization.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx

KAGGLE_URL = "https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets/data"
HF_DATASET = "Ataur77/ecommerce-customer-support"
HF_ROWS_URL = "https://datasets-server.huggingface.co/rows"

ALIASES = {
    "subject": ("subject", "ticket subject", "title"),
    "body": ("body", "description", "ticket description", "complaint", "message", "query"),
    "customer_email": ("customer email", "email", "requester email", "from"),
    "category": ("category", "queue", "department", "ticket type"),
    "priority": ("priority", "urgency", "severity"),
    "answer": ("answer", "resolution", "agent answer", "response"),
    "external_id": ("ticket id", "ticket_id", "id", "case id"),
    "language": ("language", "lang"),
    "status": ("status", "ticket status"),
}


def _normalized(row: dict[str, Any]) -> dict[str, Any]:
    return {str(key).strip().lower().replace("_", " "): value for key, value in row.items()}


def _get(row: dict[str, Any], field: str) -> str:
    for alias in ALIASES[field]:
        value = row.get(alias)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _priority(value: str) -> str:
    value = value.strip().lower()
    if value in {"urgent", "immediate", "critical", "p0", "p1"}:
        return "urgent"
    if value in {"high", "p2"}:
        return "high"
    return "normal"


def _ticket_payload(raw: dict[str, Any], dataset: str, row_number: int) -> dict[str, Any] | None:
    row = _normalized(raw)
    body = _get(row, "body")
    if len(body) < 5:
        return None
    subject = _get(row, "subject") or (body[:77].rstrip() + "…" if len(body) > 80 else body)
    original_id = _get(row, "external_id")
    identity = original_id or hashlib.sha256(f"{dataset}:{row_number}:{subject}:{body}".encode()).hexdigest()
    # Prefixing makes IDs stable and prevents collisions between the two datasets.
    external_id = f"awc-dataset-{dataset}-{identity}"[:300]
    payload: dict[str, Any] = {
        "external_ticket_id": external_id,
        "customer_email": _get(row, "customer_email") or None,
        "subject": subject[:300],
        "body": body[:20000],
        "source": "dataset",
        "category": _get(row, "category")[:50] or None,
        "priority": _priority(_get(row, "priority")),
    }
    return payload


def read_csv(path: Path):
    # utf-8-sig handles common spreadsheet-exported CSV files.
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def read_huggingface_rows(client: httpx.Client, limit: int | None):
    offset = 0
    page_size = 100
    emitted = 0
    while limit is None or emitted < limit:
        length = min(page_size, limit - emitted) if limit is not None else page_size
        response = client.get(HF_ROWS_URL, params={
            "dataset": HF_DATASET, "config": "default", "split": "train",
            "offset": offset, "length": length,
        })
        response.raise_for_status()
        rows = response.json().get("rows", [])
        if not rows:
            break
        for item in rows:
            yield item.get("row", {})
            emitted += 1
        offset += len(rows)
        if len(rows) < length:
            break


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("kaggle", "ecommerce"), required=True)
    parser.add_argument("--file", type=Path, help="Downloaded Kaggle CSV file (required for kaggle)")
    parser.add_argument("--api-url", default=os.getenv("AWC_API_URL", "http://127.0.0.1:8000/api/v1"))
    parser.add_argument("--limit", type=int, default=None, help="Maximum rows to submit; omit to import all")
    parser.add_argument("--batch-size", type=int, default=25, help="Progress/reporting batch size")
    parser.add_argument("--pause-ms", type=int, default=100, help="Delay between API requests")
    args = parser.parse_args()

    client_id = os.getenv("AWC_INTEGRATION_CLIENT_ID", "").strip()
    client_secret = os.getenv("AWC_INTEGRATION_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        parser.error("Set AWC_INTEGRATION_CLIENT_ID and AWC_INTEGRATION_CLIENT_SECRET in your environment")
    if args.dataset == "kaggle" and (args.file is None or not args.file.is_file()):
        parser.error("For --dataset kaggle, provide --file pointing to the downloaded Kaggle CSV")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.batch_size < 1 or args.pause_ms < 0:
        parser.error("--batch-size must be positive and --pause-ms cannot be negative")
    if not args.api_url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        parser.error("Use HTTPS for remote API URLs; plain HTTP is allowed only for localhost")

    headers = {"X-Client-ID": client_id, "X-Client-Secret": client_secret}
    endpoint = args.api_url.rstrip("/") + "/integrations/webhooks/tickets"
    created = duplicate = skipped = failed = seen = 0
    batch_created = 0

    try:
        with httpx.Client(timeout=httpx.Timeout(30), headers=headers) as client:
            source_rows = read_csv(args.file) if args.dataset == "kaggle" else read_huggingface_rows(client, args.limit)
            for row_number, raw in enumerate(source_rows, start=1):
                if args.limit is not None and seen >= args.limit:
                    break
                payload = _ticket_payload(raw, args.dataset, row_number)
                seen += 1
                if payload is None:
                    skipped += 1
                    continue
                try:
                    response = client.post(endpoint, json=payload)
                    if response.status_code == 401:
                        raise RuntimeError("Integration credentials rejected/revoked; stopping import")
                    response.raise_for_status()
                    outcome = response.json().get("status")
                    if outcome == "created":
                        created += 1
                        batch_created += 1
                    elif outcome == "duplicate":
                        duplicate += 1
                    elif outcome == "skipped":
                        skipped += 1
                    else:
                        failed += 1
                        print(f"Row {row_number}: unexpected API outcome {outcome!r}", file=sys.stderr)
                except RuntimeError:
                    raise
                except (httpx.HTTPError, ValueError) as exc:
                    failed += 1
                    print(f"Row {row_number}: {exc}", file=sys.stderr)
                if seen % args.batch_size == 0:
                    print(f"Processed {seen}: created={created}, duplicate={duplicate}, skipped={skipped}, failed={failed}")
                if args.pause_ms:
                    time.sleep(args.pause_ms / 1000)
    except (httpx.HTTPError, RuntimeError) as exc:
        print(f"Import stopped: {exc}", file=sys.stderr)
        return 2

    print(f"Finished: processed={seen}, created={created}, duplicate={duplicate}, skipped={skipped}, failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
