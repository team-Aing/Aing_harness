---
paths:
  - "**/migrations/**"
  - "**/migrate/**"
  - "**/db/**"
  - "**/alembic/**"
  - "**/*.sql"
  - "**/*.prisma"
  - "**/models.py"
  - "**/entity/**"
  - "**/entities/**"
  - "**/*.entity.ts"
---
# Database changes

- Find the project's migration tool and commands first, and create migrations with it.
- Never edit a migration that is merged or may have been applied elsewhere. Add a new one.
- Keep schema changes, data backfills and destructive steps in separate migrations.
- Give each migration a tested way back. If it cannot be undone (dropped data), say so.
- While old and new code run together, expand first, then switch code, then remove. A rename or
  drop in one step breaks the running version.
- Read the generated SQL. Autogeneration can turn a rename into drop and add.
- For large or busy tables, check what the statement locks or rewrites on this database and
  version: adding indexes, constraints, `NOT NULL`, or changing a type. Use the online form
  where one exists, and note when it cannot run inside a transaction.
- Backfill in bounded batches that commit separately and can be resumed.
- Put writes that must succeed together in one transaction. Do not hold it open across network
  calls.
- Do not query inside a loop over rows. Join, batch or eager-load, and check the emitted queries.
- Pass values as query parameters, never by building strings. Allow-list dynamic identifiers.
- Never run migrations, writes or ad hoc SQL against production. Before applying anything, check
  which database the current configuration points to, and ask if it is not clearly local or test.
