"""Compare current SQLAlchemy models with PostgreSQL and optionally apply changes."""
import argparse

from app.db.schema_sync import sync_schema


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Synchronize PostgreSQL schema to registered SQLAlchemy models."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the displayed schema changes. Without this flag, runs a dry run.",
    )
    parser.add_argument(
        "--allow-destructive",
        action="store_true",
        help="Permit dropping tables/columns/constraints and altering columns.",
    )
    args = parser.parse_args()

    sync_schema(apply=args.apply, allow_destructive=args.allow_destructive)


if __name__ == "__main__":
    main()
