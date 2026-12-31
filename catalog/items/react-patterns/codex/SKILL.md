---
name: react-patterns
description: Use when writing or reviewing React components and hooks, including state, effects, keys, forms and re-renders, in any React app. Do not use for Next.js server and client boundaries, caching or server actions (nextjs-arch), for browser flow testing (e2e-check) or for an accessibility pass (accessibility-check).
---
# React patterns

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is imported.
For server and client component boundaries, use nextjs-arch.

## 1. Read the version and conventions first

- Read the installed `react` version from the lock file or `node_modules`. APIs such as form
  actions exist only in newer majors.
- Look at neighboring components: state library, data fetching, form library, styling, tests.
  Follow them; do not introduce a second way of doing the same thing.
- React Native shares the state and effect rules below, but not DOM elements or DOM APIs.

## 2. Derive before you sync

- A value computable from props or state is computed during render, not copied into state by an
  effect. Store a selected id, not a second copy of the selected object.
- Logic caused by a user action belongs in the event handler, not in an effect that watches a flag.
- To reset a subtree when an identity changes, give it a `key` (`<Profile key={userId} />`)
  instead of clearing state in an effect.

## 3. When an effect is right

- Use one to synchronize with something outside React: subscriptions, timers, DOM APIs,
  third-party widgets, a request that must follow the current props.
- Return a cleanup that undoes the setup. Strict Mode runs setup, cleanup and setup again in
  development; fix the cleanup rather than guarding with a "ran once" ref.
- Fetching: a slow old response must not overwrite a newer one. Ignore it with a flag set in
  cleanup, or abort with `AbortController` and do not show the abort as an error.
- Prefer the project's data layer over hand-written fetch effects.
- Do not silence the hooks dependency lint; restructure so the dependencies are true.

## 4. State, keys, refs

- Keep state in the lowest component that needs it; lift it only to the common parent. Put
  server data in the data layer and shareable view state (filters, page) in the URL if the app
  does so. Context re-renders all its consumers when the value changes.
- Update from the previous value with the function form: `setCount(c => c + 1)`.
- List keys come from the data and stay stable. An index key breaks state on insert, delete or
  reorder; a random key remounts every render.
- Do not define a component inside another component; its state is lost on each render.
- Use a ref for values that do not affect the output (timer ids, DOM nodes). Anything shown on
  screen is state. Do not read or write `ref.current` during render.

## 5. Memoization

- Check the build config for React Compiler. If it is on, do not add `useMemo`, `useCallback` or
  `memo` by habit, and do not strip existing ones without testing.
- Otherwise measure first (React DevTools Profiler), then memoize the measured cost. Moving state
  down or passing `children` often removes the re-render without it.

## 6. Loading, errors, empty

- Each data view handles loading, error with a way to retry, empty and success. Do not show
  "empty" while still loading.
- Error boundaries catch render errors, not errors in event handlers or async callbacks; handle
  those where they happen.

## 7. Forms

- Follow the project's form library. Keep an input either controlled or uncontrolled.
- Block double submit while pending and keep the entered values when the request fails. A
  disabled button does not replace server-side protection against duplicates.
- With React 19 actions, `useFormStatus` reads the status only from a component rendered inside
  the `<form>`.

## 8. Test and report

- Test what a user sees and does, with the project's runner: query by role or label, act, assert
  the visible result. Do not assert internal state or hook calls. Ask before adding a library.
- Run type check, lint and the tests. Report changes, commands, results and what was not checked.
