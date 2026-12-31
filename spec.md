# aing_harness Specification

Status: Approved v4 (2026-12-29)
Owner: solo project, built from scratch
Audience: the owner first. Members of the Aing club may be added later. There is no public release.

## 1. Summary

**Problem:** Setting up skills, agents, hooks, and rules by hand for every repository is tedious.

**Solution:** Pick a repository, check the recommendations, and receive the setup as one pull request.

aing_harness analyzes a GitHub repository, recommends coding-agent configuration that fits it, and delivers the selected files as a pull request. Configuration means skills, agents, hooks, and rules for Claude Code, Codex, and Antigravity.

It provides everything the School-of-Company harness provides, and adds coverage for AI model development. One repository can receive web rules for `frontend/` and training rules for `ml/`.

### Goals

1. Feature parity with the reference service, including all 55 of its catalog item types.
2. 17 new item types: 14 for AI development and 3 for full-stack development.
3. Stack detection per directory instead of per repository.
4. A file-level preview before any pull request is created.
5. Access limited to repositories the signed-in user can reach on GitHub.
6. Measured evidence of whether the harness improves agent output.

### Non-goals for release 1

- Public sign-up or public distribution
- Merging pull requests automatically
- Executing code from target repositories
- User-submitted catalog items
- Hosting or training models
- Git providers other than GitHub

### Constraints

- Write the service code from scratch. The reference service informs behavior only.
- The reference repositories have no license file. Write catalog text independently, or get the author's permission before copying any of it. Credit the reference in the README.

## 2. Terms

| Term | Meaning |
| --- | --- |
| Item | One installable skill, agent, hook, or rule |
| Item type | An item counted once, even if it ships for both platforms |
| Unit | A directory with its own detected stack, such as `frontend/`. The repository root is written as `.` |
| Target repository | The repository that receives the pull request |
| Manifest | `.harness.json` in the target repository |

## 3. User flow

1. Sign in with GitHub and install the GitHub App on one or more repositories.
2. Select a repository. The base branch defaults to the repository's default branch.
3. Review the detected units, stacks, and evidence.
4. Review recommended items and adjust the selection manually or with presets.
5. Preview every added, updated, unchanged, and conflicting file.
6. Create the pull request, then review and merge it on GitHub.

## 4. Functional requirements

"Base" means parity with the reference service. "New" means an addition.

| ID | Requirement | Type |
| --- | --- | --- |
| F-01 | List repositories where the App is installed, grouped by owner, with name search | Base |
| F-02 | Prefill the default branch and allow another base branch | Base |
| F-03 | Show detected stacks, tools, and the evidence for each | Base |
| F-04 | Recommend items with a reason. Warn about items that do not fit, but allow them | Base |
| F-05 | Offer stackable presets and save custom presets in the browser | Base |
| F-06 | Filter by Claude Code, Codex, or Antigravity, and select or clear a whole group | Base |
| F-07 | Include hook registrations and shared documents that selected items need | Base |
| F-08 | Merge into an existing `settings.json` without removing the user's entries | Base |
| F-09 | Send only files whose content or executable mode differs | Base |
| F-10 | Match the target repository's PR title convention and list the items in the PR body | Base |
| F-11 | Provide a bulk update CLI with dry run, repository filter, and base branch option | Base |
| F-12 | After a catalog release, open update PRs on repositories that opted in | Base |
| F-13 | Detect stacks per directory | New |
| F-14 | Provide presets for vision training, language model training, RAG, model serving, and full-stack plus AI | New |
| F-15 | Preview file changes before creating a PR | New |
| F-16 | Require GitHub sign-in from an allowed account and verify repository access on every request | New |
| F-17 | Record installed items, versions, and scopes in `.harness.json` | New |
| F-18 | Let the user choose between selecting all matching items and only strong matches | New |

## 5. Catalog

