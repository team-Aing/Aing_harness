---
name: tdd
description: Use when building a new behavior or fixing a bug and the test should come first, in red-green-refactor slices. Do not use to backfill tests for code that already works (write-test), to just run tests (test), to review test strength (test-quality), or for throwaway spikes and config-only edits.
---
# Test-driven development

## 1. Prepare

- Read the test config, CI command and nearby tests, and follow their conventions.
- Run the relevant tests to get a green baseline. Record failures that are already there.
- Write a list of behaviors, smallest first. Ask about any expected result the request does not
  settle; do not decide it inside a test.
- For a bug, the first item reproduces it.

## 2. One slice at a time

Red:

1. Write one test for one behavior through the interface the caller will use.
2. Run it and read the failure. It must fail because the behavior is missing: an assertion or the
   expected error. A typo, import error or broken fixture does not count. For a new symbol, add an
   empty stub so the assertion is reached.
3. If it passes immediately, find out why before going on: the behavior exists, or the test
   checks nothing.

Green:

4. Write the least code that makes it pass. Faking a constant is fine only if the next test forces
   the real logic.
5. Run that test and its neighbors.

Refactor:

6. Only when green, remove duplication and improve names in code and tests. Change no behavior.
   Run again.

Then take the next item. Add newly noticed cases to the list instead of coding them now.

## 3. Traps

- Writing all the tests, then all the code. Each test should learn from the previous slice.
- Writing production code that no failing test asked for.
- Editing a test to match the output. Change an expectation only when the requirement says it was
  wrong, and say so.
- Mocking your own internals, which pins the design and survives real bugs.
- A slice that takes long to go green is too big. Back out your own uncommitted slice and split it.
- A bug test so narrow that only the reported input is fixed. Add the neighboring boundary.

## 4. Finish

Run the full suite, type check and lint as CI does. For a bug, confirm the original reproduction
outside the test too, when possible. Commit only if the user asked for commits.

## 5. Report

The behaviors built with their tests, evidence that each failed first (the failure message), the
final run results, and behaviors still on the list or not tested.
