---
name: rust-testing
description: Use when writing, running or debugging Rust unit, integration, documentation or async tests. Do not use for designing production APIs or error types (that is rust-patterns), or for benchmarks and load tests.
---
# Rust testing

Scope: {{scope}}. Add and change tests only inside this scope.

## 1. Read the setup

Read `Cargo.toml` (features, dev-dependencies, `[[test]]` entries), `.config/nextest.toml`, CI
and a few existing tests. Use the runner, features and helper libraries already there. Do not add
a test crate without approval.

## 2. Where a test goes

- Unit tests: `#[cfg(test)] mod tests` in the source file. They can reach private items.
- Integration tests: `tests/*.rs`. Each file is a separate crate that sees only the public API.
  A binary-only crate exposes nothing to import; test the binary as a process, or propose
  moving logic into a library target.
- Shared helpers: `tests/common/mod.rs`, used with `mod common;`. A `tests/common.rs` file
  becomes its own empty test binary.
- Doc tests: examples in `///` comments of library targets. Hide setup lines with `#`. Prefer
  `no_run` for examples needing network or hardware; `ignore` leaves them unchecked.

## 3. Writing

- A test may return `Result<(), E>` and use `?`. `#[should_panic]` cannot be combined with that;
  use it on a unit test with `expected = "part of the message"` so another panic does not pass.
- Assert on error variants with `matches!` or a `match`, not on `is_err()` alone.
- Table tests: loop over cases and put the case in the assertion message, so a failure names it.
  Use a parameterized-test crate only if present.
- Tests run in parallel threads. Do not rely on order or share fixed paths, ports, globals,
  environment variables or the current directory. Bind port 0.
- For files, use `tempfile` if present and keep the `TempDir` value alive until the end. Binding
  only `dir.path()` from a temporary deletes the directory at once.
- Async: use the runtime's test attribute, such as `#[tokio::test]`, which is single-threaded by
  default. Use `flavor = "multi_thread"` when the code needs it. Do not sleep to wait for work;
  await a signal, or pause time (needs Tokio's `test-util` feature).
- Snapshot and property tests only if the project has them. Read each snapshot diff before
  accepting it. Commit the failure seed files that property tests write, if the project does.

## 4. Running

- One crate in a workspace: `cargo test -p <crate>`.
- One integration file: `cargo test --test <file>`. Unit tests only: `--lib`.
- One test: `cargo test <path::to::test> -- --exact`. Output: add `--nocapture`.
- A filter that matches nothing still succeeds. Check the "running N tests" line is not zero.
- A failure that disappears with `-- --test-threads=1` points to shared state. Fix the state;
  do not leave the flag as the fix.
- `cargo test` stops after the first failing test binary. Use `--no-fail-fast` for the full list.

## 5. Features and nextest

- Code behind a feature is not compiled without it, so its tests silently do not run. Run each
  combination CI runs, plus `--no-default-features` when the crate supports it.
- Workspace-wide builds can unify features and hide a missing one. Also test with `-p <crate>`.
- If the project uses nextest: `cargo nextest run`, then `cargo test --doc` as well, because
  nextest does not run doc tests. It runs each test in its own process, so tests that rely on
  shared in-process state can behave differently under `cargo test`.
- If retries are configured, report tests that passed only on retry as flaky.

## 6. Verify and report

For a bug fix, see the new test fail for the expected reason before the fix, then pass. Do not
delete, `#[ignore]` or loosen a test to get a pass. Report the exact commands, the pass, fail and
ignored counts, and the features, targets or platforms not exercised.