There are 77 item types. All of them ship for Claude Code and Antigravity. Codex has no equivalent of the 7 rules, so it gets the other 70.

### 5.1 Base items (56)

| Area | Count | Items |
| --- | --- | --- |
| Workflow skills | 16 | `planning`, `git-commit`, `write-pr`, `write-issue`, `resolve-reviews`, `handle-feedback`, `review-diff`, `minimal-change`, `refactor-safely`, `systematic-debugging`, `verification-before-completion`, `security-checklist`, `find-skill`, `docker`, `api-design`, `github-actions` |
| Testing skills | 5 | `test`, `write-test`, `tdd`, `test-quality`, `property-based-testing` |
| General agents | 5 | `contradiction-finder`, `doc-polisher`, `prompt-polisher`, `silent-failure-hunter`, `web-researcher` |
| Guard hooks | 2 | `secret-guard`, `command-guard` |
| General rules | 5 | `database`, `documentation`, `openapi`, `report-style`, `test-policy` |
| Python | 4 | `fastapi-arch`, `python-patterns`, `python-testing`, `ruff` |
| Java and Kotlin | 8 | `java-spring-arch`, `kotlin-spring-arch`, `kotlin-convention-validator`, `kotlin-test-fixer`, `ktlint`, `spotless`, `gradle-test`, `kotlin-spring-conventions` |
| JavaScript and TypeScript | 7 | `nestjs-arch`, `frontend-convention-validator`, `eslint`, `oxlint`, `prettier`, `ts-check`, `jest` |
| Rust | 4 | `rust-patterns`, `rust-testing`, `rustfmt`, `clippy` |

### 5.2 Full-stack additions (6)

| Item | Kind | Purpose |
| --- | --- | --- |
| `nextjs-arch` | Skill | Component structure, data fetching, server and client boundaries |
| `react-patterns` | Skill | Component state, effects, and rendering in React |
| `accessibility-check` | Skill | Keyboard, labels, and contrast in the interface |
| `db-migration` | Skill | Safe schema changes and rollback |
| `api-contract` | Skill | Check that server schemas and frontend types agree |
| `e2e-check` | Skill | Verify main user flows in a browser |

### 5.3 AI additions (15)

| Stage | Item | Kind | Purpose |
| --- | --- | --- | --- |
| Data | `dataset-check` | Skill | Find label errors, duplicates, and class imbalance |
| Data | `leakage-checker` | Agent | Find leakage between train, validation, and test splits |
| Training | `ml-experiment` | Rule | Record seeds and configuration. Never tune on the test set |
| Training | `pytorch-training` | Skill | Training loops, checkpoints, and resuming |
| Training | `ultralytics-finetune` | Skill | YOLO dataset configuration, training, and export |
| Training | `transformers-finetune` | Skill | Language model fine-tuning, tokenizers, and LoRA |
| Training | `training-diagnoser` | Agent | Diagnose overfitting and divergence from training logs |
| LLM | `rag-pipeline` | Skill | Chunking, embedding, and retrieval evaluation |
| LLM | `llm-app` | Skill | Prompt versioning, output validation, and cost measurement |
| Evaluation | `model-eval` | Skill | Baselines, per-class metrics, and error analysis |
| Deployment | `vision-inference` | Skill | Camera input, preprocessing, and real-time inference with OpenCV or MediaPipe |
| Deployment | `model-serving` | Skill | Model loading, batching, and latency measurement |
| Deployment | `model-release` | Skill | Model cards, license checks, and Hugging Face publishing |
| Guard | `weight-guard` | Hook | Block commits of model weights and dataset files |
| Guard | `notebook-clean` | Hook | Keep notebook output and execution counts out of commits |

### 5.4 Item metadata

Every item type has an `item.yaml`. CI fails if it is missing or invalid.

