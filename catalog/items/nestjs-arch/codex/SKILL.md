---
name: nestjs-arch
description: Use when adding or changing NestJS modules, providers, controllers, DTOs, guards, pipes, interceptors, filters, configuration or transactions. Do not use for frontend code, Express or Fastify apps without NestJS, or lint and formatting setup.
---
# NestJS architecture

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is imported.

## 1. Read the project first

- `package.json` and lock file (Nest major, HTTP adapter, ORM, test runner), `nest-cli.json`,
  `tsconfig*.json`.
- `main.ts`, the root module and one complete feature module.
- Global pipes, guards, interceptors and filters already registered.

Follow the existing structure. Check APIs and route wildcard syntax against the installed major.

## 2. Modules and providers

- A provider used by another module is exported by its module, and that module is imported.
  Listing the same class in a second `providers` array creates a second instance.
- Interfaces do not exist at run time: inject them through a symbol or string token and `@Inject`.
- Do not use `import type` for classes that are injected or used as DTOs; the metadata is lost.
  Builds without decorator metadata (plain esbuild, tsx) break injection the same way.
- Request scope spreads to everything that depends on the provider and costs performance.
  Do not keep per-request data in a default (singleton) provider.
- Circular dependency: first move the shared logic into a third provider or use events.
  `forwardRef` is a last resort. Barrel files can also cause undefined injection tokens.

## 3. Input and output

- Find the `ValidationPipe` options. Without `whitelist`, unknown properties reach the service.
  Changing global options changes every endpoint, so ask first.
- DTOs are classes with validators. Nested objects need `@ValidateNested()` and `@Type()`. Arrays
  of primitives need `each: true` on the validator. A top-level array body needs `ParseArrayPipe`.
- Query and path values arrive as strings. Convert explicitly; implicit conversion turns the
  string `false` into `true`.
- TypeScript return types remove no fields. Map to a response DTO, or check that
  `ClassSerializerInterceptor` receives class instances, so passwords and internal columns stay in.
- `@Res()` bypasses response mapping by interceptors unless `passthrough: true` is set.

## 4. Request pipeline

- Order: middleware, guards, interceptors (before), pipes, handler, interceptors (after, reverse),
  and exception filters for whatever was thrown.
- Guards run before pipes, so a guard sees unvalidated, untransformed input.
- Global components that need injection are registered with `APP_GUARD`, `APP_PIPE`,
  `APP_INTERCEPTOR` or `APP_FILTER`, not `app.useGlobal...` in `main.ts`.
- Check authorization on the object, not only the role: filter by the current user or tenant.
- Throw the project's exceptions or `HttpException` types; keep the existing error body.

## 5. Configuration and transactions

- Read config through the project's config service and validate required values at startup.
  Values from the environment are strings.
- Inside a transaction every query uses the transaction handle (TypeORM's `manager`, Prisma's
  `tx`). An injected repository or client silently runs outside it.
- Send emails, events and queue jobs after commit.
- Shutdown hooks run on signals only after `app.enableShutdownHooks()`.

## 6. Verify

- Unit tests: `Test.createTestingModule` with the providers under test and fake collaborators
  (`useValue`, or the ORM's repository token).
- E2E tests: import the real module and apply the same global setup as `main.ts`; anything set
  only there is missing from the test app unless the test repeats it.
- Test invalid input, unknown fields, unauthenticated, another user's object and rollback.
- Run the project's build, lint and tests. A build or boot catches dependency injection errors
  that isolated unit tests miss.

## 7. Report

State what changed, commands and results, and what was not run. Ask before adding a dependency,
running a migration or changing global behavior.
