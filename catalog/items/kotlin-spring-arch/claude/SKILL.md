---
name: kotlin-spring-arch
description: Use when adding or reviewing Kotlin Spring code such as controllers, services, JPA entities, request DTOs, coroutines or transactions. Do not use for Java sources (that is java-spring-arch), for only fixing failing tests (kotlin-test-fixer), or for Kotlin without Spring.
---
# Kotlin Spring architecture

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is called from here.

## 1. Read the build first

- Note the versions of Kotlin, Spring Boot, the JDK and Hibernate. Boot 2.x uses `javax.*`,
  Boot 3 and later use `jakarta.*`.
- List the compiler plugins and `freeCompilerArgs`. Follow the layering, package layout and
  mapping style of existing features.

## 2. Compiler plugins

- Kotlin classes and members are final by default. `kotlin("plugin.spring")` opens classes with
  Spring annotations such as `@Component` and `@Transactional`. Without it, class proxies fail at
  startup, or a final method is silently not intercepted.
- JPA needs a no-arg constructor (`kotlin("plugin.jpa")`) and open classes for lazy proxies.
  Depending on the Kotlin version, the JPA plugin may open nothing. Check for an `allOpen`
  block with `jakarta.persistence.Entity`, `MappedSuperclass` and `Embeddable`, or confirm with
  `javap` on a built entity that it is not `final`. Final entities quietly lose lazy to-one loading.

## 3. Entities

- Do not use `data class`. Generated `equals`, `hashCode` and `toString` include mutable fields
  and lazy associations, and `copy()` duplicates the identifier.
- Base equality on a stable identifier that handles unsaved entities and proxies, or follow the
  project's base class.
- A generated id is usually `val id: Long? = null`. With application-assigned ids, check how the
  project tells new from existing, or `save` issues a select and merge.
- Expose `val` or `private set` state and change it through methods, if the project does so.

## 4. Request and response types

- Never put entities in request or response bodies. Map with the project's tool, commonly
  extension functions such as `Order.toResponse()`, called inside the transaction.
- Jackson needs `jackson-module-kotlin` (`com.fasterxml.jackson.module` for Jackson 2,
  `tools.jackson.module` for Jackson 3, the default in Boot 4).
- A null, or a missing value with no default, for a non-null property fails during
  deserialization, before `@NotNull` runs. Make sure the error handler turns that into the
  project's 400 response. Use a nullable type with `@field:NotNull` when a field-level validation
  message is required.
- A missing non-null `Int` or `Boolean` may become `0` or `false`; check the Jackson setting
  `FAIL_ON_NULL_FOR_PRIMITIVES`. Null elements inside a `List<String>` are not rejected unless
  strict null checks are enabled in the Kotlin module.

## 5. Annotation targets

On a constructor property, an annotation without a target can land on the parameter only.
Before Kotlin 2.2, and by default in 2.2 and 2.3, `@NotBlank val name: String` does that and
the bean validator ignores it. Kotlin 2.4 (or `-Xannotation-default-target=param-property`)
also applies it to the field. Write `@field:NotBlank` (and `@field:Valid` for nested objects)
unless the whole project relies on the newer rule. Test one invalid request to prove it.

## 6. Transactions and coroutines

- Kotlin has no checked exceptions, but Spring still rolls back only on `RuntimeException` and
  `Error` by default. Throwing an `Exception` subclass or `IOException` commits.
- Calls within the same class skip the proxy, including from a lambda in that class.
- JDBC and JPA transactions are bound to a thread. Do not put `@Transactional` on a `suspend`
  function backed by them, and do not switch dispatcher or launch children inside a transaction.
  Use a plain transactional function and call it from `withContext(Dispatchers.IO)`.
- `suspend` transactions need a reactive transaction manager (R2DBC, reactive Mongo).
- Blocking calls on the event loop of WebFlux stall unrelated requests. `runBlocking` in request
  handling is a finding. So is catching `Exception` around a suspend call and swallowing
  `CancellationException`, including with `runCatching`.

## 7. Layering and queries

- Controller handles HTTP and validation, service holds rules and the transaction, repository
  only queries. Use constructor properties (`private val`) for injection, not `lateinit` fields.
- Check each list path for N+1: fetch join or `@EntityGraph` for to-one, batch fetching for
  collections, never a collection fetch join with paging.
- `spring.jpa.open-in-view` is on when unset and hides lazy loads. Propose changes, do not slip
  them in.
- `@ConfigurationProperties` on a `data class` with `val` properties binds by constructor; it
  must be registered or scanned. Boot 2.x also needs `@ConstructorBinding`.

## 8. Report

State what changed, the build and test commands you ran with results, and what you did not check.
Ask before adding dependencies or compiler plugins, or changing schemas or global settings.