```yaml
id: ultralytics-finetune
kind: skill            # skill | agent | hook | rule
version: 1.0.0         # semantic version
area: training         # groups items in the catalog
platforms: [claude, codex, antigravity]
summary: Fine-tune and evaluate Ultralytics YOLO models.
scope: unit            # repo | unit
requires:
  all_stacks: [ultralytics]
  any_stacks: []
  tools: []
  signals: [training_code]
conflicts: []
shared: []             # shared documents to include
verified_with:
  claude_code: null    # version used for the last manual check
  codex: null
  antigravity: null
```

A hook also names when it runs, for example `hook: {event: PreToolUse, matcher: "Bash|PowerShell"}`.

An item with no requirements is stack-neutral. Requirements must be explicit and are never inferred from the item name.

Everything listed in `all_stacks`, `tools`, and `signals` must be present, plus at least one of `any_stacks` when that list is not empty. A `unit` item is matched against each unit separately. A `repo` item matches when at least one unit meets all of its requirements.

### 5.5 Item quality bar

An item can be added to the catalog only when:

- its trigger description says when to use it and when not to;
- it reads project settings at run time instead of assuming them;
- it has been used on at least one real repository;
- both platform versions pass structural tests;
- hooks have tests for allowed, blocked, and malformed input.

## 6. Stack detection

### 6.1 Finding units

The analyzer receives a snapshot: the commit SHA, the file list, a truncation flag, and the contents of selected files. It first names the files it needs from the file list, and the caller loads them. The M1 CLI builds the snapshot from a local Git clone. The API builds it from GitHub.

1. Read the full file list. The API gets it with one recursive tree request.
2. Ignore vendored, generated, and dependency directories, including `node_modules`, `.venv`, `dist`, and `build`.
3. Treat each directory containing a dependency file as a unit: `pyproject.toml`, `requirements*.txt`, `setup.py`, `environment.yml`, `package.json`, `Cargo.toml`, or a Gradle or Maven build file. The root is always a unit. A file belongs to its nearest enclosing unit.
4. If Python code belongs to the root unit and the root has no Python dependency file, treat its top-level directory as a unit.
5. Read up to 40 source files in every Python unit to find imports and code signals such as training code. Parse them without executing them. Warn when the limit is reached.
6. Assign repository-wide files, such as CI configuration, to the root unit.
7. If the file list is truncated, return a partial result with a warning. Never report missing evidence as proof that a stack is absent.

### 6.2 Signals

| Target | Evidence | Example recommendations |
| --- | --- | --- |
| Java, Kotlin, Spring | Plugins and dependencies in Gradle or Maven files | `kotlin-spring-arch`, `ktlint` |
| NestJS, Next.js, TypeScript | `package.json` and configuration files | `nestjs-arch`, `nextjs-arch` |
| Rust | `Cargo.toml` | `rust-patterns`, `clippy` |
| Python, FastAPI | `pyproject.toml`, `requirements*.txt` | `fastapi-arch`, `python-patterns` |
| Ruff | `ruff.toml`, `.ruff.toml`, or `[tool.ruff]` in `pyproject.toml` | `ruff` |
| Model training | `torch` plus training code | `pytorch-training`, `leakage-checker` |
| Object detection | `ultralytics` plus a dataset YAML or training call | `ultralytics-finetune` |
| Language model training | `transformers` or `peft` plus training code | `transformers-finetune` |
| RAG and LLM apps | Embedding, vector database, or LLM API libraries | `rag-pipeline`, `llm-app` |
| Model serving | A web framework and an inference library in the same unit | `model-serving` |
| Notebooks | `.ipynb` files | `notebook-clean` |
| Camera and image processing | OpenCV or MediaPipe | `vision-inference` |
| Databases | An ORM or migration library | `db-migration` |
| GitHub Actions | `.github/workflows/*.yml` | `github-actions` |

Training code means evidence such as an optimizer step, a backward pass, a trainer call, or a YOLO `train` call. `torch` alone is not enough, because inference projects also depend on it.

### 6.3 Output

