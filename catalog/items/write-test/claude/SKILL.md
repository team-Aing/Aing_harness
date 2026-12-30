---
name: write-test
description: Use when adding tests to existing code that lacks them, or raising coverage of a module or a risky path. Do not use when building a feature or fixing a bug test-first (tdd), only running tests (test), or assessing existing tests (test-quality).
---
# Write tests for existing code

## 1. Find the runner and conventions

Read the test config, CI command and two or three nearby tests. Follow their location, naming,
fixtures, factories, assertion style and way of faking I/O. Run them once to see that they work.
If there is no test setup, propose a runner and wait for approval before adding dependencies.

## 2. Pick behaviors

Read the code and its callers, then list cases as "given, when, then" before writing:

- the normal path the callers depend on
- boundaries: empty, one, many, limit and limit plus one, zero, negative
- invalid input and each distinct error the code raises
- dependency failure, timeout and partial success
- repeated or out-of-order calls, and time zones or encodings where the code touches them

Put money, permissions, data loss and recent bug fixes first. Do not chase a coverage number with
trivial accessors.

## 3. Write

- Test through the public interface: return values, stored state, emitted requests.
- Fake only what is slow, nondeterministic or external. Do not mock the unit under test or the
  logic you are trying to check.
- Derive expected values from the requirement or a hand calculation. Never paste in whatever the
  code currently returns without judging it, or recompute it with the same formula.
- One behavior per test, with a name that states it.
- Control the clock, randomness, environment and temporary files. No sleeps, no order dependence.
- Prefer no production change. If code cannot be tested without one, propose the smallest seam.

## 4. When the code looks wrong

A test that reveals a likely bug is a finding. Do not fix the code silently or assert the wrong
behavior as correct. Show the case and ask whether to fix it, or to mark the test as an expected
failure in the project's way.

## 5. Prove each test can fail

For each new test or group, break the behavior on purpose (invert a condition, change a returned
value), run it, and see it fail on the assertion, not on an import or setup error. Undo that edit
by hand, not with `git checkout`, which would also discard uncommitted work. Then confirm with
`git diff` that only the intended files changed.

## 6. Run and report

Run the new tests repeatedly and in the full suite to catch leaked state. Report the behaviors now
covered, the ones deliberately left out and why, suspected bugs, and the commands with results.
