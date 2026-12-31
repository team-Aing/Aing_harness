---
name: nextjs-arch
description: Use when building or changing Next.js pages, layouts, server or client components, data fetching, caching, server actions or route handlers. Do not use for React apps without Next.js, for checking backend and frontend types (api-contract) or for browser flow testing (e2e-check).
---
# Next.js architecture

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is imported.

## 1. Find the version and router first

- Read the installed `next` and `react` versions from the lock file or `node_modules`.
- `app/` is the App Router, `pages/` the Pages Router (either may be under `src/`). Stay in the
  router of the feature; do not migrate without being asked.
- Read `next.config.*` for caching flags, output mode and ignored build errors.
- APIs and defaults change between majors. Check the docs for the installed version (bundled in
  `node_modules/next/dist/docs/` when present, else the versioned site). Do not rely on memory.

## 2. Server and client boundary

- App Router files are server components by default. Put `'use client'` on the smallest subtree
  that needs state, effects, event handlers or browser APIs.
- Everything a client file imports ships to the browser. To keep a part on the server, pass it in
  as `children` or another prop.
- Props from server to client must be serializable by React: no ordinary functions or class
  instances. Send only the fields needed, never a whole database row.
- Guard secret-reading modules with `import 'server-only'` if the project uses that package.

## 3. Data and caching

- Fetch in server components directly from the data layer; calling the app's own route handler
  from the server adds a hop and can fail at build time.
- Start independent requests in parallel to avoid waterfalls.
- Caching differs by major: 14 caches `fetch` by default, 15 does not, and newer versions add
  opt-in `use cache` behind configuration. State for each new read whether it is static, cached
  or per request, and what invalidates it after a write.
- Check the signatures of `revalidateTag` and related functions for the installed version.
- Never cache user-specific data under a key shared between users.
- From 15, `params`, `searchParams`, `cookies()` and `headers()` are async: await them, or use
  `use()` in client components.
- Pages Router: data comes from `getServerSideProps` or `getStaticProps` and must be JSON.

## 4. Server actions and route handlers

- A server action is a public endpoint. In every action, validate arguments and check the user
  and their right to that object. Hiding the button, a layout check or middleware is not enough.
- Layouts do not re-render on client navigation; check access where data is read.
- Return only what the UI needs. `redirect()` and `notFound()` work by throwing, so do not catch
  them in a broad `try`.
- The request interception file is `middleware` or, from 16, `proxy`. Follow the installed one.

## 5. Environment, metadata, states

- Only `NEXT_PUBLIC_` variables reach the browser, inlined at build time, and only when written
  literally. Never give a secret that prefix; check the `env` key in config too.
- Use `metadata` or `generateMetadata` (server components only) as the project does.
- Add `loading`, `error` and `not-found` files where the segment needs them. `error` is a client
  component and does not catch errors of the layout in its own segment.
- `useSearchParams` in a statically rendered route needs a `Suspense` boundary.

## 6. Hydration errors

Find the value that differs between server and first client render: `window` or storage checks,
current time, random values, locale or time zone formatting, or invalid HTML nesting. Fix the
cause. Do not silence it with `suppressHydrationWarning` or by disabling SSR for a whole tree.

## 7. Verify and report

- Run type check, lint and a production build with the project's scripts. Development mode hides
  prerender errors and caching behavior. Read the build's static/dynamic route table.
- For changed pages, run the production server and check direct load, client navigation, the
  console and the signed-out case.
- Report changes, commands, results and what was not checked. A build may call real services or
  need secrets; say so and ask first. Ask before adding dependencies or deploying.
