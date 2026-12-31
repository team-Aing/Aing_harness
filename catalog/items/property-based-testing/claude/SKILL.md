---
name: property-based-testing
description: Use when testing parsers, serializers, encoders, normalizers, comparators, state machines or other code with invariants over many inputs, or when asked for property tests or fuzz-like coverage. Do not use for a few fixed business examples, UI flows, or calls to slow external services.
---
# Property-based testing

## 1. Library

Use what the project has. Otherwise propose one and ask before adding it: Hypothesis (Python),
fast-check (JavaScript, TypeScript), proptest (Rust), jqwik or Kotest property (JVM). Check the
locked version before using an API, and follow the existing test layout.

## 2. Find properties

State each as a sentence about all valid inputs, taken from the contract:

- Round trip: `decode(encode(x)) == x`. The reverse usually holds only for canonical input.
- Idempotence: `normalize(normalize(x)) == normalize(x)`.
- Invariants: length, sum, ordering, membership or balance is preserved.
- Oracle: agrees with a slow obvious version, the old implementation or a reference library.
- Metamorphic: a known input change gives a known output change.
- Robustness: arbitrary input yields a value or the documented error, never a crash or hang.
- State: random operation sequences match a simple model (use the library's stateful support).

Do not reimplement the code under test as the property. "Does not crash" alone is weak.

## 3. Build generators

- Generate valid values by construction. Heavy `filter` or `assume` discards most cases and can
  silently narrow what is tested.
- Keep the edges: empty, huge, duplicates, Unicode beyond the BMP, combining marks, NaN, infinity,
  signed zero, integer limits, deep nesting. Exclude one only when the contract does, and say so.
- Decide what equality means for NaN, floats, ordering and time zones before asserting.
- Compose from the library's generators so shrinking keeps working. Do not draw from your own
  random source.
- Sample or collect statistics to check the distribution reaches the interesting branches.
- Reset mutable state per generated case, not only per test function. Await async properties.

## 4. Handle a failure

1. Read the shrunk counterexample and record the seed or replay data the runner prints.
2. Decide what is wrong: the code, the property or the generator. Do not narrow the generator
   just to get green.
3. Add the counterexample as an explicit example test so it runs every time.
4. Keep the library's failure store where its documentation says to commit it (proptest's
   `proptest-regressions` files). Do not rely on a local cache to remember a case in CI.

Do not fix a seed permanently; that stops exploration. Set the case count and time limit to fit the
CI budget, and raise the count for one local run.

## 5. Prove and report

Break the code on purpose, see the property fail, and restore it. Report each property, the case
count, counterexamples with seeds, input space left out, and what was not run.
