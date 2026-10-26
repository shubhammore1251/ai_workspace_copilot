"""Development-only SQLAlchemy model-to-PostgreSQL schema synchronizer.

This uses Alembic's autogeneration comparison APIs in-memory. It does NOT use
an alembic/ directory, revision files, or the alembic_version table.

Safety:
- Defaults to dry-run.
- Requires --apply to execute changes.
- Requires --allow-destructive for drops and potentially destructive alterations.
- Executes changes transactionally where PostgreSQL supports transactional DDL.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from alembic.autogenerate import produce_migrations
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.operations.ops import (
    AlterColumnOp,
    DropColumnOp,
    DropConstraintOp,
    DropIndexOp,
    DropTableOp,
    ModifyTableOps,
)
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import MetaData

from app.core.config import settings
from app.db.base import Base
import app.models  # noqa: F401 -- import all model modules to register metadata


@dataclass(frozen=True)
class PlannedChange:
    description: str
    destructive: bool
    operation: Any


def _database_url() -> str:
    url = settings.database_url
    if not url:
        raise RuntimeError(
            "database_url is empty. Set DATABASE_URL in your python_backend/.env."
        )
    # This tool intentionally uses a synchronous SQLAlchemy engine.
    if url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _database_identity(url: str) -> tuple[str, str, int | None, str]:
    parsed = make_url(url)
    return (
        parsed.drivername,
        parsed.host or "",
        parsed.port,
        parsed.database or "",
    )


def _describe(operation: Any) -> str:
    name = type(operation).__name__
    table = getattr(operation, "table_name", None)
    column = getattr(operation, "column_name", None)
    constraint = getattr(operation, "constraint_name", None)
    index = getattr(operation, "index_name", None)

    if name == "CreateTableOp":
        return f"CREATE TABLE {table}"
    if name == "DropTableOp":
        return f"DROP TABLE {table}"
    if name == "AddColumnOp":
        return f"ADD COLUMN {table}.{operation.column.name}"
    if name == "DropColumnOp":
        return f"DROP COLUMN {table}.{column}"
    if name == "AlterColumnOp":
        changes = []
        if operation.modify_type is not None:
            changes.append(f"type -> {operation.modify_type}")
        if operation.modify_nullable is not None:
            changes.append(f"nullable -> {operation.modify_nullable}")
        if operation.modify_server_default is not False:
            changes.append("server default change")
        if operation.modify_name is not None:
            changes.append(f"name -> {operation.modify_name}")
        return f"ALTER COLUMN {table}.{column} ({', '.join(changes) or 'alter'})"
    if name == "CreateIndexOp":
        return f"CREATE INDEX {index} ON {table}"
    if name == "DropIndexOp":
        return f"DROP INDEX {index} ON {table}"
    if name == "CreateForeignKeyOp":
        return f"ADD FOREIGN KEY {constraint} ON {table}"
    if name == "CreateUniqueConstraintOp":
        return f"ADD UNIQUE CONSTRAINT {constraint} ON {table}"
    if name == "CreateCheckConstraintOp":
        return f"ADD CHECK CONSTRAINT {constraint} ON {table}"
    if name == "DropConstraintOp":
        return f"DROP CONSTRAINT {constraint} ON {table}"
    if name == "CreatePrimaryKeyOp":
        return f"ADD PRIMARY KEY {constraint} ON {table}"
    if name == "DropPrimaryKeyOp":
        return f"DROP PRIMARY KEY {constraint} ON {table}"
    return f"{name}: {operation}"


def _flatten_operations(operations: list[Any]) -> list[Any]:
    flattened: list[Any] = []
    for operation in operations:
        if isinstance(operation, ModifyTableOps):
            flattened.extend(_flatten_operations(operation.ops))
        else:
            flattened.append(operation)
    return flattened


def _is_destructive(operation: Any) -> bool:
    if isinstance(operation, (DropTableOp, DropColumnOp, DropConstraintOp, DropIndexOp)):
        return True
    if isinstance(operation, AlterColumnOp):
        # Any column alteration may fail or lose data, so require explicit consent.
        return (
            operation.modify_type is not None
            or operation.modify_nullable is not None
            or operation.modify_name is not None
            or operation.modify_server_default is not False
        )
    return False


def plan_schema_changes(connection) -> list[PlannedChange]:
    """Compare registered model metadata with the connected database."""
    context = MigrationContext.configure(
        connection,
        opts={
            "compare_type": True,
            "compare_server_default": False,
            "target_metadata": Base.metadata,
            "include_schemas": False,
        },
    )
    migration = produce_migrations(context, Base.metadata)
    operations = _flatten_operations(migration.upgrade_ops.ops)
    return [
        PlannedChange(
            description=_describe(operation),
            destructive=_is_destructive(operation),
            operation=operation,
        )
        for operation in operations
    ]


def sync_schema(*, apply: bool = False, allow_destructive: bool = False) -> list[str]:
    """Print/return planned changes, optionally applying them.

    With no changes, returns an empty list. Destructive changes are never
    applied unless allow_destructive=True.
    """
    url = _database_url()
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            changes = plan_schema_changes(connection)
            descriptions = [
                ("DESTRUCTIVE: " if item.destructive else "") + item.description
                for item in changes
            ]

            if not changes:
                print("Schema is already synchronized with SQLAlchemy models.")
                return []

            print("Planned schema changes:")
            for description in descriptions:
                print(f"  - {description}")

            if not apply:
                print("\nDry run only. Re-run with --apply to execute.")
                return descriptions

            # Metadata inspection starts an implicit read transaction. End it
            # before opening the explicit DDL transaction below.
            connection.rollback()

            destructive = [item for item in changes if item.destructive]
            if destructive and not allow_destructive:
                raise RuntimeError(
                    "Plan includes destructive changes. Review the plan, then "
                    "rerun with both --apply and --allow-destructive."
                )

            # Apply all planned DDL in one transaction. PostgreSQL supports
            # transactional DDL; failures roll back the transaction.
            with connection.begin():
                context = MigrationContext.configure(
                    connection,
                    opts={
                        "compare_type": True,
                        "compare_server_default": False,
                        "target_metadata": Base.metadata,
                        "include_schemas": False,
                    },
                )
                migration = produce_migrations(context, Base.metadata)
                operations = Operations(context)
                for operation in _flatten_operations(migration.upgrade_ops.ops):
                    operations.invoke(operation)

            print("Schema synchronization completed.")
            return descriptions
    finally:
        engine.dispose()


def reset_schema(*, confirm: bool = False) -> None:
    """Drop and recreate all registered tables in an explicitly confirmed dev DB.

    This is intentionally separate from ``sync_schema``. It is destructive and
    must never run outside a development environment or without ``--confirm``.
    """
    if not confirm:
        raise RuntimeError(
            "Schema reset is destructive. Re-run only for a disposable development database with --confirm."
        )
    environment = str(settings.environment or "").strip().lower()
    if environment not in {"development", "dev", "local", "test"}:
        raise RuntimeError(
            "Schema reset is allowed only when ENVIRONMENT is development, dev, local, or test."
        )

    url = _database_url()
    parsed = make_url(url)
    if parsed.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise RuntimeError("Schema reset supports PostgreSQL databases only.")

    engine = create_engine(url, pool_pre_ping=True)
    try:
        # The explicit confirmation and environment guard are mandatory. Drop
        # only tables registered in the current SQLAlchemy model metadata.
        with engine.begin() as connection:
            Base.metadata.drop_all(bind=connection, checkfirst=True)
            Base.metadata.create_all(bind=connection, checkfirst=True)
        print("Development schema reset completed from registered SQLAlchemy models.")
    finally:
        engine.dispose()
