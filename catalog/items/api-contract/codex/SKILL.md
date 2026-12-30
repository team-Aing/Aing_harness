---
name: api-contract
description: Use when server schemas and frontend types may disagree, after changing an endpoint, a DTO or a client API call, or when a field arrives missing or wrong. Do not use to design a new API from scratch, to verify browser flows (e2e-check) or for a single-side refactor.
---
# API contract check

Compare what the server really sends and accepts with what the frontend assumes. Read both sides
before changing either.

## 1. Find both sides

- Server: routes, router prefixes and global prefix, request and response models, serializer
  settings, auth, error handlers.
- Client: API client, base URL and proxy or rewrite rules, fetch hooks, TypeScript types, runtime
  validators, mocks and fixtures.
- An existing source of truth: OpenAPI document, GraphQL schema, shared types package, RPC router
  or code generator. Find how it is generated and whether the committed output is current.

With several services or apps, list which client calls which server. State the endpoints in scope.

## 2. Prefer generated evidence

- If there is a generator, run the project's script into a temporary location or a clean tree and
  diff. Do not hand-edit generated files.
- A schema can still differ from reality: custom serializers, raw responses and untyped handlers.
  Check the handler for those endpoints.
- A passing type check proves nothing where the client casts (`as User`, `any`, unchecked
  `response.json()`).

## 3. Compare each endpoint

- Method, path, trailing slash, path and query parameter names, array query encoding.
- Request content type: JSON, form data or multipart.
- Field names and casing after aliases, naming strategies and client-side converters.
- Required, optional and nullable separately: a missing key, `null` and an empty value differ.
  Check partial updates for how each is read.
- Enums: exact strings or numbers, and what the UI does with a new value.
- Dates and times: format, time zone or offset. JavaScript reads an offset-less date-time as
  local and a date-only string as UTC.
- Numbers: decimals often arrive as strings; integers above 2^53 lose precision.
- Success status codes and empty bodies (204), which break `response.json()`.
- Errors: body shape for validation, auth, not found and server errors, and whether the client
  reads that shape. `fetch` does not reject on 4xx or 5xx.
- Pagination, sorting and filtering: names, page base (0 or 1), cursor and total fields.
- Auth transport: header or cookie, CSRF token, credentials mode, CORS.
- Streaming and file endpoints: content type and framing.

## 4. Confirm with real responses

When a local server can run safely, call the endpoints in question and compare the raw JSON with
the client type, including one error case and one row with empty optional fields. Do not send
writes to shared or production systems.

## 5. Report

A table with one row per mismatch:

- endpoint and field
- server says (`path:line`)
- client expects (`path:line`)
- effect at run time: broken now, breaks on some data, or type-only
- suggested side to change

List the endpoints that matched and those not checked.

## 6. Fix

Ask the user which side changes; changing the server can break other consumers such as mobile apps
or external callers. Then edit the source of truth, regenerate, update mocks and tests, and run
both sides' type checks and tests. For a breaking change, propose a compatible step first.
