---
name: e2e-check
description: Use when verifying that main user flows work in a real browser after UI or API changes, or when writing or fixing Playwright or Cypress tests. Do not use for unit or component tests, for API type mismatches alone (api-contract) or against production systems or real accounts.
---
# End-to-end check

Scope: {{scope}}. Verify flows of the app in this scope. Start other services only as it needs them.

## 1. Choose the tool and the flows

- Use the project's runner and config (`playwright.config.*`, `cypress.config.*`) and follow the
  existing tests, page objects and login helpers.
- With no runner, use a browser tool available to you. With neither, say the flows are unverified.
  Ask before adding a runner or downloading browsers.
- Write down each flow as steps plus the observable result: the flows touched by the change and
  the ones the user relies on most (sign in, create, edit, delete, pay in test mode).

## 2. Start the app safely

- Start it the way the README, scripts or runner config say (`webServer`, for instance). Prefer
  a production build when behavior differs from development.
- Check what the env files point at before any action. Stop and ask if the database, payment,
  mail or API target may be production or shared.
- Never use real accounts or real personal data. Create test data through the project's seed or
  fixtures, with unique names so runs do not collide, and remove only what you created.
- A server already on the port may run old code or another branch. Confirm what you are testing.
- Note which processes you start, and stop them afterwards.

## 3. Drive the flows

- Select by role and accessible name, label or the project's test ids, not by CSS structure,
  generated class names or position.
- Wait for a condition: visible text, URL, enabled button, finished response. No fixed sleeps.
  Register a response wait before the action that triggers it.
- In Playwright use web-first assertions (`await expect(locator).toBeVisible()`); a one-time
  `isVisible()` does not wait.
- Assert the outcome, not only a success toast: reload and check that the data persisted.
- Keep tests independent. Reuse saved login state only for flows that are not about login.

## 4. What to watch

- Console errors, uncaught exceptions and hydration warnings.
- Failed or unexpected requests (4xx, 5xx, duplicates from double submit).
- Loading, empty, validation-error and server-error states.
- Signed out and wrong-user access to a protected URL entered directly.
- Back button and direct reload on a deep link.
- A narrow viewport, around 375 px: no horizontal scroll, controls reachable.
- Keyboard: the main action can be reached and triggered without a mouse.

## 5. Failures

Read the trace, screenshot or video before changing anything. Decide whether the app, the test or
the environment is wrong. Do not raise timeouts, add retries, force clicks or delete assertions to
get a pass. Report an app bug with steps to reproduce; fix it only if that is part of the task.

## 6. Report

For each flow: pass, fail or not run, with evidence (test output, screenshot or trace path, the
console or network error). State the URL, build mode, data used and viewports. Check that evidence
files hold no tokens or personal data and are not committed.
