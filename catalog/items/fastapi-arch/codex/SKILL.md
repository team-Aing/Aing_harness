---
name: fastapi-arch
description: Use when adding or changing FastAPI routes, dependencies, request or response models, startup code, error handling or database access. Do not use for general Python style (that is python-patterns), writing pytest suites in general (python-testing) or non-FastAPI services.
---
# FastAPI architecture

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is imported.

## 1. Read the project first

- The dependency and lock files: FastAPI, Pydantic (v1 or v2), ORM and driver versions.
- The app factory or `FastAPI()` call, router registration, and one or two complete features.
- How sessions, the current user, settings and errors are already provided.

Follow the existing layout and layering. Add a service or repository layer only if the project
already has one or the user asks. Do not mix Pydantic v1 and v2 idioms (`Config`/`orm_mode`,
`@validator`, `.dict()` against `model_config`, `field_validator`, `model_dump()`).

## 2. Routes, dependencies, models

- Handlers parse input, call the logic and shape the output. Sessions, auth and shared lookups
  come from dependencies, not from globals or inline construction.
- Check ownership, not only login: fetching by id must also filter by the caller or tenant.
- Keep request and response models separate from ORM models where secrets or server-set fields
  exist. An input model must not let a client set `id`, `owner_id` or `is_admin`.
- Declare the response type (`response_model` or return annotation) so extra fields are filtered.
  Returning a `Response` object directly skips that filtering.
- Partial updates use `exclude_unset=True`, so omitted fields are not overwritten with defaults.
- Declare fixed paths such as `/users/me` before `/users/{user_id}`.
- A nullable field without a default is required in Pydantic v2 and optional in v1.

## 3. Async and blocking

- `def` handlers and dependencies run in a limited thread pool; `async def` ones run on the event
  loop. A blocking call in `async def` (sync DB session, `requests`, `time.sleep`, heavy CPU or
  file work) stalls every request.
- With a sync ORM, use `def`, or follow the project's way of offloading. Do not convert a route
  to `async def` without converting the I/O under it.
- With SQLAlchemy async, lazy loading on attribute access fails; load relations in the query.
  Check `expire_on_commit` before reading objects after commit.
- Do not share one session between concurrent tasks, such as inside `asyncio.gather`.

## 4. Transactions and background work

- Find who commits: dependency, service or handler. Keep that one owner, and make related writes
  one transaction.
- Code after `yield` in a dependency may run after the response is sent, depending on the FastAPI
  version and dependency scope. A commit there can fail after the client saw success.
- If a yield dependency catches an exception, roll back and re-raise it.
- `BackgroundTasks` run in the same process, with no retry or durability. Pass ids, not the
  request's session or ORM objects, and open a new session in the task. For work that must not
  be lost, use the project's queue.

## 5. Startup, errors, settings

- Create and close clients and pools the way the project does: a `lifespan` function, or lifespan
  dependencies in versions that have them. When `lifespan` is set, `on_event` startup
  and shutdown handlers do not run, so do not mix them.
- Use the project's exception classes and handlers and keep the error body shape that clients
  already parse. To cover router 404 and 405 too, handle Starlette's `HTTPException`.
- Do not return exception text or stack traces to clients.
- Read configuration through the existing settings object (in Pydantic v2, `BaseSettings` lives
  in `pydantic-settings`). Add new variables to the example env file, without real values.

## 6. Verify

- Run the project's tests, lint and type check with its own commands.
- Replace collaborators with `app.dependency_overrides`, keyed by the original function, and
  clear it after each test.
- `TestClient` runs `lifespan` only when used as `with TestClient(app)`. An async client over
  `ASGITransport` does not run it.
- Test the failure cases: 401, 403, another user's object, 404, 422 and a rollback path.
- If schemas changed, compare `app.openapi()` output and tell the user about breaking changes.

## 7. Report

State what changed, which commands ran with their results, and what was not checked. Ask before
adding a dependency, creating or applying a migration, or touching a shared database.