`strength` is `strong` for a declared dependency, configuration file, or code signal, and `weak` for indirect evidence such as an import without a declared dependency. `warnings` lists everything that could not be read or was left out.

```json
{
  "commit": "<sha>",
  "partial": false,
  "warnings": [],
  "units": [
    {
      "path": "ml",
      "stacks": ["python", "pytorch", "ultralytics"],
      "tools": ["ruff"],
      "signals": ["training_code"],
      "evidence": [
        {"finding": "ultralytics", "file": "ml/pyproject.toml", "strength": "strong"}
      ]
    }
  ]
}
```

### 6.4 Recommendation

- **Strong:** every requirement is met by a declared dependency, configuration file, or code signal.
- **Possible:** the item is stack-neutral or supported only by indirect evidence.
- **Not applicable:** at least one requirement is missing. The UI names it. In a partial result, the UI says "not found in a partial scan" instead of claiming it is absent.

"Select all matching" selects strong and possible items. "Strong matches only" selects strong items. The user can override either choice.

## 7. Architecture

| Component | Technology | Responsibility |
| --- | --- | --- |
| Web | Next.js, TypeScript | Selection, presets, preview, results |
| API | Python, FastAPI | Authentication, authorization, orchestration |
| Analyzer | Python package | Units, stacks, and evidence |
| Recommender | Python package | Match items and explain the result |
| PR engine | Python package | Rendering, comparison, merging, commits, and PRs |
| Catalog | Files in Git | Item content and metadata |
| Updater | Python CLI | Dry runs and bulk updates |

Release 1 has no database. GitHub holds repository and PR state, the catalog lives in Git, and custom presets live in browser storage. The analyzer and recommender take plain data and make no network calls, so they can be unit tested.

```text
apps/
  web/                 Next.js app
  api/                 FastAPI app
packages/
  analyzer/
  catalog/             Catalog loader, shared by the API and the updater
  github/              GitHub client, shared by the API and the updater
  recommender/
  pr_engine/
  updater/
catalog/
  items/<item-id>/
    item.yaml
    claude/
    codex/
  shared/
  presets/
evals/
  tasks/
  results/
tests/
```

## 8. API

All endpoints except sign-in, the callback, and the catalog require a session.

| Endpoint | Purpose |
| --- | --- |
| `GET /auth/github` | Start GitHub sign-in |
| `GET /auth/github/callback` | Verify state and create the session |
| `POST /auth/logout` | End the session |
| `GET /me` | Return the signed-in user |
| `GET /repos` | List repositories available to both the user and the App |
| `GET /catalog` | List items, requirements, and presets |
| `POST /analyze` | Return units, evidence, and recommendations |
| `POST /preview` | Return file changes and a preview digest |
| `POST /pr` | Create a PR from an unchanged preview |

`POST /preview` request:

```json
{
  "owner": "example",
  "repo": "vision-app",
  "base_branch": "main",
  "platforms": ["claude"],
  "items": [{"id": "ultralytics-finetune", "units": ["ml"]}],
  "conflict_choices": {}
}
```

`units` is omitted for items with `repo` scope. `conflict_choices` maps a file path to `keep` or `replace`.

The response contains `base_sha`, `preview_digest`, and each file's path, status, and diff. `POST /pr` accepts the same body plus those two values. The server recalculates the preview and rejects the request if either value differs.

| Status | Case |
| --- | --- |
| 400 | Unknown item or invalid unit |
| 401 | Missing or expired session |
| 403 | The account is not allowed, or lacks the required repository permission |
| 404 | Repository or branch not found, or not visible to the user |
| 409 | Base branch changed, empty repository, unresolved conflict, or no changes |
| 429 | GitHub rate limit reached. Include a retry time when known |
| 502 | GitHub request failed |

## 9. PR engine

### 9.1 Planning

