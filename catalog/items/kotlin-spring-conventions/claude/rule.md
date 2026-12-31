---
paths: {{paths}}
---
# Kotlin and Spring

- Follow the existing layering, package layout, naming and error format before these rules.
- Controllers handle HTTP, services hold rules and transactions, repositories query. Entities
  never appear in request or response bodies.
- Inject with `private val` constructor properties.
- JPA entities are not `data class`es and must be open. Check the `allOpen` and `plugin.jpa`
  setup when adding an annotation or entity base class.
- On constructor properties write `@field:` for validation constraints, unless the build's Kotlin
  version or compiler flag already applies them to the field.
- Avoid `!!`. Use `?: throw` with the project's exception, or `requireNotNull` with a message.
- `@Transactional` is skipped on calls within the same class. By default only
  `RuntimeException` and `Error` roll back, so other exceptions commit.
- No `@Transactional` on `suspend` functions backed by JDBC or JPA, and no dispatcher switch
  inside a transaction.
- No `runBlocking` in request handling. Rethrow `CancellationException`; watch `runCatching`.
- Check new list queries for N+1. Do not page a collection fetch join.
- Boot 3 and later use `jakarta.*`, Boot 2.x uses `javax.*`.
