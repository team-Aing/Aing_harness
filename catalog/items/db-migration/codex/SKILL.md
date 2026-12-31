---
name: db-migration
description: Use when a task changes a database schema or moves existing data, such as adding, renaming or dropping columns, indexes or constraints, or fixing a failed migration. Do not use for query tuning or application code that leaves the schema and stored data unchanged.
---
# Database migration

Scope: {{scope}}. Change code and migrations only inside this scope. Read elsewhere when it is
needed, and report other code that uses the tables you change.

## 1. Find out how migrations work here

- The tool and its commands (Alembic, Django, Prisma, TypeORM, Drizzle or another), its config,
  and the latest few migrations. Check that there is a single head or an unbroken history.
- The database engine and version, from compose files, CI and deployment config.
- When deployment applies migrations (before, during or after the new code starts), and whether
  old and new instances run at the same time.
- The size and write traffic of affected tables. Ask if the repository does not show them.
- Every reader and writer of what changes: services, jobs, views, raw SQL and reports.

## 2. Generate, then read the SQL

Create the migration with the project's tool. Then read the SQL it will run, for example with
`alembic upgrade <from>:<to> --sql`, `manage.py sqlmigrate` or `prisma migrate dev --create-only`.

Generators guess. A rename can come out as drop and add, which loses the data. Alembic
autogenerate does this for table and column renames. Fix the migration by hand, and look for
missing defaults, constraints and data steps.

`prisma migrate dev` can offer to reset the database when history or schema has drifted. Never
accept a reset without approval.

## 3. Classify each statement

- **Safe:** brief lock, old code keeps working, such as adding a nullable column.
- **Locking:** scans or rewrites a table, or blocks writes while it runs, such as many type
  changes, a plain index build or validating a constraint in place.
- **Destructive:** loses data or breaks running code: drop, rename, narrowing a type.

Check the documentation for this engine and version instead of assuming.

## 4. Change in stages

For anything locking or destructive on a live system, use separate deployable steps:

1. **Expand:** add the new column, table or index. Old code must still work.
2. **Write both:** deploy code that keeps old and new data in step.
3. **Backfill:** update in bounded batches by key, commit each batch, make it safe to rerun.
4. **Switch:** move reads to the new shape and compare counts or samples first.
5. **Contract:** remove the old shape in a later release, after nothing uses it.

## 5. PostgreSQL

- Set a short `lock_timeout` for schema statements. A statement waiting for a lock can make
  later queries queue behind it. Retry after a timeout.
- `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block. Turn the transaction off
  the tool's way (Alembic `autocommit_block()`, Django `atomic = False`; TypeORM needs
  `transaction = false` and the `each` or `none` mode). A failed build leaves an invalid index:
  drop it before retrying. It is not supported directly on a partitioned table.
- To add `NOT NULL` to a large table: add `CHECK (col IS NOT NULL) NOT VALID`, commit, run
  `VALIDATE CONSTRAINT` separately, then `SET NOT NULL` (version 12 and later skips the scan),
  then drop the check.
- Add foreign keys as `NOT VALID` too, and validate them in a later transaction.

## 6. Test on a disposable database

Use a local or throwaway database of the same engine and major version, with rows that include
nulls, duplicates, long values and orphans as the real data might.

1. Upgrade from the previous revision.
2. Downgrade. If the tool has no down migrations, write the reverse SQL and run that.
3. Upgrade again, then run the tests and check row counts and values.

If a step cannot be undone, say so and describe the recovery, such as restoring a backup.

Never run a migration, backfill or SQL against a shared or production database without the
user's explicit approval. Check which database the configuration points to before every run.

## 7. Write up

In the PR or report: what changes and why, the SQL or how to print it, the class of each step
and expected locks, the deployment order, what was tested and with which rows, how to roll
back, and the later cleanup step. State anything not run.