1. Resolve the base branch to a commit SHA and read its tree.
2. Expand the selection with hook registrations and shared documents. Hooks are registered directly in the settings file, without a dispatcher.
3. Render scoped content for the selected units.
4. Compare Git blob SHA and file mode with the base tree.
5. Classify each file as `added`, `updated`, `unchanged`, or `conflict`.
6. Exclude unchanged files.

Release 1 never deletes files. When an installed item is no longer selected, its files stay and the PR body says so.

If the base tree is truncated, stop with an error. Do not guess which files exist.

### 9.2 Conflicts

A file is a conflict when it already exists with different content and either the manifest does not list it or its hash differs from the installed hash. The user must choose to keep or replace it. aing_harness never overwrites it silently.

A kept file is recorded in the manifest's `kept_files` and is not reported as a conflict again. The user can still choose to replace it later.

Two files are exempt because they are merged or generated: settings files follow section 9.3, and `.harness.json` is rewritten by the PR engine. An existing `.harness.json` that is invalid stops the run with an error.

### 9.3 Settings merge

- Preserve all unrelated keys and existing hook entries.
- Identify a harness hook by its script path, ignoring quoting differences.
- Running the merge twice must produce the same result.
- If the existing JSON is invalid, stop and report it. Never replace it with a template.

### 9.4 Directory scope

- Rules use path patterns limited to the selected units.
- Skills and agents state which units they apply to.
- Hooks read scopes from the manifest and ignore files outside them.

Confirm the current Claude Code, Codex, and Antigravity configuration formats against official documentation before implementing the renderers.

### 9.5 Writing

Create one tree, one commit, one `harness/<timestamp>` branch, and one PR. Scripts use mode `100755`. Never push to the base branch and never merge.

### 9.6 Manifest

```json
{
  "schema": 1,
  "catalog_version": "1.0.0",
  "platforms": ["claude"],
  "auto_update": false,
  "shared_files": {"<shared-document>": "<blob-sha>"},
  "kept_files": [],
  "items": [
    {
      "id": "ultralytics-finetune",
      "version": "1.0.0",
      "units": ["ml"],
      "files": {".claude/skills/ultralytics-finetune/SKILL.md": "<blob-sha>"}
    }
  ]
}
```

`shared_files` lists shared documents that belong to no single item. The manifest contains no timestamps, so an unchanged selection produces an identical file.

## 10. Updates

- The updater is an operator CLI. It is never exposed over HTTP.
- Dry run is the default. Writing requires `--apply`.
- `--only owner/repo` limits the targets. `--base <branch>` skips repositories without that branch.
- Automatic runs include only repositories whose base branch manifest has `auto_update: true`.
- Skip a repository that already has an open harness PR.
- Skip locally modified files and list them in the PR body.
- A failure in one repository does not stop the others. The final summary reports every result.

## 11. Security

- Allow only GitHub user IDs listed in the server's `ALLOWED_GITHUB_USER_IDS` setting. It starts with the owner only. An empty list denies everyone.
- Check the user's access on the server for every repository request. Never trust an installation ID from the client.
- Read and write repositories with the signed-in user's own GitHub App token, which GitHub limits to what both the user and the App can reach. Only the updater needs the App private key.
- Require write permission for `POST /pr`.
- Limit the GitHub App to Contents write, Pull requests write, and Metadata read.
- Store user tokens in encrypted, HttpOnly, Secure, SameSite cookies. Keep the App private key on the server only.
- Validate OAuth state, and check the request origin on every state-changing request.
- Treat all repository content as untrusted data. Never execute it, and escape it before display.
- Reject absolute paths, parent-directory paths, and writes outside the catalog's allowed destinations.
- Never log tokens, private keys, or file contents.

## 12. Hook requirements

