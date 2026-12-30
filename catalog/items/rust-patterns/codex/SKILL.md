---
name: rust-patterns
description: Use when writing or reviewing Rust library or application code, including API signatures, error types, async code, unsafe blocks or feature flags. Do not use for writing or running tests only (that is rust-testing), or for only fixing formatting.
---
# Rust patterns

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is used from here.

## 1. Check edition and MSRV

- Read `Cargo.toml` (including workspace inheritance), `rust-toolchain.toml`, `clippy.toml` and
  CI. Note `edition`, `rust-version` and whether the crate is a library, a binary or both.
- Do not use language or std features newer than the MSRV. A local build on a newer toolchain
  does not prove it. If the MSRV toolchain is installed, `cargo +<version> check`; otherwise say
  it was not verified.
- Do not raise the edition, MSRV or a dependency version without approval.

## 2. Ownership at API boundaries

- Take `&str`, `&[T]` or `&Path` when the function only reads. Take the owned value when it
  stores it, so the caller can move instead of the function cloning.
- A `.clone()` added to silence the borrow checker needs a reason. First try narrowing the
  borrow, borrowing separate fields, `std::mem::take`, or returning an owned result. A cheap
  `Arc` clone is fine.
- Do not add lifetime parameters to a struct to avoid one cheap allocation.
- Changing a public signature, trait or enum is a breaking change in a library. Flag it.

## 3. Errors and panics

- Libraries expose a typed error that callers can match, preserving the `source` chain.
  Applications may use an erased error with added context. Follow the crates already in use.
- Do not return `Result<_, String>`, and do not discard errors with `let _ =` or `.ok()` without
  a comment saying why loss is acceptable.
- No `unwrap` or `expect` on input, I/O or anything that can fail at run time. Allowed: tests,
  and invariants proven locally, written as `expect("why this cannot fail")`.
- Also look for hidden panics: slice indexing and slicing `str` by byte offset, integer division
  by zero, and arithmetic overflow (wraps silently in release unless checks are on). Use `get`,
  `checked_*` or `try_from` instead of `as` where values are untrusted.

## 4. Types and abstraction

- Use enums for states instead of several booleans or `Option` fields that must agree.
- Use newtypes for ids and units that must not be swapped, and validate in the constructor.
- In your own enums, avoid `_` arms so that a new variant causes a compile error.
- Use generics for static dispatch and `dyn Trait` for mixed collections or to keep types out of
  signatures. Generic methods and `async fn` usually stop a trait from being used as `dyn`.
- Prefer iterator chains when they read clearly. Collect fallible items into
  `Result<Vec<_>, _>`, and do not collect only to iterate again.

## 5. Async

- Do not hold a `std::sync` lock guard or a `RefCell` borrow across `.await`. An async mutex may
  be held across it, but check for deadlock and lost throughput.
- No blocking file, network, sleep or long CPU work on runtime threads. Use async APIs or the
  runtime's blocking pool. A started blocking task cannot be aborted.
- A future can be dropped at any `.await` (`select!`, timeouts, client disconnect). Check what is
  left half done. In Tokio, `write_all`, `read_exact` and `read_line` are not safe to restart in
  a `select!` loop; check each API's cancel safety note.
- Dropping a Tokio `JoinHandle` detaches the task and its error or panic goes unobserved.
- Prefer bounded channels and bounded concurrency over unlimited spawning.

## 6. Unsafe and features

- Add `unsafe` only when safe code cannot do it, and say why. Every block gets a `// SAFETY:`
  comment naming the invariants and why they hold here; every `unsafe fn` gets a `# Safety` doc.
  Run Miri if the project already uses it.
- In edition 2024, `std::env::set_var` and `remove_var` are unsafe because of other threads.
- Cargo features must be additive. Gate optional dependencies, and build the combinations the
  project supports (`--no-default-features`, then each feature).

## 7. Finish

Run the commands CI runs. Otherwise `cargo fmt --check` and
`cargo clippy --all-targets -- -D warnings`, with the project's config and features
(`--all-features` only if the features are compatible). Do not add `#[allow]` to pass without a
reason comment. Report commands run, results, and what was not checked. Ask before adding a crate.
