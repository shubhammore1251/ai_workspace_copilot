"""Destructively recreate development tables from SQLAlchemy models."""
from app.db.schema_sync import reset_schema

if __name__ == "__main__":
    reset_schema()
    print("Development schema reset from registered SQLAlchemy models.")
