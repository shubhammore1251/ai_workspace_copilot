"""Run one bounded email-ingestion pass. Schedule this command with cron/systemd."""
import argparse
import json
import logging
from app.db.session import SessionLocal
from app.services.email_ingestion_worker import poll_support_mailboxes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

def main() -> None:
    parser = argparse.ArgumentParser(description="Poll connected support inboxes in bounded batches")
    parser.add_argument("--batch-size", type=int, default=25, help="Messages per Composio fetch (1-100)")
    parser.add_argument("--max-batches-per-connection", type=int, default=4)
    args = parser.parse_args()
    db = SessionLocal()
    try:
        print(json.dumps(poll_support_mailboxes(db, batch_size=args.batch_size, max_batches_per_connection=args.max_batches_per_connection), indent=2))
    finally:
        db.close()

if __name__ == "__main__":
    main()
