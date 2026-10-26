"""Destructively recreate development tables from registered SQLAlchemy models."""
import argparse

from app.db.schema_sync import reset_schema


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Drop and recreate registered tables in a disposable development database."
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm that DATABASE_URL points to a disposable development database.",
    )
    args = parser.parse_args()
    reset_schema(confirm=args.confirm)


if __name__ == "__main__":
    main()
