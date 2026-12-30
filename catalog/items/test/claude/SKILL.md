---
name: test
description: Use when asked to run tests, check whether a change broke something, or explain a failing test or CI test job. Do not use to write new tests for existing code (write-test), to build a change test-first (tdd), or to judge how good the tests are (test-quality).
---
# Run tests

This skill runs and explains existing tests. It does not write or edit them. Ask before changing
code to fix what you find.

## 1. Find how tests run

Read CI workflows first, then the task runner, package scripts, test config and README. Note the
required services, environment variables, fixtures and separate suites (unit, integration, e2e,
type tests). Use the project's wrapper, not a bare runner that skips its setup.

## 2. Choose the scope

Start from `git status` and the diff against the base.

| Change | Run |
| --- | --- |
| One module's internals | Its tests, then tests of its importers |
| Shared code, public interface, types | All packages that depend on it |
| Dependencies, lock file, build or test config, fixtures | The full suite |
| Schema or migration | Integration tests and the migration on a disposable database |
| Docs or comments only | Usually nothing; doctests or docs builds if the project has them |

Search for usages, because tests can cover a module from far away. Before a merge, run what CI
runs. Ask before suites that are long, cost money, or can reach shared or production services;
check where the connection settings point.

## 3. Run

- Narrow first for fast feedback, then widen.
- Confirm the number of tests collected is plausible. Zero tests or all skipped is not a pass.
- Do not update snapshots or recorded responses to make a run pass.

## 4. Explain each failure

1. Read the first failure and its full trace. Later ones often cascade from setup.
2. Rerun that test alone. If it passes alone, suspect shared state or order; if it changes between
   identical runs, suspect time, randomness, concurrency or network. Report it as flaky with the
   pass count. A rerun that passes does not erase the failure.
3. Classify: the change broke behavior, the test expects the old behavior, the environment is
   wrong, or it already failed before. For the last, run it on the base revision in a separate
   worktree, leaving uncommitted work untouched.
4. Trace to the cause: the file and line, the value expected and the value produced, and why.
   "The assertion failed" is not a cause. Mark a cause you have not confirmed as a hypothesis.

For a CI-only failure, compare versions, OS, environment variables, parallelism and the exact
command before blaming flakiness.

## 5. Report

The commands, why that scope, passed, failed and skipped counts, each failure with its cause and
classification, and which suites were not run and what that leaves unchecked.
