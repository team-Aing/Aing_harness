# Web Vertical Implementation Plan (M2, S1 items, M5, M6 web)

**Status:** Started on 2026-12-29 at the owner's request to finish through the React web app.

**Goal:** Sign in, pick a repository, review recommendations per directory, preview every file, and create one PR.

**Order:** The web app is built on the three S1 items first. The other 69 items (M3, M4) follow and only add files under `catalog/`. Still open afterwards: the S1 evaluation, deployment, and a run on three real repositories.

**Execution:** The main session owns the interfaces, integration, and review. Sonnet agents implement in parallel, each with its own directories. The interfaces are the `models.py` files and `apps/web/src/lib/types.ts`.

## Additions to the spec

The owner approved these on 2026-12-29. They are part of `spec.md` v4.

- `GET /me` returns the signed-in user.
- `item.yaml` gains `area` (for grouping) and, for hooks, `hook: {event, matcher}`.
- Hooks are registered directly in the settings file. A separate dispatcher adds a layer without a benefit so far.
- `packages/catalog` and `packages/github` are separate packages because the API and the M7 updater share them.
- The API uses the user's own GitHub App token for reads and writes. GitHub limits that token to what both the user and the App can reach. The App private key is only needed for M7.

## Platform formats (checked on 2026-12-29)

| Kind | Source in the item | Claude Code | Codex |
| --- | --- | --- | --- |
| skill | `claude/SKILL.md`, `codex/SKILL.md` | `.claude/skills/<id>/SKILL.md` | `.agents/skills/<id>/SKILL.md` |
| agent | `claude/agent.md`, `codex/agent.toml` | `.claude/agents/<id>.md` | `.codex/agents/<id>.toml` |
| rule | `claude/rule.md` | `.claude/rules/<id>.md` with `paths` | not shipped |
| hook | `hook.mjs` | `.claude/hooks/harness/<id>.mjs` and `.claude/settings.json` | `.codex/hooks/harness/<id>.mjs` and `.codex/hooks.json` |

Both platforms send `tool_name` and `tool_input.command` on stdin and block when the hook exits with code 2 and a reason on stderr. Both name the shell tool `Bash`.
Claude Code registration: `{"type": "command", "command": "node", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/harness/<id>.mjs"]}`.
Codex registration: `{"type": "command", "command": "node \"$(git rev-parse --show-toplevel)/.codex/hooks/harness/<id>.mjs\""}`. Codex users must trust new hooks with `/hooks`, and the PR body says so. The Codex form is not yet tested on Windows.

## Placeholders in item files

- `{{scope}}`: the selected units for a sentence, such as `` `ml`, `api` ``, or `the whole repository`.
- `{{paths}}`: a JSON list of globs for a rule's `paths`, such as `["ml/**"]`, or `["**"]` for the root.

Unit paths come from an untrusted repository. The PR engine accepts only paths made of letters, digits, spaces, and `._-/@+()`, and rejects everything else with `PlanError("invalid_unit", ...)`.

## Recommendation rules

- A `unit` item is checked against each unit. A `repo` item is checked the same way, but its `units` stays empty.
- Every requirement met with at least one `strong` evidence each: `strong`. Every requirement met but some only by `weak` evidence: `possible`. No requirements: `possible`, with every unit listed for a `unit` item.
- `units` lists matching units of the best level only. `evidence` lists the evidence that satisfied the requirements.
- Otherwise `not_applicable`, and `missing` names the requirements absent from the unit that misses the fewest. An unmet `any_stacks` group is one entry joined with `|`.

## Tasks

| Task | Owner | Directories |
| --- | --- | --- |
| A | Agent | `packages/pr_engine`, `tests/pr_engine` |
| B | Agent | `packages/catalog`, `packages/recommender`, `tests/catalog`, `tests/recommender` |
| C | Agent | `catalog/`, `tests/items` |
| D | Agent | `packages/github`, `apps/api`, `tests/github`, `tests/api`, `tests/demo` |
| E | Agent | `apps/web` |
| F | Main session | Integration, end-to-end check in a browser, review, documentation |

## Done when

- The full flow works in a browser against the demo server, including a conflict and a second run without changes.
- `uv run pytest`, ruff, and the web app's lint, type check, tests, and build pass.
- A fresh reviewer finds no open important issue.

## Deferred after review

- A repeated `POST /pr` opens a second PR. The server does not look for an open harness PR.
- A branch named `harness` in the target repository makes every PR fail with a generic error.
- A timeout while GitHub creates the branch can leave that branch behind.
- Dropping a platform is not reported in the preview or the PR body.
- Merging a hook rewrites the formatting of the whole settings file (line endings, tabs).
- Analysis makes one request per file. Very large monorepos can use up the hourly GitHub quota.
- An existing hook registration is never rewritten, so a later change to a matcher needs its own migration.
- Server warnings and some error details are in English.
- Reloading the analysis or an expired session clears the selection.
