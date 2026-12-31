---
name: java-spring-arch
description: Use when adding or reviewing Java Spring code such as controllers, services, repositories, JPA entities, transactions or Spring tests. Do not use for Kotlin sources (that is kotlin-spring-arch), for build script changes only, or for non-Spring Java libraries.
---
# Java Spring architecture

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is called from here.

## 1. Follow the project first

- Read the build file for the Spring Boot and Java versions. Boot 2.x uses `javax.*` imports,
  Boot 3 and later use `jakarta.*`. Never mix them, and check which APIs the version has.
- Open two or three existing features and copy their layering, package layout (by layer or by
  feature), DTO naming, error format and mapping tool. A hexagonal or modular project keeps its
  ports and module boundaries even where the defaults below differ.

## 2. Layer duties

- Controller: HTTP only. Binding, validation, authorization annotations, status codes.
- Service: business rules and the transaction boundary.
- Repository: queries. No business decisions.
- Never serialize or bind entities in request or response bodies. It exposes columns, allows
  mass assignment and triggers lazy loads. Map to DTOs inside the transaction.
- Inject through the constructor into `final` fields. With Lombok, `@Qualifier` on a field is
  copied to the constructor only if `lombok.config` says so.

## 3. Transactions

- `@Transactional` works through a proxy. A call from another method of the same class is not
  intercepted, so its propagation and `readOnly` settings are ignored. Private and final methods
  are not intercepted either. Move the method to another bean or use `TransactionTemplate`.
- By default only `RuntimeException` and `Error` roll back. A checked exception commits unless
  `rollbackFor` or a project-wide setting says otherwise.
- Catching an exception from a joined (`REQUIRED`) inner method does not save the transaction.
  It is already rollback-only and commit throws `UnexpectedRollbackException`.
- `readOnly = true` with Hibernate skips the automatic flush, so changes to managed entities are
  silently not written. Use it on query methods only.
- `REQUIRES_NEW` holds a second connection. Under load this can exhaust the pool.
- Keep remote calls and slow work outside transactions. Send messages or events after commit
  (`@TransactionalEventListener`); a database write there needs a new transaction.

## 4. JPA loading

- Check `spring.jpa.open-in-view`. Unset means enabled, which hides lazy loads in controllers
  and serialization. Do not switch it off as a side effect: propose it, since endpoints that rely
  on it will throw `LazyInitializationException`.
- For each list query, find associations touched in the loop or the mapper. That is N+1. Choose:
  fetch join or `@EntityGraph` for to-one; `@BatchSize` or
  `hibernate.default_batch_fetch_size` for collections.
- A collection fetch join with paging loads all rows and pages in memory (Hibernate logs a
  warning). Page the root ids first, then fetch. Joining two `List` collections fails with
  `MultipleBagFetchException`; changing them to `Set` still multiplies rows.
- `@ManyToOne` and `@OneToOne` are eager unless declared lazy.
- `@Modifying` bulk queries bypass the persistence context and entity callbacks. Clear or flush
  as needed.
- Lombok `@Data` on entities makes `equals`, `hashCode` and `toString` load associations.
- Confirm query count from SQL logs or a test assertion, not by reading the code.

## 5. Web boundary

- Constraints run only if a validator is on the classpath and the argument has `@Valid` or
  `@Validated`. Nested objects and collection elements need their own `@Valid`.
- Constraints directly on method parameters raise a different exception from body validation:
  `HandlerMethodValidationException` (Spring 6.1 and later) or, with class-level `@Validated`,
  `ConstraintViolationException`. Handle what this code can throw.
- Put error mapping in the project's `@RestControllerAdvice`. Do not return stack traces or SQL
  messages to clients.
- Group related settings in a validated `@ConfigurationProperties` type instead of scattered
  `@Value`. Never put secrets in committed property files.

## 6. Tests

- Use the narrowest test that proves the behavior: plain unit test for service rules,
  `@WebMvcTest` for HTTP mapping and validation, `@DataJpaTest` for queries, `@SpringBootTest`
  only for wiring across layers.
- `@DataJpaTest` may swap in an embedded database. If queries are database specific, use the
  project's real-database setup (often Testcontainers).
- A `@Transactional` test rolls back and keeps the session open, so it can hide lazy loading
  failures and never runs after-commit listeners. Flush and clear before asserting on reads.
- Bean mocking is `@MockitoBean` from Boot 3.4; `@MockBean` is removed in Boot 4, where test
  slice packages also moved. Match the locked version.

## 7. Report

State what changed, the tests you ran and their result, and what you did not check (for example
query counts or behavior against the real database). Ask before adding a dependency, changing a
schema or migration, or changing a global JPA or transaction setting.