- Exit without error when a hook's tool is not used by the project.
- Print a visible message when the tool is configured but not installed.
- Report lint and type errors back to the agent instead of hiding them.
- Block only actions that are hard to reverse or that expose secrets.
- Work on macOS, Linux, and Windows with Git Bash, without extra packages such as `jq`.
- Write hooks in Node.js using only its standard library. The PR body states that Node.js is required.
- `weight-guard` checks staged files for formats such as `.pt`, `.pth`, `.onnx`, and `.safetensors`, configured dataset paths, and a size limit. Files tracked by Git LFS are allowed.

## 13. Milestones

Release 1 is complete after M7. M8 follows it and delivers the full measurement for goal 6. Work through the rows in order.

| ID | Deliverable | Acceptance criteria |
| --- | --- | --- |
| M1 | Analyzer CLI | Precision of at least 90% on 10 hand-labeled repositories. Recall is reported too. See the measurement below |
| M2 | PR engine | Existing hooks survive. A second run after merging reports no changes |
| S1 | Vertical slice: metadata validation, recommender, and three items (`weight-guard`, `pytorch-training`, `leakage-checker`) | The three items reach a real repository in one PR created from the command line. The small evaluation is reported |
| M3 | 55 base item types, in the order below | Every reference item has a matching role. All structural tests pass |
| M4 | The remaining 14 new item types | Vision, language model, and RAG repositories receive different recommendations |
| M5 | API and sign-in | Accounts outside the allowlist and repositories the user cannot access are rejected |
| M6 | Web and deployment | The owner completes the full flow on three real repositories |
| M7 | Bulk updates | Only changed, opted-in repositories receive one PR each |
| M8 | Evaluation | The report includes the comparison, failures, and cost |

Within M3, build general and Python items first, then JavaScript and TypeScript, then Java, Kotlin, and Rust.

**M1 measurement:** label each repository before running the analyzer on it. One result is a repository, a unit path, and a stack, tool, or signal. Pool the results from all 10 repositories to calculate precision and recall. Do not use these repositories as development fixtures.

**S1 evaluation:** 2 AI tasks, with and without the harness, 3 times each: 12 runs in total. It comes before the rest of the catalog so that it can change how the remaining items are written.

## 14. Testing

- **Analyzer:** fixtures for a web app, a training project, a RAG project, a monorepo, an inference-only `torch` project, and an empty repository
- **PR engine:** new files, unchanged files, mode changes, conflicts, invalid settings, and a changed base branch
- **Catalog:** metadata validation, platform parity, reference links, and hook behavior
- **API:** access checks for every endpoint that takes a repository
- **End to end:** one test repository from sign-in to PR

## 15. Evaluation

Run 5 full-stack tasks and 5 AI tasks, with and without the harness, 3 times each: 60 runs in total. Keep the model version, starting commit, and first prompt identical.

| Metric | Measurement |
| --- | --- |
| Success rate | Share of runs that pass tests written in advance |
| Rule violations | Checklist covering leakage, missing seeds, stored secrets, and committed weights |
| Follow-up instructions | Human instructions needed before completion |
| Token use | Input and output tokens per run |

Write the tests and checklist before the first run. Score violations without knowing which condition produced the output. Report spread as well as averages, and describe 60 runs as a small-sample result. Keep negative results in the report, and revise or remove items that show no benefit.

## 16. Risks

| Risk | Response |
| --- | --- |
| 77 item types spread quality too thin | Build in milestone order. Add only items that meet section 5.5 |
| Detection is wrong | Show evidence and allow manual changes |
| Existing configuration is damaged | Preview, conflict choices, and non-destructive merging |
| Too many items add noise and token cost | Offer strong matches only, and measure token use |
| Similar public tools and ML skills already exist | Accept the overlap. The goal is a setup that fits the owner's own workflow, not a competing product |
| Agent configuration formats change | Record verified versions and keep renderers separate |

## 17. Open decisions

- [ ] Whether to share it with the Aing club
- [ ] Hosting location
- [ ] Release 1 target date
- [ ] Private or public source repository, and a license if public
- [ ] Permission and attribution for any text reused from the reference service
