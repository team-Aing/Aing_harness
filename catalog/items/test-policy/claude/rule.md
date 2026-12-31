---
paths:
  - "**/test/**"
  - "**/tests/**"
  - "**/__tests__/**"
  - "**/test_*.py"
  - "**/*_test.py"
  - "**/conftest.py"
  - "**/*.{test,spec}.{js,jsx,ts,tsx,mjs,cjs}"
  - "**/*{Test,Tests,IT}.{java,kt}"
  - "**/*_test.go"
  - "**/*_spec.rb"
---
# Test policy

- Test behavior that can break: new behavior, each fixed bug, boundaries, error paths and
  permission checks. Assert outcomes through the public interface, not private calls.
- A bug fix needs a test that fails without the fix. Run it that way when you can.
- Never get to green by deleting or skipping a test, loosening an assertion, raising a tolerance,
  catching the failure, or updating a snapshot without reading the difference.
- If a test seems wrong or the intended behavior changed, show why and ask before changing what
  it expects, unless the request already states the new behavior.
- Do not special-case test inputs in production code.
- Do not sleep to wait. Await the event, poll a condition with a timeout, or control the clock.
- Unit tests make no real network calls. Follow the project's way of faking or isolating
  services, and keep integration tests where the project puts them.
- Keep data deterministic: fixed seeds, clock, time zone and order. No shared state between tests.
- Report skipped and failing tests, including ones that failed before your change.
