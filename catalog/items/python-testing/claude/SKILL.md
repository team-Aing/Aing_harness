---
name: python-testing
description: Use when writing, fixing or reviewing pytest tests, fixtures, conftest.py files or test settings in Python. Do not use for designing application code (that is python-patterns or fastapi-arch), browser end-to-end flows, or projects whose tests are not Python.
---
# Python testing with pytest

Scope: {{scope}}. Add and change tests only inside this scope.

## 1. Read the setup first

- pytest settings in `pyproject.toml`, `pytest.ini`, `tox.ini` or `setup.cfg`: `testpaths`,
  `addopts`, markers, `asyncio_mode`.
- Every `conftest.py` above the target, installed plugins and the lock file versions.
- How CI invokes the tests. Use the same runner (`uv run pytest`, `poetry run pytest`, ...).

If the project uses `unittest`, follow it instead of converting.

## 2. Placement

- Mirror the existing test tree and naming. Shared fixtures go in the nearest `conftest.py` that
  covers their users; do not import from a conftest.
- With the default import mode, two test files with the same name in directories without
  `__init__.py` fail with an import file mismatch.

## 3. Fixtures and data

- Default to function scope. Use a wider scope only for expensive objects that tests cannot
  mutate, and reset state per test (for example by rolling back a transaction).
- A wider-scoped fixture cannot use `tmp_path` or `monkeypatch`; use `tmp_path_factory` or
  `pytest.MonkeyPatch.context()`.
- Release resources after `yield`.
- Write files under `tmp_path`. Set environment, attributes and working directory with
  `monkeypatch`, so they are restored.
- Settings cached at import or with `lru_cache` ignore a later env change; clear the cache.
- Use `parametrize` for one behavior with several inputs, with readable `ids`.

## 4. Test doubles

- Patch the name where it is looked up: if `app.mail` does `from smtp import send`, patch
  `app.mail.send`.
- Use `autospec=True` (or `create_autospec`) so a wrong signature fails.
- Fake boundaries (network, clock, randomness, paid APIs), not the code under test.
- Assert on results and effects first; assert calls only when the call is the behavior.

## 5. Async, errors, markers

- Find the async plugin (pytest-asyncio or anyio) and its mode. In pytest-asyncio strict mode each
  async test needs its mark and async fixtures use `pytest_asyncio.fixture`. Without a plugin,
  async tests do not run (skipped or failed, by pytest version). Ask before adding one.
- Mock coroutines with `AsyncMock`.
- `pytest.raises(SpecificError, match=...)` around only the line that should raise. `match` is a
  regular expression, so use `re.escape` for literal text.
- Compare floats with `pytest.approx`.
- Register new markers. Do not add `skip` or `xfail`, or loosen an assertion, to get a pass
  without telling the user. An `xfail` needs a reason and preferably `strict=True`.

## 6. Run

- One test: `pytest path/test_file.py::TestClass::test_name` with the project's runner. A
  parametrized case: quote `"path::test_name[case-id]"`. By name: `-k expr`.
- Debugging: `-x`, `--lf`, `-vv`, `-s`, `-rs` to see skip reasons.
- Confirm the new test was collected and not skipped. A new test for a bug must fail before the
  fix for the expected reason.
- Order dependence: run the test alone and with its whole file and suite.
- Flaky tests: find the shared state, time, ordering or network cause. Do not add sleeps or
  retries to hide it.

## 7. Report

Give the command, the pass, fail and skip counts, pre-existing failures, and what is not covered.
Do not claim the suite passed if you ran only part of it.
