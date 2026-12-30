---
name: api-design
description: Use when adding, changing, deprecating or reviewing the contract of an HTTP endpoint - path, method, status, request or response shape, pagination. Do not use to write guides or reference prose about an API (that is documentation work), for internal function signatures, or for bugs that leave the contract unchanged.
---
# API design

## 1. Learn this API's conventions

Read several neighboring routes, the shared error handler, the auth layer, the OpenAPI file or how
it is generated, and known callers. Note naming and plurals, casing, id format, time format,
success wrapper, error shape, pagination, versioning. Follow them even where you would choose
differently. Point out inconsistencies instead of adding a third style.

## 2. Write the contract first

For each endpoint, before the code:

- Method and path. Resources are nouns; model an action as a state change or sub-resource the way
  existing routes do. Check that a new static path is not captured by a `/{id}` route.
- Who may call it, and on which objects. Reuse the project's choice between 403 and 404 for
  objects the caller may not see.
- Request fields: type, required, limits, default. In partial updates, define omitted and `null`
  separately. Reject or ignore unknown fields as the rest of the API does.
- Success status (201 with the new resource's location, 202 for accepted work, 204 with no body)
  and response fields. Do not return the stored record as is; list the fields.
- Errors in the existing shape with stable codes: validation, 401, 403, 404, 409, 429 as they
  apply. Never 200 with an error inside, and no stack traces or SQL in messages.

## 3. Lists and retries

- Every list has a default and maximum page size. Sort on a stable key with a unique tiebreaker.
  Prefer the existing pagination; offsets skip or repeat rows while data changes.
- `GET`, `PUT` and `DELETE` must be safe to repeat. For a `POST` that creates or charges, decide
  how a retry is deduplicated: a unique constraint or an idempotency key scoped to the caller,
  stored with a request fingerprint, and safe under two concurrent requests.

## 4. Compatibility

These break callers: removing or renaming a field, changing type, format or nullability, a new
required input, tighter validation, a changed default, status or error code, and often a new enum
value in a response. Search this repository for callers. If callers outside it may exist, ask the
user before breaking them, and offer an additive change or a new version with deprecation.

## 5. Update and verify

- Update the OpenAPI source of truth. If generated, change the annotations or models and
  regenerate; do not edit the output. Regenerate clients the way the project does.
- Diff the generated spec and check that only the intended operations changed.
- Test success, each error status, another user's object, page boundaries and a repeated request.

## 6. Report

The endpoints and their contract changes, any breaking change and who it affects, the tests run,
and what was not verified.
