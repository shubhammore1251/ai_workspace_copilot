"""Seed the central integration and action catalogs.

Run after ``python -m scripts.sync_dev_schema --apply``:
    python -m scripts.seed_integration_catalog

The operation is idempotent. Existing non-empty auth_config_id values are
preserved so database-managed configuration is not overwritten by .env values.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.integration_catalog import IntegrationActionCatalog, IntegrationCatalog
from app.tools.registry import ACTION_CATALOG, PROVIDER_REGISTRY, classify_tool_name


@dataclass(frozen=True)
class SeedResult:
    integrations_inserted: int = 0
    integrations_updated: int = 0
    actions_inserted: int = 0
    actions_updated: int = 0


def _integration_seed_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for provider, metadata in PROVIDER_REGISTRY.items():
        implemented = bool(metadata.get("implemented", False))
        setting_name = str(metadata.get("setting", ""))
        auth_config_id = str(getattr(settings, setting_name, "") or "").strip()
        rows.append(
            {
                "provider": provider,
                "name": str(metadata["name"]),
                "category": str(metadata["category"]),
                "logo_url": str(metadata["logo_url"]),
                "toolkit_slug": str(metadata.get("toolkit_slug") or provider),
                "auth_config_id": auth_config_id,
                "status": "active" if implemented else "unavailable",
                "is_enabled": implemented,
                "is_implemented": implemented,
            }
        )
    return rows


def _action_seed_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for action_name, metadata in ACTION_CATALOG.items():
        provider = str(metadata["provider"])
        access = classify_tool_name(action_name, provider)
        if access not in {"read", "write"}:
            raise ValueError(
                f"Catalog action {action_name!r} has no valid read/write classification"
            )
        provider_metadata = PROVIDER_REGISTRY.get(provider)
        if provider_metadata is None:
            raise ValueError(
                f"Catalog action {action_name!r} references unknown provider {provider!r}"
            )
        implemented = bool(provider_metadata.get("implemented", False))
        rows.append(
            {
                "action_name": action_name.upper(),
                "provider": provider,
                "label": str(metadata["label"]),
                "description": str(metadata["description"]),
                "access": access,
                "is_enabled": implemented,
                "requires_approval": access == "write",
            }
        )
    return rows


def seed_integration_catalog(db: Session) -> SeedResult:
    """Insert/update catalog records without touching user connection data."""
    counts = {
        "integrations_inserted": 0,
        "integrations_updated": 0,
        "actions_inserted": 0,
        "actions_updated": 0,
    }

    try:
        for values in _integration_seed_rows():
            provider = str(values["provider"])
            existing = db.get(IntegrationCatalog, provider)
            if existing is None:
                db.add(IntegrationCatalog(**values))
                counts["integrations_inserted"] += 1
                continue

            # Catalog metadata is code-managed. Auth config IDs are initialized
            # from the environment only when the database has no value yet.
            for field, value in values.items():
                if field == "auth_config_id":
                    if not (existing.auth_config_id or "").strip() and value:
                        existing.auth_config_id = str(value)
                    continue
                if field != "provider":
                    setattr(existing, field, value)
            counts["integrations_updated"] += 1

        # Disable obsolete catalog slugs instead of deleting them. This keeps
        # historical references intact while ensuring discovery cannot request
        # actions that no longer match Composio's current toolkit catalog.
        current_action_names = {
            str(values["action_name"]).upper() for values in _action_seed_rows()
        }
        existing_actions = db.scalars(select(IntegrationActionCatalog)).all()
        for stale_action in existing_actions:
            if str(stale_action.action_name).upper() not in current_action_names:
                stale_action.is_enabled = False

        for values in _action_seed_rows():
            action_name = str(values["action_name"])
            existing = db.get(IntegrationActionCatalog, action_name)
            if existing is None:
                db.add(IntegrationActionCatalog(**values))
                counts["actions_inserted"] += 1
                continue
            for field, value in values.items():
                if field != "action_name":
                    setattr(existing, field, value)
            counts["actions_updated"] += 1

        db.commit()
    except Exception:
        db.rollback()
        raise

    return SeedResult(**counts)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the PostgreSQL integration and action catalogs."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and report the seed data without writing to PostgreSQL.",
    )
    args = parser.parse_args()

    if args.dry_run:
        integrations = _integration_seed_rows()
        actions = _action_seed_rows()
        print(
            "Integration catalog seed validated: "
            f"{len(integrations)} integrations, {len(actions)} actions."
        )
        for row in integrations:
            print(
                f"  {row['provider']}: status={row['status']}, "
                f"enabled={row['is_enabled']}, implemented={row['is_implemented']}"
            )
        return

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        result = seed_integration_catalog(db)

    print("Integration catalog seeding completed.")
    print(f"  Integrations inserted: {result.integrations_inserted}")
    print(f"  Integrations updated:  {result.integrations_updated}")
    print(f"  Actions inserted:      {result.actions_inserted}")
    print(f"  Actions updated:       {result.actions_updated}")


if __name__ == "__main__":
    main()
