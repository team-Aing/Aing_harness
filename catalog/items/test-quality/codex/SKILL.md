---
name: test-quality
description: Use when asked whether existing tests can be trusted, would catch a regression, are too mocked or are flaky, or when reviewing tests in a diff. Do not use to add missing tests (write-test), build test-first (tdd), or just run tests and explain failures (test).
---
# Test quality

The question for every test is which real bug would make it fail. Report first; rewrite tests only
when asked.

## 1. Scope

Agree on the module or diff. Read the production code first and list what would hurt if it broke,
then read the tests, fixtures, shared mocks and test config. Run them as CI does and note skipped,
focused (`.only`) and quarantined tests.

## 2. Read for weak tests

- No assertion, or assertions only that nothing threw or a value is truthy or not null.
- Only checks that a mock was called, where the mock replaces the logic being tested.
- Expected values computed by copying the implementation.
- Private methods, call order or internal structure asserted, so a refactor breaks the test.
- Snapshots too large to review, or updated without review.
- Assertions that may never run: in a callback, a loop over an empty list, an un-awaited promise,
  or a `catch` block without a check that something was thrown.
- Error tests that accept any exception.
- Mocks that no longer match the real signature or response.
- Missing error paths, boundaries and permission cases for behavior listed in step 1.

## 3. Check for flakiness

Look for sleeps, real clock, time zone or locale, unseeded randomness, network, fixed ports, shared
files or database rows, and leaked globals. Run the tests several times, in random order and in
parallel if the runner supports it. State the counts.

## 4. Mutate by hand

Reading gives suspects; a mutation gives proof. Pick a few important behaviors.

1. Note `git status` and the diff so you can tell your edit from existing work.
2. Make one small plausible bug: flip a comparison, drop a condition or an authorization check,
   skip a write, return early, swallow an error.
3. Run the covering tests. All passing means the mutant survived.
4. Reverse exactly your edit before the next one. Do not use `git checkout` or `git stash`.
5. At the end, confirm the diff matches step 1.

Mutate only local code, and never run a mutant against shared services or real data, for example
a removed `WHERE` clause. Use a mutation tool only if the project already has one, or with approval.

## 5. Report

Per finding: test name and line, the bug it would miss (with the surviving mutation if tried), and
the fix. Rank by the damage of the missed bug. Coverage percentages alone are not a verdict. Say
which tests were only read, which behaviors were mutated, and that the working tree was restored.
