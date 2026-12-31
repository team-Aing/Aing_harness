---
name: python-patterns
description: Use when writing or reviewing Python modules, data types, error handling, imports, async code or file handling. Do not use for writing pytest tests (that is python-testing), FastAPI routing and request handling (fastapi-arch) or formatting that the project's linter already does.
---
# Python patterns

Scope: {{scope}}. Change code only inside this scope. Read elsewhere when it is imported.

## 1. Find the rules of this project

- Python version: `requires-python`, `.python-version`, CI matrix, Dockerfile. Use only syntax and
  standard library available in the oldest supported one.
- Tool: `uv.lock` (uv), `poetry.lock` (Poetry), `pdm.lock`, `Pipfile.lock`, or `requirements*.txt`
  (pip, possibly compiled by pip-tools). Use that tool; never create a second lock file or
  install into the global interpreter.
- Lint, format and type checker settings in `pyproject.toml` or their own files.
- How neighboring modules name things, raise errors and log.

## 2. Types and data

- Annotate public functions the way the project does, and run its type checker if it has one.
- `dataclass` for internal values, Pydantic for validating untrusted input (if already used),
  `TypedDict` for dicts that must stay dicts. Dataclasses and `TypedDict` check nothing at run
  time.
- No mutable or call-time default arguments (`[]`, `{}`, `datetime.now()`); use `None` or
  `field(default_factory=...)`.
- Libraries that read annotations at run time (Pydantic, typer, ORMs) can fail on syntax newer
  than the interpreter, even with `from __future__ import annotations`.
- Use timezone-aware datetimes where the project does; `datetime.utcnow()` returns a naive value
  and is deprecated since 3.12.

## 3. Errors and resources

- Catch the narrowest exception, around the smallest block that can raise it.
- Never swallow: handle it, re-raise, or log once with `logger.exception` at the boundary.
  Logging and re-raising at every layer duplicates reports.
- Wrap with `raise NewError(...) from err` to keep the cause.
- Do not use `assert` for input or security checks; `-O` removes it.
- Open files, locks, connections and subprocesses with `with`. A generator that holds a resource
  releases it only when it is exhausted or closed.

## 4. Imports and modules

- No work at import time: no network, file writes, argument parsing or client construction.
- Fix a circular import by moving the shared type or function lower, not by scattering local
  imports. For annotation-only cycles use `if TYPE_CHECKING:`.
- Do not patch `sys.path`. Do not name a file after a module it may shadow (`logging.py`,
  `types.py`).

## 5. Async

- No blocking I/O or `time.sleep` in `async def`; use the async client or `asyncio.to_thread`.
- Keep a reference to every task from `create_task` and observe its exception. Prefer `TaskGroup`
  from 3.11 when sibling failures should cancel the rest.
- Do not swallow `CancelledError`. Clean up, then re-raise.

## 6. Paths, encodings, logging, processes

- Build paths with `pathlib`. Resolve data files from the module or package resources, not from
  the current directory.
- Pass `encoding="utf-8"` to text `open`, `read_text` and `write_text`; before 3.15 the default
  depends on the OS locale and differs on Windows. Match the existing files if they use another.
- Use `logging.getLogger(__name__)` or the project's logger. Configure handlers only in the entry
  point. Never log secrets or whole request bodies.
- Run subprocesses with an argument list and `check=True`, without `shell=True` on input data.
- Do not load `pickle` or use `yaml.load` with an unsafe loader on untrusted data.

## 7. Review and report

For a review, report each finding with `path:line`, the failing input or situation and a fix.
Separate bugs from style. Run the project's lint, type check and tests. Report the commands, their
results and what you could not run. Ask before adding or upgrading a dependency.
