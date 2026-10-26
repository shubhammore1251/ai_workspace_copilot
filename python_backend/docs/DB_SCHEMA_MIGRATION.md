# Development Database Schema Sync

AI Workspace Copilot · Python Backend · SQLAlchemy

## 1. Overview

The development schema synchronizer compares registered SQLAlchemy models with the database and applies schema changes without requiring a manually created Alembic migration file for every development change.

It can detect supported schema changes such as:

- Adding tables and columns.
- Modifying column types and nullability.
- Adding or removing supported indexes, foreign keys, and constraints.
- Removing tables or columns that no longer exist in the registered model metadata.

**Warning:** This is a development workflow. Review the planned changes before applying them. Destructive operations can permanently delete database data.

## 2. Run from the backend directory

```bash
cd ~/Development/ai_workspace_copilot/python_backend
```

Activate your virtual environment if it is not already active.

## 3. Commands

### Preview changes (dry run)

Always start here:

```bash
python -m scripts.sync_dev_schema
```

This prints the schema changes that the synchronizer plans to make. It does not apply them.

Example output (illustrative):

```text
Planned schema changes:
  - ADD TABLE example_table
  - ADD COLUMN example_table.description

Dry run only. Re-run with --apply to execute.
```

### Apply non-destructive changes

After reviewing the preview:

```bash
python -m scripts.sync_dev_schema --apply
```

### Apply changes that require destructive authorization

Only use this after reviewing the plan and confirming that destructive changes are intentional:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

`--allow-destructive` authorizes destructive operations in the generated plan. It is not limited to a particular table or column.

## 4. Workflow for common model changes

### A. Add a table

1. Create the SQLAlchemy model.
2. Ensure the model is imported by the application's model-registration module so it is included in `Base.metadata`.
3. Preview the change:

   ```bash
   python -m scripts.sync_dev_schema
   ```

4. If the plan is correct, apply it:

   ```bash
   python -m scripts.sync_dev_schema --apply
   ```

### B. Add a column

1. Add the column to the SQLAlchemy model.
2. Preview and apply:

   ```bash
   python -m scripts.sync_dev_schema
   python -m scripts.sync_dev_schema --apply
   ```

If the new column is non-nullable and the table already contains rows, PostgreSQL may reject the change unless existing rows can receive a valid value. Backfill the data or provide a suitable default before applying.

### C. Modify a column

1. Update the SQLAlchemy model.
2. Preview the generated plan:

   ```bash
   python -m scripts.sync_dev_schema
   ```

3. Review the proposed type, nullability, and constraint changes.
4. Apply with `--apply` if non-destructive, or use `--apply --allow-destructive` only if the reviewed plan requires destructive authorization.

Type conversions or nullability changes can fail when existing data violates the new definition.

### D. Remove a column

1. Remove the column from the SQLAlchemy model.
2. Preview the plan:

   ```bash
   python -m scripts.sync_dev_schema
   ```

3. Confirm that dropping the column and losing its stored data is intentional.
4. If the plan requires destructive authorization, run:

   ```bash
   python -m scripts.sync_dev_schema --apply --allow-destructive
   ```

### E. Add or change a relationship / foreign key

1. Update the relevant model definitions, including `ForeignKey` or table constraints where database enforcement is required.
2. Preview the plan:

   ```bash
   python -m scripts.sync_dev_schema
   ```

3. Apply the reviewed plan:

   ```bash
   python -m scripts.sync_dev_schema --apply
   ```

If the change drops or replaces a constraint and the plan marks it destructive, use `--apply --allow-destructive` only after review. Existing rows that violate a new foreign key or unique constraint can cause the database operation to fail.

Note: a Python ORM `relationship()` alone does not necessarily create a database foreign key. Define the corresponding database constraint when required.

### F. Remove a table

1. Remove the model from the application's registered metadata (including its model import).
2. Preview the plan:

   ```bash
   python -m scripts.sync_dev_schema
   ```

3. Check every table, index, and constraint listed for removal.
4. If the retired table and its data can be deleted, apply:

   ```bash
   python -m scripts.sync_dev_schema --apply --allow-destructive
   ```

Dropping a table permanently removes its stored records. Back up anything that must be retained.

## 5. Common output and errors

| Output / error | Meaning | What to do |
|---|---|---|
| `Dry run only. Re-run with --apply to execute.` | Preview completed; no schema changes were applied. | Review the plan and run with `--apply` if correct. |
| `Plan includes destructive changes...` | The plan contains destructive operations and destructive authorization was not supplied. | Review the plan; if intentional, run with `--apply --allow-destructive`. |
| `No schema changes detected.` | No differences were detected by the comparisons currently enabled. | No action required. |
| Non-nullable column addition fails | Existing rows may not have a valid value for the new column. | Backfill existing rows or introduce a suitable default. |
| Foreign key / unique constraint fails | Existing data may violate the new constraint. | Correct the affected data before retrying. |
| Column type conversion fails | Existing values may not fit the new type. | Clean or convert the data before retrying. |
| Database connection/authentication error | The synchronizer could not connect to PostgreSQL. | Check backend environment settings and database availability. |
| Unsupported/failed schema operation | The synchronizer or database could not apply an operation. | Stop and inspect the specific error before retrying. |

Exact output varies by operation, library version, and PostgreSQL response.

## 6. Example: removing retired GitHub tables

The synchronizer detected obsolete GitHub tables and indexes and printed destructive changes. Running the normal apply command:

```bash
python -m scripts.sync_dev_schema --apply
```

stopped with an error saying the plan included destructive changes and required both `--apply` and `--allow-destructive`.

After reviewing the plan and confirming the GitHub integration tables were retired, the command was:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

This authorizes all destructive operations in the generated plan, so inspect the plan first every time.

## 7. Current limitations and cautions

- **Server defaults:** Server-default comparison is disabled in the current synchronizer to avoid a PostgreSQL JSON default comparison error. Changes to server defaults may not be detected automatically.
- **Model registration:** A model that is not imported into `Base.metadata` may not be detected.
- **Data migrations:** Schema synchronization changes structure; it does not automatically transform existing business data into a new format.
- **Production:** Do not use this development workflow as a substitute for reviewed, versioned production migrations.
- **Backups:** Back up important data before destructive operations.

## 8. Recommended routine

For every schema change:

```bash
# 1. Preview
python -m scripts.sync_dev_schema

# 2. Apply reviewed, non-destructive changes
python -m scripts.sync_dev_schema --apply
```

If the reviewed plan intentionally contains destructive changes:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

**Rule:** Update the SQLAlchemy models first, preview the plan, inspect it carefully, and only then apply it to the development database.

## 9. Reset a disposable development schema

The reset utility is separate from Alembic and the schema synchronizer. It drops and recreates all tables registered in SQLAlchemy model metadata and does not change Alembic revision history. This destroys data. Only run it against a disposable development database after verifying `DATABASE_URL`:

```bash
python -m scripts.reset_dev_schema --confirm
```

The command refuses to run without `--confirm` and refuses when `ENVIRONMENT=production`. Use Alembic revisions for versioned schema changes and `scripts.sync_dev_schema` for reviewed model-to-database synchronization; do not use reset to apply routine schema changes.
